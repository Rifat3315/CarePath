"""
Symptom-triage machine-learning pipeline.

    generate_dataset()   -> synthetic patient records from health/knowledge.py
    load_kaggle_dataset() -> optional public Kaggle dataset, mapped to our labels
    compare_models()     -> trains 4 classifiers, 5-fold CV + noisy / incomplete tests
    save_model()/load_model()
    predict_proba()      -> ranked conditions for a set of symptom slugs

The model only predicts a *condition group*; turning that into urgency and a
specialist referral (and the red-flag override) happens in health/triage.py.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.naive_bayes import BernoulliNB

from . import knowledge as kb

WEIGHT_TO_PROB = {3: 0.9, 2: 0.65, 1: 0.3}
MODEL_FILE = "triage_model.joblib"
META_FILE = "triage_model.json"


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def symptom_vocabulary() -> list[str]:
    return [s[0] for s in kb.SYMPTOMS]


def condition_labels() -> list[str]:
    return [c["slug"] for c in kb.CONDITIONS]


def generate_dataset(samples_per_condition: int = 200, noise_prob: float = 0.03, seed: int = 42):
    """Create synthetic patients: each symptom of a condition appears with a
    probability set by its weight; a few unrelated symptoms are added as noise."""
    rng = random.Random(seed)
    vocab = symptom_vocabulary()
    index = {s: i for i, s in enumerate(vocab)}
    X, y = [], []
    for cond in kb.CONDITIONS:
        for _ in range(samples_per_condition):
            row = np.zeros(len(vocab), dtype=np.int8)
            for sym, w in cond["symptoms"].items():
                if rng.random() < WEIGHT_TO_PROB[w]:
                    row[index[sym]] = 1
            for i in range(len(vocab)):  # background noise
                if rng.random() < noise_prob:
                    row[i] = 1
            if row.sum() < 2:  # patients report at least two symptoms
                core = [s for s, w in cond["symptoms"].items() if w == 3] or list(cond["symptoms"])
                for s in rng.sample(core, min(2, len(core))):
                    row[index[s]] = 1
            X.append(row)
            y.append(cond["slug"])
    return np.array(X), np.array(y), vocab


KAGGLE_SYMPTOM_MAP = {
    "high-fever": "high-fever", "mild-fever": "fever", "chills": "chills", "shivering": "chills",
    "sweating": "sweating", "fatigue": "fatigue", "lethargy": "fatigue", "malaise": "fatigue",
    "headache": "headache", "cough": "cough", "phlegm": "cough-with-phlegm", "blood-in-sputum": "blood-in-sputum",
    "breathlessness": "breathlessness", "chest-pain": "chest-pain", "runny-nose": "runny-nose",
    "continuous-sneezing": "sneezing", "throat-irritation": "sore-throat", "congestion": "nasal-congestion",
    "nausea": "nausea", "vomiting": "vomiting", "diarrhoea": "diarrhea", "constipation": "constipation",
    "abdominal-pain": "abdominal-pain", "stomach-pain": "abdominal-pain", "belly-pain": "abdominal-pain",
    "acidity": "heartburn", "indigestion": "bloating", "loss-of-appetite": "loss-of-appetite",
    "dehydration": "dehydration", "yellowish-skin": "yellow-eyes-skin", "yellowing-of-eyes": "yellow-eyes-skin",
    "dark-urine": "dark-urine", "weight-loss": "weight-loss", "weight-gain": "weight-gain",
    "excessive-hunger": "increased-hunger", "polyuria": "frequent-urination", "blurred-and-distorted-vision": "blurred-vision",
    "dizziness": "dizziness", "spinning-movements": "spinning-sensation", "loss-of-balance": "loss-of-balance",
    "unsteadiness": "loss-of-balance", "slurred-speech": "slurred-speech", "weakness-of-one-body-side": "one-side-weakness",
    "altered-sensorium": "sudden-confusion", "palpitations": "palpitations", "anxiety": "anxiety",
    "depression": "low-mood", "cold-hands-and-feets": "cold-hands-feet", "joint-pain": "joint-pain",
    "knee-pain": "knee-pain", "swelling-joints": "swollen-joints", "movement-stiffness": "joint-stiffness",
    "neck-pain": "neck-pain", "stiff-neck": "neck-pain", "back-pain": "back-pain", "muscle-pain": "muscle-pain",
    "pain-behind-the-eyes": "pain-behind-eyes", "skin-rash": "rash", "red-spots-over-body": "rash",
    "itching": "itching", "skin-peeling": "scaling-skin", "pus-filled-pimples": "pimples", "blackheads": "blackheads",
    "watering-from-eyes": "watery-eyes", "redness-of-eyes": "red-eyes", "burning-micturition": "burning-urination",
    "bladder-discomfort": "lower-abdominal-pain", "foul-smell-of-urine": "cloudy-urine",
    "pain-during-bowel-movements": "painful-bowel", "bloody-stool": "rectal-bleeding", "irritation-in-anus": "anal-itching",
}


def load_kaggle_dataset(csv_path: str | Path):
    """Load Kaggle 'Disease Prediction Using Machine Learning' Training.csv and map it to our labels.
    Columns / diseases that have no equivalent here are dropped."""
    import pandas as pd

    df = pd.read_csv(csv_path)
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    label_col = "prognosis"
    df[label_col] = df[label_col].map(lambda d: kb.KAGGLE_DISEASE_MAP.get(d, kb.KAGGLE_DISEASE_MAP.get(str(d).strip())))
    df = df.dropna(subset=[label_col])
    vocab = symptom_vocabulary()
    index = {s: i for i, s in enumerate(vocab)}
    X = np.zeros((len(df), len(vocab)), dtype=np.int8)
    for col in df.columns:
        if col == label_col:
            continue
        key = col.strip().lower().replace("_", "-").replace(" ", "-")
        key = "-".join(p for p in key.split("-") if p)
        ours = KAGGLE_SYMPTOM_MAP.get(key) or (key if key in index else None)
        if ours:
            X[:, index[ours]] = np.maximum(X[:, index[ours]], df[col].fillna(0).astype(int).values)
    keep = X.sum(axis=1) > 0
    return X[keep], df[label_col].values[keep], vocab


def make_incomplete(X: np.ndarray, drop_frac: float = 0.4, seed: int = 7) -> np.ndarray:
    """Simulate real users who report only some of their symptoms."""
    rng = np.random.default_rng(seed)
    Xn = X.copy()
    for r in range(Xn.shape[0]):
        on = np.flatnonzero(Xn[r])
        if len(on) > 1:
            k = int(round(len(on) * drop_frac))
            k = min(k, len(on) - 1)
            if k:
                Xn[r, rng.choice(on, size=k, replace=False)] = 0
    return Xn


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def candidate_models(seed: int = 42) -> dict:
    return {
        "Naive Bayes (Bernoulli)": BernoulliNB(alpha=0.5),
        "Logistic Regression": LogisticRegression(max_iter=2000, C=2.0),
        "Random Forest": RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=-1),
        "Gradient Boosting (HistGB)": HistGradientBoostingClassifier(max_iter=50, learning_rate=0.2, max_leaf_nodes=15, random_state=seed),
    }


@dataclass
class ComparisonResult:
    rows: list = field(default_factory=list)
    best_name: str = ""
    best_model: object = None
    labels: list = field(default_factory=list)
    confusion: np.ndarray | None = None
    vocab: list = field(default_factory=list)
    n_samples: int = 0
    source: str = "synthetic"


def compare_models(X, y, vocab, seed: int = 42, source: str = "synthetic") -> ComparisonResult:
    """5-fold CV on clean data + hold-out test on clean, noisy and incomplete inputs.
    The best model is chosen by macro-F1 on the *incomplete* test set, because real
    users rarely report every symptom."""
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=seed)
    X_test_incomplete = make_incomplete(X_test, 0.4, seed)
    rng = np.random.default_rng(seed)
    X_test_noisy = np.where(rng.random(X_test.shape) < 0.05, 1 - X_test, X_test)  # 5% symptoms flipped

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    result = ComparisonResult(vocab=list(vocab), n_samples=len(y), source=source)
    best_score = -1
    for name, model in candidate_models(seed).items():
        scores = cross_validate(model, X_train, y_train, cv=cv, scoring=["accuracy", "f1_macro"], n_jobs=1)
        model.fit(X_train, y_train)
        row = {
            "model": name,
            "cv_accuracy": float(np.mean(scores["test_accuracy"])),
            "cv_f1_macro": float(np.mean(scores["test_f1_macro"])),
            "test_accuracy": float(accuracy_score(y_test, model.predict(X_test))),
            "test_f1_macro": float(f1_score(y_test, model.predict(X_test), average="macro")),
            "noisy_f1_macro": float(f1_score(y_test, model.predict(X_test_noisy), average="macro")),
            "incomplete_f1_macro": float(f1_score(y_test, model.predict(X_test_incomplete), average="macro")),
            "incomplete_top3_accuracy": float(_top_k_accuracy(model, X_test_incomplete, y_test, 3)),
        }
        result.rows.append(row)
        if row["incomplete_f1_macro"] > best_score:
            best_score = row["incomplete_f1_macro"]
            result.best_name, result.best_model = name, model

    labels = list(result.best_model.classes_)
    result.labels = labels
    result.confusion = confusion_matrix(y_test, result.best_model.predict(X_test_incomplete), labels=labels)
    # refit the winner on all data for deployment
    result.best_model.fit(X, y)
    return result


def _top_k_accuracy(model, X, y, k):
    proba = model.predict_proba(X)
    top = np.argsort(-proba, axis=1)[:, :k]
    classes = np.array(model.classes_)
    return np.mean([y[i] in classes[top[i]] for i in range(len(y))])


# ---------------------------------------------------------------------------
# Persistence & prediction
# ---------------------------------------------------------------------------
def save_model(result: ComparisonResult, directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": result.best_model, "vocab": result.vocab}, directory / MODEL_FILE)
    meta = {"best_model": result.best_name, "source": result.source, "n_samples": result.n_samples,
            "n_symptoms": len(result.vocab), "n_conditions": len(result.labels), "comparison": result.rows}
    (directory / META_FILE).write_text(json.dumps(meta, indent=2))


_CACHE: dict = {}


def load_model(directory: Path):
    path = directory / MODEL_FILE
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    if _CACHE.get("mtime") != mtime:
        _CACHE.update(joblib.load(path), mtime=mtime)
    return _CACHE


def predict_proba(bundle, symptom_slugs, top_k: int = 3):
    vocab = bundle["vocab"]
    x = np.zeros((1, len(vocab)), dtype=np.int8)
    index = {s: i for i, s in enumerate(vocab)}
    for s in symptom_slugs:
        if s in index:
            x[0, index[s]] = 1
    if x.sum() == 0:
        return []
    proba = bundle["model"].predict_proba(x)[0]
    classes = bundle["model"].classes_
    order = np.argsort(-proba)[:top_k]
    return [(str(classes[i]), float(proba[i])) for i in order]

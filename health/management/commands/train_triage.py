"""
Train and compare the triage models, save the best one, and write an evaluation report.

    python manage.py train_triage                       # synthetic data from health/knowledge.py
    python manage.py train_triage --kaggle data/Training.csv   # public Kaggle dataset (optional)
"""
from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from health import knowledge as kb
from health import ml


class Command(BaseCommand):
    help = "Train/compare symptom-triage classifiers and save the best model."

    def add_arguments(self, parser):
        parser.add_argument("--kaggle", help="Path to Kaggle 'Disease Prediction Using Machine Learning' Training.csv")
        parser.add_argument("--samples", type=int, default=200, help="Synthetic samples per condition")
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **opts):
        if opts["kaggle"]:
            try:
                X, y, vocab = ml.load_kaggle_dataset(opts["kaggle"])
            except FileNotFoundError as exc:
                raise CommandError(str(exc))
            source = "Kaggle"
        else:
            X, y, vocab = ml.generate_dataset(opts["samples"], seed=opts["seed"])
            source = "synthetic"
        self.stdout.write(f"Training on {len(y)} {source} records, {len(vocab)} symptoms, {len(set(y))} condition groups…")
        result = ml.compare_models(X, y, vocab, seed=opts["seed"], source=source)
        ml.save_model(result, settings.ML_MODEL_DIR)
        for r in result.rows:
            self.stdout.write(f"  {r['model']:<28} CV acc {r['cv_accuracy']:.3f} | test F1 {r['test_f1_macro']:.3f} | "
                              f"noisy F1 {r['noisy_f1_macro']:.3f} | incomplete F1 {r['incomplete_f1_macro']:.3f} | "
                              f"incomplete top-3 {r['incomplete_top3_accuracy']:.3f}")
        self.stdout.write(self.style.SUCCESS(f"Best: {result.best_name} → saved to {settings.ML_MODEL_DIR / ml.MODEL_FILE}"))
        self.write_report(result)

    def write_report(self, result):
        out = settings.REPORTS_DIR
        out.mkdir(parents=True, exist_ok=True)
        names = {c["slug"]: c["name"] for c in kb.CONDITIONS}
        lines = [
            "# Triage model evaluation",
            "",
            f"Generated: {datetime.now():%Y-%m-%d %H:%M}  ",
            f"Data: {result.n_samples} {result.source} records · {len(result.vocab)} symptoms · {len(result.labels)} condition groups  ",
            "Split: 80% train / 20% test (stratified). CV = stratified 5-fold on the training set.",
            "",
            "Test sets:",
            "- **Clean** — held-out records as generated.",
            "- **Noisy** — 5% of symptom values flipped at random.",
            "- **Incomplete** — 40% of each patient's symptoms removed (users rarely report everything).",
            "",
            "| Model | CV accuracy | CV macro-F1 | Test accuracy | Test macro-F1 | Noisy macro-F1 | Incomplete macro-F1 | Incomplete top-3 acc. |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for r in result.rows:
            mark = " **(selected)**" if r["model"] == result.best_name else ""
            lines.append(f"| {r['model']}{mark} | {r['cv_accuracy']:.3f} | {r['cv_f1_macro']:.3f} | {r['test_accuracy']:.3f} | "
                         f"{r['test_f1_macro']:.3f} | {r['noisy_f1_macro']:.3f} | {r['incomplete_f1_macro']:.3f} | {r['incomplete_top3_accuracy']:.3f} |")
        lines += [
            "",
            f"The selected model is the one with the best macro-F1 on the incomplete test set: **{result.best_name}**.",
            "",
            "Safety note: the model's output is never shown as a diagnosis. Red-flag symptoms override it (always *Emergency*), "
            "and predictions below 40% confidence are referred to a general physician.",
        ]
        try:
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(11, 10))
            cm = result.confusion
            ax.imshow(cm, cmap="Greens")
            labels = [names.get(l, l) for l in result.labels]
            ax.set_xticks(range(len(labels)), labels, rotation=90, fontsize=7)
            ax.set_yticks(range(len(labels)), labels, fontsize=7)
            ax.set_xlabel("Predicted")
            ax.set_ylabel("True")
            ax.set_title(f"Confusion matrix — {result.best_name}, incomplete-symptom test set")
            fig.tight_layout()
            fig.savefig(out / "triage_confusion_matrix.png", dpi=130)
            plt.close(fig)
            lines += ["", "![Confusion matrix](triage_confusion_matrix.png)"]
        except ImportError:
            lines += ["", "_Install matplotlib to also save a confusion-matrix image._"]
        (out / "triage_report.md").write_text("\n".join(lines), encoding="utf-8")
        self.stdout.write(f"Report: {out / 'triage_report.md'}")

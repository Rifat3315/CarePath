import shutil
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, override_settings
from sklearn.naive_bayes import BernoulliNB

from health import ml

_TMP = Path(tempfile.mkdtemp(prefix="carepath-test-models-"))


def train_small_model(directory: Path):
    X, y, vocab = ml.generate_dataset(samples_per_condition=60, seed=1)
    model = BernoulliNB(alpha=0.5).fit(X, y)
    result = ml.ComparisonResult(best_name="Naive Bayes (test)", best_model=model, labels=list(model.classes_), vocab=vocab, n_samples=len(y))
    ml.save_model(result, directory)


@override_settings(ML_MODEL_DIR=_TMP, REPORTS_DIR=_TMP / "reports")
class PortalTestCase(TestCase):
    """Loads the real reference data (no demo customers) and a small trained triage model."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", "--no-demo-users", verbosity=0, stdout=open("/dev/null", "w") if Path("/dev/null").exists() else None)
        if not (_TMP / ml.MODEL_FILE).exists():
            train_small_model(_TMP)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()


def cleanup():
    shutil.rmtree(_TMP, ignore_errors=True)

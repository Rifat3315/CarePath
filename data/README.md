# Optional datasets

The triage model trains out of the box on synthetic patient records generated from
`health/knowledge.py`. To also train on the public Kaggle dataset:

1. Download **Disease Prediction Using Machine Learning** (kaushil268) from Kaggle:
   https://www.kaggle.com/kaushil268/disease-prediction-using-machine-learning
2. Put `Training.csv` in this folder.
3. Run `python manage.py train_triage --kaggle data/Training.csv`

Diseases and symptoms that have no match in our knowledge base are dropped
(the mapping is in `health/knowledge.py` → `KAGGLE_DISEASE_MAP` and `health/ml.py` → `KAGGLE_SYMPTOM_MAP`).

# Hospital data

* `dhaka_hospitals.csv` — 309 hospitals in Dhaka (built by `build_dhaka_csv.py`, checked by hand).
* `bangladesh_hospitals.csv` — hospitals, health complexes and clinics in the other 63 districts, built from the
  OpenStreetMap export "Bangladesh Health Facilities" (Humanitarian OpenStreetMap Team, data.humdata.org, GeoPackage):

      python data/build_bangladesh_csv.py path/to/health_facilities.gpkg

* `facilities_sample.csv` — one district hospital per district and the medical colleges, used only where the map has none.

Map data © OpenStreetMap contributors, Open Database Licence (ODbL).

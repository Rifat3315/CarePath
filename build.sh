#!/usr/bin/env bash
# Render build script
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py seed_demo --no-demo-users
if [ ! -f ml_models/triage_model.joblib ]; then python manage.py train_triage; fi

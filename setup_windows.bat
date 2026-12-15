@echo off
REM One-time setup for Windows: virtual env, packages, database, demo data, AI model, payment check.
cd /d "%~dp0"
echo === 1/6 Creating virtual environment (.venv) ===
if not exist .venv ( py -3 -m venv .venv || python -m venv .venv )
call .venv\Scripts\activate.bat || goto :error
echo === 2/6 Installing packages ===
python -m pip install --upgrade pip
findstr /v /i "mysqlclient gunicorn" requirements.txt > requirements-windows.txt
pip install -r requirements-windows.txt pymysql || goto :error
echo === 3/6 Creating the database ===
python manage.py migrate || goto :error
echo === 4/6 Loading demo data (products, hospitals, users, orders) ===
python manage.py seed_demo || goto :error
echo === 5/6 Training the triage model ===
if not exist ml_models\triage_model.joblib python manage.py train_triage
echo === 6/6 Checking payment gateways (needs internet) ===
python manage.py check_payments
echo.
echo Setup finished. Start the site with run.bat and open http://127.0.0.1:8000
echo Admin login: admin@carepath.local / Admin@12345
pause
exit /b 0
:error
echo.
echo Something failed above. Copy the red error text and ask for help.
pause
exit /b 1

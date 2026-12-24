# CarePath

CarePath is a health web app for people in Dhaka. You enter your symptoms, and it tells you how urgent they look, which type of doctor to see, and which hospitals are nearby. It also suggests foods that suit your condition. It does not recommend any medicine.

This is a rebuild of an older PHP project, an online health shopping portal. Our faculty pointed out that recommending medicine can encourage self-medication, so this version suggests food and doctors instead.

Built with Python, Django, MySQL, HTMX and scikit-learn.

## Screenshots

<!-- Add 2 or 3 screenshots here: symptom result, nearest hospitals, chatbot -->

## What it does

- **Symptom checker:** takes symptoms in English, Bangla or Banglish and shows urgency, specialist and possible conditions. Serious symptoms such as chest pain always show as an emergency, whatever the model predicts.
- **Nearest hospitals:** shows the 3 closest hospitals for the specialist you need, based on your area or GPS.
- **Food suggestions:** filtered by allergies, long-term conditions and vegetarian preference.
- **Chatbot:** answers questions about food, specialists, hospitals and orders. It refuses questions about medicine or doses.
- **Shop:** healthy food and health devices, with cash on delivery and SSLCommerz test payment.
- **Staff dashboard:** orders, sales and symptom checks.

## How to run (Windows, Git Bash)

You need Python 3.11 or newer. XAMPP is only needed if you want MySQL.

```bash
git clone https://github.com/Rifat3315/CarePath.git
cd CarePath
python -m venv .venv
source .venv/Scripts/activate
grep -viE "mysqlclient|gunicorn" requirements.txt > requirements-windows.txt
pip install -r requirements-windows.txt pymysql
cp .env.example .env

python manage.py migrate
python manage.py seed_demo
python manage.py train_triage
python manage.py runserver
```

Then open http://127.0.0.1:8000.

- **Database:** leave `DB_ENGINE` empty in `.env` to use SQLite. For MySQL, create a database named `health_portal` and set `DB_ENGINE=mysql`.
- **Demo login:** `seed_demo` prints the local demo accounts in the terminal. Change those passwords before putting the site online.
- **Chatbot:** works without a key using the site's own content. For better answers, add `GEMINI_API_KEY` or `GROQ_API_KEY` to `.env`.
- **Online payment:** add SSLCommerz sandbox keys to `.env`. No real money is used.

Run the tests with `python manage.py test`.

## The symptom model

I compared four models and chose Naive Bayes. It did best when some symptoms were missing, which is how people usually describe a problem.

| Model | F1, all symptoms given | F1, 40% of symptoms missing |
|---|---|---|
| Naive Bayes | 0.959 | 0.758 |
| Logistic Regression | 0.956 | 0.738 |
| Random Forest | 0.943 | 0.702 |
| Gradient Boosting | 0.942 | 0.702 |

The training data is synthetic (7,200 records, 110 symptoms, 36 condition groups), so results with real patients would probably be lower.

## Limitations

- The model has not been tested on real patient data.
- The medical information has not been reviewed by a doctor.
- The hospital list covers the Dhaka area only (309 hospitals). Many departments were guessed from the hospital name, so call before you go.
- Distance is a straight line, not the road distance.

## Credits

Hospital data © OpenStreetMap contributors, ODbL. AI coding tools were used to help develop this project.

CarePath is a student project. It does not diagnose illness or replace a doctor. In an emergency, call 999.

## Author

Md. Rifat Hossain, BCSE, IUBAT

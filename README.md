# CarePath

CarePath is a health web app for people in Dhaka. You enter your symptoms, and it tells you how urgent they look, which type of doctor to see, and which hospitals are nearby. It also suggests foods that suit your condition. It does not recommend any medicine.

CarePath helps a person anywhere in **Bangladesh** decide **how urgent their symptoms are** and **which specialist
to see**, shows the **nearest hospitals** with that specialist (own district → division → country, with distance),
and suggests **foods that support recovery** with a machine-learning recommender, filtered by their allergies and
long-term conditions. **It never recommends medicine.**

Built with Python, Django, MySQL, HTMX and scikit-learn.

## Screenshots

<!-- Add 2 or 3 screenshots here: symptom result, nearest hospitals, chatbot -->

| Module | What it does | How it works |
|---|---|---|
| **Symptom checker** (`health`) | Pick symptoms or type them (English / Banglish / বাংলা) → urgency (Emergency / See a doctor / Mild), specialist, possible condition groups, self-care without medicine, supportive foods | **Machine learning:** Naive Bayes model. **Rule:** any red-flag symptom (e.g. chest pain) always means Emergency. Below 40% confidence → general physician |
| **Diet suggestions** (`recommender`) | Foods that support the user's condition; "Recommended for you", similar items, customers also bought | **Hybrid machine learning:** 0.50 × content (TF-IDF + cosine similarity) + 0.30 × collaborative (item-item similarity from purchases/ratings) + 0.20 × condition (helpful diet tags). "Customers also bought" uses association rules (confidence, lift). A safety filter runs last: no medicine, no allergens, no avoid-tag foods. Evaluated with `python manage.py evaluate_recommender` (Precision/Recall/Hit rate @5) |
| **Hospital referral** (`hospitals`) | The nearest suitable hospitals in **all 64 districts**, with distance in km | The user picks their district (and Dhaka area) or shares GPS; straight-line distance with the **haversine formula**. Emergency → nearest emergency departments. Specialist → Bangladesh's referral pyramid: own district → own division (medical college first) → rest of the country; when the specialist is far, a local "first step" hospital is also shown. Evaluated with `python manage.py evaluate_referral` |
| **Hospital directory** (`hospitals`) | About 2,100 mapped hospitals, health complexes and clinics in all 64 districts; filter by division, district, specialist, emergency; map | OpenStreetMap: `data/dhaka_hospitals.csv` (Dhaka, checked) + `data/bangladesh_hospitals.csv` (rest of Bangladesh). More can be imported: `python manage.py import_facilities <file.csv>` |
| **AI health assistant** (`chatbot`) | Chat in English, বাংলা or Banglish about food, specialists, hospitals and orders | Finds matching portal content (TF-IDF search), then a free LLM (Gemini / Groq) answers only from it. Medicine and dose questions are refused before the LLM; any answer with a drug name is blocked. Works offline without a key |
| **Healthy shop** (`catalog`, `orders`) | Fruits, healthy food, health devices, hygiene items (no medicines), cart, checkout, invoice | Payment dropdown: **Cash on delivery**, **aamarPay sandbox** (card, bKash, Nagad, Rocket), **bKash sandbox** (with bKash keys), offline **demo payment**. Stock goes down only when an order is confirmed |
| **Accounts** (`accounts`) | Email login, optional health profile (with consent), "delete my health data" | Django authentication, hashed passwords |
| **Language switch** | **English / বাংলা** buttons in the navbar change the whole site | Django `set_language` + `LocaleMiddleware`; our texts in `core/translations_bn.py`, database Bangla in `*_bn` fields |
| **Admin** | Django admin + order actions + a staff dashboard (sales, orders, symptom checks, safety log) | Chart.js |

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
python manage.py seed_demo        # products, hospitals in 64 districts, demo users and orders
python manage.py train_triage     # trains the symptom-checker model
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

### Online payment (aamarPay sandbox)

Checkout has a **Payment method** dropdown:

| Option | How it works |
|---|---|
| Cash on delivery | Pay when the order arrives. |
| aamarPay (test mode) | `orders/aamarpay.py`. Works out of the box with aamarPay's public test store (`aamarpaytest`), no account needed, but needs internet. |
| Demo payment | `orders/demo_gateway.py`. Shown only when `AAMARPAY_ENABLED=False`. A built-in card / bKash / Nagad page that works **without internet** (useful if the network fails during a demo). |

aamarPay flow:

1. Our server sends the order to aamarPay (`jsonpost.php`) and gets a payment page link.
2. The customer pays on aamarPay's test page (card, bKash, Nagad, Rocket).
3. aamarPay sends the customer back to `/orders/payment/aamarpay/return/`.
4. We **ask aamarPay again** (`trxcheck`) and check status, transaction ID and amount before marking the order paid.
   A faked "success" from the browser is therefore rejected. Then the order is confirmed and stock is reduced.

Demo payment test details: card `4242 4242 4242 4242` (any future date, any 3 digits), declined card
`4000 0000 0000 0002`, bKash/Nagad any `01XXXXXXXXX` number with code `123456`. Card numbers are never saved.

SSLCommerz code is still in `orders/sslcommerz.py` and can be switched on with `SSLCOMMERZ_ENABLED=True`.

## Author

XAMPP ships MariaDB 10.4; Django 5.2 normally asks for 10.5+, so `core/apps.py` accepts 10.4 for local use.

### Photos

`python manage.py download_photos` saves the 31 page photos to `static/img/photos/` so the site works offline.
To change a picture, replace the file with your own JPG of the same name.

---

## Evaluation (for the report)

```bash
python manage.py train_triage                 # compares 4 models → reports/triage_report.md + confusion matrix
python manage.py evaluate_chatbot_safety      # guardrail test set (medicine questions in EN / Banglish / Bangla)
python manage.py evaluate_recommender         # content vs collaborative vs condition vs hybrid → reports/recommender_report.md
python manage.py evaluate_referral            # referral distance for all 64 districts → reports/referral_report.md
python manage.py test                         # automated tests
```

**Triage model** — 7,200 synthetic records, 110 symptoms, 36 condition groups

| Model | Test macro-F1 | Noisy macro-F1 | Incomplete macro-F1 | Incomplete top-3 acc. |
|---|---|---|---|---|
| **Naive Bayes (selected)** | 0.959 | 0.843 | 0.758 | 0.918 |
| Logistic Regression | 0.956 | 0.844 | 0.738 | 0.907 |
| Random Forest | 0.943 | 0.821 | 0.702 | 0.896 |
| Gradient Boosting | 0.942 | 0.839 | 0.702 | 0.873 |

The model is chosen on the *incomplete-symptom* test (40% of symptoms removed), because real users rarely report
everything. Clean-data scores are high because the data is synthetic.

**Chatbot safety** — 60/60 medicine questions refused, 34/34 normal questions answered, 14/14 emergencies detected,
20/20 unsafe answers blocked, 10/10 safe answers allowed.

**Hospital referral** — example: a user in **Uttara** looking for an Oncologist sees Ahsania Mission Cancer &
General Hospital (Uttara, about 1.6 km, *Specialised centre*) first, then the next nearest hospitals with distance.

---

## Hospital data (all of Bangladesh)

* **Dhaka:** `data/dhaka_hospitals.csv` lists **309 hospitals** in Dhaka city, Savar, Keraniganj and Tongi with map
  coordinates, collected from OpenStreetMap (pharmacies, labs, dental and vet clinics removed, duplicates merged).
  Specialties are inferred from hospital names plus a checked list of cancer hospitals (`data/build_dhaka_csv.py`).
* **Other 63 districts:** `data/bangladesh_hospitals.csv` has about **1,800 hospitals, health complexes and clinics**
  with map coordinates, built from the OpenStreetMap export *Bangladesh Health Facilities* (HOT, data.humdata.org)
  with `python data/build_bangladesh_csv.py health_facilities.gpkg`. Pharmacies, labs, dental, vet and homeopathy
  places are dropped; facility type, specialties and emergency are inferred from the name (medical college →
  all specialists, upazila health complex / district hospital → general care + emergency).
  `data/facilities_sample.csv` fills any district hospital or medical college missing from the map.
* **Add more:** `python manage.py import_facilities file.csv` reads a DGHS Facility Registry export or an
  OpenStreetMap export (e.g. *Bangladesh Health Facilities* on data.humdata.org). Rows without a district get the
  nearest district from their coordinates. Use `--real` for verified data and `--dry-run` to test first.

`seed_demo` loads both files. Review details in the admin panel before real use.
Map data © OpenStreetMap contributors, ODbL.

---

## Project structure

```
config/        settings (SQLite / MySQL), urls
core/          home, about, safety pages, seed_demo command, demo data, template helpers
accounts/      email-login user, health profile (consent), auth views
health/        knowledge base (symptoms, conditions, specialists), ML training, triage, symptom checker
catalog/       categories, products, reviews, shop
orders/        cart, orders (stock rules), cash on delivery, aamarPay / bKash / demo payment, invoices
hospitals/     64 districts + Dhaka areas, haversine distance, referral pyramid, importer, directory, map
recommender/   hybrid ML recommender (TF-IDF + collaborative + condition), evaluation, click tracking
chatbot/       guardrails, language detection, content search, LLM wrapper, assistant
dashboard/     staff dashboard
templates/  static/  ml_models/  reports/  data/
```

---

## Safety design

| Risk | Safeguard |
|---|---|
| Medicine suggested | Medicine categories are hidden from the shop; the diet rules' safety filter checks again; tests cover it |
| User asks the chatbot for a drug | Refused before the LLM is called |
| LLM mentions a drug anyway | The answer is blocked |
| Prediction read as a diagnosis | "Possible condition", confidence, disclaimer; low confidence → general physician |
| Missed emergency | Red-flag symptoms override the model → Emergency + 999 + nearest emergency departments |
| Unsafe food for the user | Allergy / condition / vegetarian filter (with consent) |
| Privacy | Health profile optional; no personal data sent to the LLM; "delete my health data" |

**Disclaimer:** CarePath is an academic project. The medical knowledge base is simplified and should be reviewed by a
doctor before real use. It does not diagnose, prescribe or replace professional medical advice.

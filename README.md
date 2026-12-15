# CarePath — AI-Assisted Health Portal with Diet Recommendation and Doctor Referral System

Practicum project (BCSE, IUBAT) · Python · Django · MySQL · HTMX · scikit-learn · free LLM API · **Total cost: 0 BDT**

CarePath helps a person in **Dhaka** decide **how urgent their symptoms are** and **which specialist to see**,
shows the **nearest Dhaka hospitals** with that specialist (with distance), and suggests **foods that support
recovery**, filtered by their allergies and long-term conditions. **It never recommends medicine.**

It is a rebuild of the earlier PHP project *"Online Health Shopping Portal with Product Recommendation System"*,
redesigned after faculty feedback that recommending medicine encourages self-medication.

---

## Features

| Module | What it does | How it works |
|---|---|---|
| **Symptom checker** (`health`) | Pick symptoms or type them (English / Banglish / বাংলা) → urgency (Emergency / See a doctor / Mild), specialist, possible condition groups, self-care without medicine, supportive foods | **Machine learning:** Naive Bayes model. **Rule:** any red-flag symptom (e.g. chest pain) always means Emergency. Below 40% confidence → general physician |
| **Diet suggestions** (`recommender`) | Foods that support the user's condition; "Recommended for you", similar items, customers also bought | **Rule-based:** each condition lists helpful and avoid diet tags; products are ranked by how many helpful tags they have, then a safety filter removes medicine, allergens, avoid-tag foods and non-veg items for vegetarians |
| **Hospital referral** (`hospitals`) | The nearest 3 Dhaka hospitals for the need, with distance in km | The user picks their Dhaka area (e.g. Uttara) or shares GPS; straight-line distance with the **haversine formula**; emergency → only hospitals with an emergency department |
| **Hospital directory** (`hospitals`) | 309 real Dhaka hospitals; filter by specialist, area, emergency; map | Data from OpenStreetMap (`data/dhaka_hospitals.csv`) |
| **AI health assistant** (`chatbot`) | Chat in English, বাংলা or Banglish about food, specialists, hospitals and orders | Finds matching portal content (TF-IDF search), then a free LLM (Gemini / Groq) answers only from it. Medicine and dose questions are refused before the LLM; any answer with a drug name is blocked. Works offline without a key |
| **Healthy shop** (`catalog`, `orders`) | Fruits, healthy food, health devices, hygiene items (no medicines), cart, checkout, invoice | **Cash on delivery** + **SSLCommerz sandbox** (test card payment). Stock goes down only when an order is confirmed |
| **Accounts** (`accounts`) | Email login, optional health profile (with consent), "delete my health data" | Django authentication, hashed passwords |
| **Bilingual output** | Every result in English with Bangla in brackets, e.g. *Medicine Specialist (মেডিসিন বিশেষজ্ঞ)* | Bangla names stored next to English ones |
| **Admin** | Django admin + order actions + a staff dashboard (sales, orders, symptom checks, safety log) | Chart.js |

---

## Quick start (Windows, Git Bash)

> Requirements: Python 3.11+ and XAMPP (MySQL).

```bash
cd /c/Users/HP/Projects/ai-health-portal
python -m venv .venv
source .venv/Scripts/activate
grep -v -i -E "mysqlclient|gunicorn" requirements.txt > requirements-windows.txt
pip install -r requirements-windows.txt pymysql

# MySQL: XAMPP → Start MySQL; phpMyAdmin → new database "health_portal" (utf8mb4_unicode_ci)
# .env: DB_ENGINE=mysql   (or leave it empty to use SQLite, no XAMPP needed)

python manage.py migrate
python manage.py seed_demo        # products, 309 Dhaka hospitals, demo users and orders
python manage.py train_triage     # trains the symptom-checker model
python manage.py runserver
```

Open http://127.0.0.1:8000 — or double-click `setup_windows.bat` once and `run.bat` after that.

| Login | Email | Password |
|---|---|---|
| Admin (dashboard + admin panel) | `admin@carepath.local` | `Admin@12345` |
| Demo customer (has orders + diabetes profile) | `nusrat.diabetes0@demo.carepath.local` | `Demo@12345` |

### Free AI chatbot

Get a free key from https://aistudio.google.com/apikey (or https://console.groq.com/keys), put it in `.env` as
`GEMINI_API_KEY=...` (or `GROQ_API_KEY=...`) and restart. Without a key the assistant answers from portal content.
Only the question and portal text are sent, never the user's name, email, phone or address.

### Online payment (SSLCommerz sandbox)

Checkout always offers **Cash on delivery**. With `SSLCOMMERZ_STORE_ID` and `SSLCOMMERZ_STORE_PASSWORD` in `.env`
(the public test store is `testbox` / `qwerty`, or register at https://developer.sslcommerz.com/registration/),
an **SSLCommerz** option appears. No real money moves. Flow (`orders/sslcommerz.py`):

1. Our server asks SSLCommerz for a payment page and sends the customer there.
2. The customer pays on the SSLCommerz test page.
3. SSLCommerz sends the customer back to our success / fail / cancel page.
4. On success we **validate the payment with SSLCommerz again** (status, amount, transaction ID) before marking the
   order paid and confirmed. A repeated success call cannot pay twice.

`python manage.py check_payments` tests your SSLCommerz keys.

### XAMPP note

XAMPP ships MariaDB 10.4; Django 5.2 normally asks for 10.5+, so `core/apps.py` accepts 10.4 for local use.

### Photos

`python manage.py download_photos` saves the 31 page photos to `static/img/photos/` so the site works offline.
To change a picture, replace the file with your own JPG of the same name.

---

## Evaluation (for the report)

```bash
python manage.py train_triage                 # compares 4 models → reports/triage_report.md + confusion matrix
python manage.py evaluate_chatbot_safety      # guardrail test set (medicine questions in EN / Banglish / Bangla)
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

## Dhaka hospital data

`data/dhaka_hospitals.csv` lists **309 hospitals** in Dhaka city, Savar, Keraniganj and Tongi with map coordinates,
collected from OpenStreetMap (pharmacies, labs, dental and vet clinics removed, duplicates merged).
`seed_demo` loads it. OpenStreetMap rarely records departments, so specialties are inferred from hospital names plus
a checked list of cancer hospitals (`data/build_dhaka_csv.py`). Review details in the admin panel before real use.
Map data © OpenStreetMap contributors, ODbL. **Future work:** extend to all of Bangladesh with the DGHS facility list.

---

## Project structure

```
config/        settings (SQLite / MySQL), urls
core/          home, about, safety pages, seed_demo command, demo data, template helpers
accounts/      email-login user, health profile (consent), auth views
health/        knowledge base (symptoms, conditions, specialists), ML training, triage, symptom checker
catalog/       categories, products, reviews, shop
orders/        cart, orders (stock rules), cash on delivery + SSLCommerz sandbox, invoices
hospitals/     Dhaka areas, haversine distance, referral rules, directory, map
recommender/   rule-based diet suggestions, click tracking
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

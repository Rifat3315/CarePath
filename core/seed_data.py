"""Demo data for CarePath. All hospital entries are SAMPLE data (is_demo=True)."""

CATEGORIES = [
    # slug, name, icon, description
    ("fresh-fruits", "Fresh fruits", "bi-apple", "Seasonal and local fruit"),
    ("vegetables", "Vegetables & greens", "bi-flower1", "Fresh vegetables and leafy greens"),
    ("grains-pulses", "Grains & pulses", "bi-basket", "Whole grains, rice and lentils"),
    ("dairy-protein", "Dairy, eggs & protein", "bi-egg", "Milk, yogurt, eggs, fish and lean meat"),
    ("nuts-seeds", "Nuts & seeds", "bi-circle", "Healthy fats and protein"),
    ("drinks-pantry", "Drinks & pantry", "bi-cup-hot", "Tea, honey and kitchen basics"),
    ("health-devices", "Health devices", "bi-heart-pulse", "Thermometers, BP monitors and more"),
    ("hygiene-care", "Hygiene & care", "bi-droplet", "Masks, sanitiser and mosquito protection"),
]

# name, category, price, unit, stock, emoji, tags, allergens, vegetarian, nutrition_note, description
PRODUCTS = [
    ("Guava (Peyara)", "fresh-fruits", 120, "kg", 80, "🍏", ["vitamin-c", "high-fiber", "low-sugar", "antioxidant"], [], True,
     "One of the richest local sources of vitamin C.", "Crunchy local guava, picked fresh. A great everyday fruit for immunity and digestion."),
    ("Amloki (Indian gooseberry)", "fresh-fruits", 200, "kg", 40, "🫒", ["vitamin-c", "antioxidant", "low-sugar"], [], True,
     "Very high in vitamin C; sour taste.", "Fresh amloki, perfect raw with a pinch of salt or in chutney."),
    ("Malta (orange)", "fresh-fruits", 220, "kg", 60, "🍊", ["vitamin-c", "citrus", "hydrating"], ["citrus-fruit"], True,
     "Juicy and rich in vitamin C.", "Sweet green-skinned malta oranges."),
    ("Lemon (Lebu)", "fresh-fruits", 80, "dozen", 50, "🍋", ["vitamin-c", "citrus"], ["citrus-fruit"], True,
     "Adds vitamin C and flavour to water and meals.", "Fresh kagzi lemons."),
    ("Ripe papaya", "fresh-fruits", 90, "kg", 45, "🍈", ["high-fiber", "soft-food", "vitamin-c", "antioxidant"], [], True,
     "Soft, gentle on the stomach and high in fibre.", "Sweet ripe papaya, easy to digest."),
    ("Sagor banana", "fresh-fruits", 120, "dozen", 70, "🍌", ["potassium-rich", "soft-food"], [], True,
     "Good source of potassium and quick energy.", "Ripe sagor kola bananas."),
    ("Apple", "fresh-fruits", 280, "kg", 60, "🍎", ["high-fiber", "antioxidant"], [], True,
     "Soluble fibre (pectin) supports digestion.", "Crisp imported red apples."),
    ("Pomegranate (Anar)", "fresh-fruits", 450, "kg", 30, "🍎", ["antioxidant", "vitamin-c"], [], True,
     "Rich in antioxidants.", "Juicy pomegranates with deep red seeds."),
    ("Watermelon", "fresh-fruits", 250, "piece", 25, "🍉", ["hydrating", "antioxidant"], [], True,
     "About 90% water — great on hot days.", "Whole local watermelon (3–4 kg)."),
    ("Green coconut (Daab)", "fresh-fruits", 100, "piece", 60, "🥥", ["hydrating", "potassium-rich"], [], True,
     "Natural electrolytes and fluids.", "Fresh green coconut with sweet water."),
    ("Himsagar mango", "fresh-fruits", 150, "kg", 40, "🥭", ["vitamin-c", "high-sugar"], [], True,
     "Sweet seasonal fruit; enjoy in moderation if you watch sugar.", "Fragrant Himsagar mangoes from Rajshahi."),
    ("Dates (Khejur)", "fresh-fruits", 350, "pack", 40, "🌴", ["iron-rich", "high-sugar", "high-fiber"], [], True,
     "Energy-dense; contains iron and fibre. 500 g pack.", "Soft dates, 500 g pack."),
    ("Black plum (Kalojam)", "fresh-fruits", 250, "kg", 25, "🫐", ["low-sugar", "antioxidant"], [], True,
     "Low glycaemic seasonal fruit.", "Fresh kalojam, in season."),

    ("Spinach (Palong shak)", "vegetables", 30, "piece", 60, "🥬", ["iron-rich", "high-fiber", "high-oxalate"], [], True,
     "Leafy green with iron and folate. One bundle.", "Fresh spinach bundle."),
    ("Red amaranth (Lal shak)", "vegetables", 25, "piece", 60, "🥬", ["iron-rich", "high-fiber"], [], True,
     "Iron-rich local leafy green. One bundle.", "Fresh lal shak bundle."),
    ("Bottle gourd (Lau)", "vegetables", 60, "piece", 40, "🥒", ["hydrating", "low-fat", "soft-food", "low-sodium"], [], True,
     "Light, watery and easy to digest.", "Tender bottle gourd."),
    ("Bitter gourd (Korola)", "vegetables", 100, "kg", 40, "🥒", ["low-sugar", "high-fiber"], [], True,
     "Low-calorie vegetable often eaten in diabetic diets.", "Fresh korola."),
    ("Carrot", "vegetables", 80, "kg", 60, "🥕", ["antioxidant", "high-fiber"], [], True,
     "Rich in beta-carotene (vitamin A).", "Sweet carrots."),
    ("Sweet pumpkin (Misti kumra)", "vegetables", 60, "kg", 40, "🎃", ["high-fiber", "antioxidant", "soft-food"], [], True,
     "Soft when cooked; rich in beta-carotene.", "Fresh sweet pumpkin."),
    ("Broccoli", "vegetables", 120, "piece", 30, "🥦", ["high-fiber", "calcium-rich", "antioxidant"], [], True,
     "Fibre, vitamin C and calcium.", "Fresh green broccoli head."),
    ("Tomato", "vegetables", 80, "kg", 60, "🍅", ["antioxidant", "potassium-rich"], [], True,
     "Contains lycopene and potassium.", "Red tomatoes."),
    ("Sweet potato (Misti alu)", "vegetables", 70, "kg", 50, "🍠", ["high-fiber", "potassium-rich"], [], True,
     "Fibre-rich, filling carbohydrate.", "Local sweet potatoes."),
    ("Ginger (Ada)", "vegetables", 60, "pack", 50, "🫚", ["antioxidant"], [], True,
     "Popular in warm drinks. 250 g pack.", "Fresh ginger, 250 g."),

    ("Red rice (Lal chal)", "grains-pulses", 110, "kg", 80, "🌾", ["whole-grain", "high-fiber", "low-sugar"], [], True,
     "Whole-grain rice with more fibre than white rice.", "Unpolished red rice."),
    ("Rolled oats", "grains-pulses", 320, "pack", 50, "🥣", ["whole-grain", "high-fiber", "low-sugar"], ["gluten"], True,
     "Beta-glucan fibre; 500 g pack.", "Whole rolled oats, 500 g."),
    ("Brown atta (Lal atta)", "grains-pulses", 75, "kg", 60, "🌾", ["whole-grain", "high-fiber"], ["gluten"], True,
     "Whole-wheat flour for roti.", "Chakki-ground whole-wheat flour."),
    ("Masoor dal (red lentil)", "grains-pulses", 140, "kg", 70, "🫘", ["protein-rich", "iron-rich", "high-fiber", "soft-food"], [], True,
     "Plant protein and iron.", "Clean red lentils."),
    ("Mung dal", "grains-pulses", 160, "kg", 60, "🫘", ["protein-rich", "soft-food"], [], True,
     "Light, easy-to-digest lentil.", "Yellow mung dal."),
    ("Chickpeas (Chola)", "grains-pulses", 120, "kg", 60, "🫘", ["protein-rich", "high-fiber"], [], True,
     "Protein and fibre.", "Whole chickpeas."),
    ("Flattened rice (Chira)", "grains-pulses", 90, "kg", 50, "🍚", ["soft-food"], [], True,
     "Light and easy to digest.", "Thin chira."),

    ("Plain yogurt (Tok doi)", "dairy-protein", 120, "pack", 40, "🥛", ["probiotic", "calcium-rich", "protein-rich"], ["dairy"], True,
     "Live cultures support gut health. 500 g.", "Unsweetened set yogurt, 500 g."),
    ("Sweet yogurt (Misti doi)", "dairy-protein", 150, "pack", 30, "🍮", ["high-sugar", "calcium-rich"], ["dairy"], True,
     "A sweet treat — high in sugar. 500 g.", "Traditional Bogura-style misti doi."),
    ("Pasteurised milk", "dairy-protein", 95, "litre", 60, "🥛", ["calcium-rich", "protein-rich"], ["dairy"], True,
     "Calcium and protein.", "Fresh pasteurised milk, 1 litre."),
    ("Farm eggs", "dairy-protein", 150, "dozen", 60, "🥚", ["protein-rich"], ["egg"], False,
     "High-quality protein.", "Brown farm eggs."),
    ("Rui fish", "dairy-protein", 380, "kg", 30, "🐟", ["protein-rich", "omega-3", "low-fat"], ["seafood"], False,
     "Lean protein with omega-3.", "Fresh river rui, cleaned."),
    ("Mola fish (small fish)", "dairy-protein", 400, "kg", 20, "🐟", ["calcium-rich", "omega-3", "protein-rich"], ["seafood"], False,
     "Eaten whole with bones — rich in calcium.", "Fresh mola fish."),
    ("Chicken breast", "dairy-protein", 420, "kg", 30, "🍗", ["protein-rich", "low-fat"], [], False,
     "Lean protein.", "Boneless chicken breast."),
    ("Paneer", "dairy-protein", 180, "pack", 30, "🧀", ["protein-rich", "calcium-rich"], ["dairy"], True,
     "Vegetarian protein. 200 g.", "Fresh cottage cheese, 200 g."),
    ("Tofu", "dairy-protein", 150, "pack", 25, "🧈", ["protein-rich", "low-fat"], ["soy"], True,
     "Plant protein. 300 g.", "Firm tofu, 300 g."),

    ("Almonds", "nuts-seeds", 380, "pack", 40, "🌰", ["protein-rich", "antioxidant"], ["nuts"], True,
     "Healthy fats, vitamin E. 250 g.", "Raw almonds, 250 g."),
    ("Walnuts", "nuts-seeds", 450, "pack", 30, "🌰", ["omega-3", "antioxidant"], ["nuts"], True,
     "Plant omega-3 fats. 250 g.", "Walnut kernels, 250 g."),
    ("Flax seeds (Tishi)", "nuts-seeds", 120, "pack", 40, "🌱", ["omega-3", "high-fiber"], [], True,
     "Fibre and plant omega-3. 250 g.", "Whole flax seeds, 250 g."),
    ("Peanuts (Badam)", "nuts-seeds", 160, "pack", 50, "🥜", ["protein-rich"], ["nuts"], True,
     "Affordable protein. 500 g.", "Roasted peanuts, 500 g."),
    ("Chia seeds", "nuts-seeds", 250, "pack", 30, "🌱", ["omega-3", "high-fiber"], [], True,
     "Soluble fibre; swells in water. 200 g.", "Chia seeds, 200 g."),
    ("Pumpkin seeds", "nuts-seeds", 280, "pack", 25, "🎃", ["iron-rich", "protein-rich"], [], True,
     "Iron, zinc and protein. 200 g.", "Raw pumpkin seeds, 200 g."),

    ("Green tea", "drinks-pantry", 220, "pack", 40, "🍵", ["antioxidant", "caffeinated"], [], True,
     "Contains caffeine. 100 g.", "Sylhet green tea leaves, 100 g."),
    ("Tulsi-ginger herbal tea", "drinks-pantry", 160, "pack", 40, "🫖", ["antioxidant", "hydrating"], [], True,
     "Caffeine-free warm drink. 25 bags.", "Caffeine-free herbal tea, 25 bags."),
    ("Sundarbans honey", "drinks-pantry", 450, "pack", 30, "🍯", ["high-sugar", "soft-food"], [], True,
     "Natural sugar — use in small amounts. 500 g.", "Raw honey, 500 g."),
    ("Low-sodium salt", "drinks-pantry", 120, "pack", 40, "🧂", ["low-sodium"], [], True,
     "Less sodium than regular salt. 500 g.", "Potassium-blend low-sodium salt, 500 g."),
    ("Spicy chanachur", "drinks-pantry", 80, "pack", 50, "🌶️", ["spicy", "high-fat"], ["nuts"], True,
     "Fried, spicy snack — an occasional treat. 250 g.", "Classic spicy snack mix, 250 g."),
    ("Mango juice drink", "drinks-pantry", 120, "litre", 40, "🧃", ["high-sugar"], [], True,
     "Sweetened drink — high in sugar.", "Packaged mango drink, 1 litre."),
    ("Dark chocolate 85%", "drinks-pantry", 350, "pack", 20, "🍫", ["antioxidant", "caffeinated", "high-fat"], ["dairy"], True,
     "Low sugar, contains caffeine. 100 g.", "85% cocoa dark chocolate bar."),

    ("Digital thermometer", "health-devices", 350, "piece", 40, "🌡️", ["monitoring"], [], True,
     "Check fever accurately at home.", "Fast-reading digital thermometer."),
    ("Digital BP monitor", "health-devices", 2800, "piece", 15, "🩺", ["monitoring"], [], True,
     "Track blood pressure at home and share readings with your doctor.", "Automatic upper-arm blood-pressure monitor."),
    ("Glucometer kit", "health-devices", 1800, "piece", 15, "🩸", ["monitoring"], [], True,
     "Track blood sugar as advised by your doctor.", "Blood glucose meter with 25 strips."),
    ("Pulse oximeter", "health-devices", 1500, "piece", 20, "🫀", ["monitoring"], [], True,
     "Checks oxygen level and pulse.", "Fingertip pulse oximeter."),
    ("Digital weighing scale", "health-devices", 1200, "piece", 15, "⚖️", ["monitoring"], [], True,
     "Keep track of your weight.", "Glass digital bathroom scale."),
    ("Steam inhaler", "health-devices", 900, "piece", 15, "♨️", ["hygiene"], [], True,
     "Steam can ease a blocked nose.", "Electric facial steam inhaler."),

    ("Mosquito net", "hygiene-care", 650, "piece", 30, "🛏️", ["hygiene"], [], True,
     "Protects against dengue and malaria mosquitoes.", "Double-bed mosquito net."),
    ("Face masks (50)", "hygiene-care", 200, "pack", 50, "😷", ["hygiene"], [], True,
     "Helps reduce the spread of respiratory infections.", "3-ply disposable masks, box of 50."),
    ("Hand sanitiser", "hygiene-care", 150, "piece", 50, "🧴", ["hygiene"], [], True,
     "Clean hands when soap is not available.", "70% alcohol hand sanitiser, 250 ml."),
    ("Hot water bag", "hygiene-care", 350, "piece", 20, "♨️", ["hygiene"], [], True,
     "Warmth for aches and cramps.", "Rubber hot water bag, 2 litres."),
]

# slug, name, area, lat, lng, emergency, specialties, address
ARTICLES = [
    ("Why CarePath never suggests medicine", "portal",
     "CarePath does not suggest, compare or give doses of any medicine. Taking medicine without a doctor can hide a serious "
     "illness, cause side effects and, for antibiotics, lead to resistance. Instead, CarePath tells you how urgent your symptoms "
     "may be, which specialist to see and which hospitals have that specialist. It also suggests foods that support recovery."),
    ("Danger signs: when to go to emergency", "emergency",
     "Call 999 or go to the nearest hospital emergency department immediately for: chest pain or pressure, pain spreading to the "
     "arm or jaw, severe difficulty breathing, fainting, seizure, face drooping, sudden weakness on one side, slurred speech, sudden "
     "confusion, sudden severe headache, vomiting blood, bleeding from gums or nose during dengue, swelling of the face, lips or throat, "
     "or severe constant stomach pain."),
    ("How to use the symptom checker", "portal",
     "Open Symptom Checker, tick your symptoms or type them in English, Banglish or Bangla, and press Check. You will see an urgency "
     "level (emergency, see a doctor, or mild), the recommended specialist, possible condition groups and supportive foods. It is not a "
     "diagnosis — always confirm with a doctor."),
    ("Dengue: warning signs and diet support", "diet",
     "Dengue causes high fever, severe headache, pain behind the eyes, joint and muscle pain and sometimes a rash. See a doctor for a "
     "blood test. Drink plenty of fluids such as water, green coconut water and soups, and eat soft fresh food like papaya. Warning signs "
     "like bleeding, severe stomach pain, repeated vomiting or extreme tiredness need emergency care. Use a mosquito net and remove "
     "standing water to prevent dengue."),
    ("Diet tips for diabetes", "diet",
     "Choose whole grains such as red rice, brown atta and oats, plenty of vegetables like bitter gourd and leafy greens, lentils and "
     "low-sugar fruits like guava, kalojam and apple. Limit sweets, misti doi, sweet drinks, honey and very ripe mango. Eat at regular "
     "times. A glucometer helps you track sugar levels as your doctor advises. See an endocrinologist (diabetes specialist) for treatment."),
    ("Diet tips for high blood pressure", "diet",
     "Reduce salt — try low-sodium salt and avoid salty snacks like chanachur. Eat potassium-rich foods such as bananas, green coconut "
     "water, sweet potato and tomato, plus whole grains and vegetables. Limit fried food and caffeine. Check your blood pressure at home "
     "with a BP monitor and see a cardiologist or medicine specialist."),
    ("Eating for acidity and GERD", "diet",
     "Eat smaller meals, do not lie down within 2–3 hours of eating, and limit oily, spicy and fried food, citrus fruits, tea and coffee. "
     "Soft, low-fat foods such as oats, bottle gourd, papaya and plain yogurt are usually gentle. See a gastroenterologist if symptoms "
     "are frequent or if you have black stool or trouble swallowing."),
    ("Diarrhoea: staying hydrated", "diet",
     "The most important thing during diarrhoea is replacing fluids. Drink oral rehydration solution (ORS), safe water and green coconut "
     "water often. Eat soft foods like chira, banana, rice and plain yogurt. See a doctor if there is blood in the stool, high fever, "
     "signs of dehydration (very dry mouth, little urine, dizziness), or if a child or older person is affected."),
    ("Iron-rich foods for anaemia", "diet",
     "Iron-rich foods include red amaranth (lal shak), spinach, masoor dal, dates, pumpkin seeds, eggs and fish. Eating vitamin C foods "
     "like guava, amloki or lemon at the same meal helps your body absorb iron. Tea with meals reduces iron absorption. Anaemia should be "
     "confirmed with a blood test by a doctor."),
    ("Placing and tracking an order", "portal",
     "Add products to your cart, open the cart and press Checkout. Choose cash on delivery or online payment. Your order starts as Pending; "
     "after we confirm it, stock is reserved and it moves to Confirmed, then Shipped and Delivered. You can follow it from My Orders and "
     "print an invoice."),
    ("Cancelling an order and delivery charges", "portal",
     "You can cancel an order yourself while it is still Pending, from the order page. After confirmation, please contact us. Delivery "
     "costs Tk 60 inside Dhaka and is free for orders of Tk 1,500 or more."),
    ("Your health profile and privacy", "portal",
     "The health profile is optional. If you consent, your allergies and long-term conditions are used only to hide foods that may not "
     "suit you and to show supportive foods. It is never used to suggest medicine and is never sent to the AI service. You can delete "
     "it at any time from My Account."),
    ("Protecting yourself from mosquitoes", "diet",
     "Sleep under a mosquito net, cover water containers, empty flower pots and tyres where water collects, and wear long sleeves in the "
     "early morning and evening. These steps help prevent dengue and malaria."),
    ("জ্বর হলে কী করবেন", "diet",
     "জ্বর হলে বিশ্রাম নিন এবং প্রচুর পানি, ডাবের পানি ও তরল খাবার খান। থার্মোমিটার দিয়ে জ্বর মাপুন। তিন দিনের বেশি জ্বর থাকলে, খুব বেশি জ্বর হলে, "
     "শ্বাসকষ্ট, তীব্র মাথা ব্যথা বা শরীরে র‍্যাশ দেখা দিলে মেডিসিন বিশেষজ্ঞ ডাক্তার দেখান। ডেঙ্গুর মৌসুমে রক্ত পরীক্ষা করান। নিজে নিজে ওষুধ খাবেন না।"),
    ("ডায়াবেটিসে কী খাবেন", "diet",
     "লাল চাল, লাল আটা, ওটস, শাকসবজি, করলা, ডাল এবং পেয়ারা, কালোজাম ও আপেলের মতো কম মিষ্টি ফল খান। মিষ্টি, মিষ্টি দই, কোমল পানীয় ও মধু কম খান। "
     "নিয়মিত সময়ে খান এবং ডায়াবেটিস বিশেষজ্ঞ (এন্ডোক্রাইনোলজিস্ট) দেখান।"),
]

# persona name, preferred tags, profile conditions, allergies, vegetarian
PERSONAS = [
    ("diabetes", ["low-sugar", "whole-grain", "high-fiber", "monitoring"], ["diabetes"], [], False),
    ("blood-pressure", ["low-sodium", "potassium-rich", "monitoring", "whole-grain"], ["hypertension"], [], False),
    ("gut-health", ["probiotic", "soft-food", "low-fat", "high-fiber"], ["gerd"], [], True),
    ("fitness", ["protein-rich", "omega-3", "calcium-rich"], [], [], False),
    ("iron", ["iron-rich", "vitamin-c", "protein-rich"], ["anemia"], [], False),
    ("immunity", ["vitamin-c", "antioxidant", "hydrating", "hygiene"], [], ["nuts"], True),
    ("family-care", ["hygiene", "monitoring", "soft-food", "hydrating"], [], ["dairy"], False),
]

FIRST_NAMES = ["Nusrat", "Tanvir", "Farhana", "Rakib", "Sadia", "Imran", "Mithila", "Arif", "Jannat", "Shuvo", "Tasnim",
               "Mahmud", "Sumaiya", "Rifat", "Ayesha", "Fahim", "Nadia", "Sabbir", "Lamia", "Hasib", "Priya", "Tamim",
               "Rumana", "Jubayer", "Sharmin", "Nayeem", "Anika", "Kamrul", "Afsana", "Zahid"]
LAST_NAMES = ["Rahman", "Hossain", "Akter", "Islam", "Chowdhury", "Ahmed", "Khan", "Sarker", "Begum", "Uddin"]

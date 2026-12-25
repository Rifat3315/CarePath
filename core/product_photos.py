"""
Real photos for each product, from Wikipedia / Wikimedia Commons.

`python manage.py download_photos` (needs internet) looks up the lead picture of the Wikipedia article listed
for each product and saves it as static/img/products/<product-slug>.jpg, with its author and licence in
static/img/products/credits.json (shown on the /photos/ page). Products without a downloaded photo keep
using a photo of their category.

The first article that has a picture is used, so a product can list more than one.
Some articles open with a flower, tree or drawing instead of the food: for those, KEYWORDS lists words to look for
in the article's other picture file names (e.g. "fruit"), and the first matching photo is used.

Better photo for one product? Either
  * upload it in the admin panel (Products -> the product -> Image), which always wins, or
  * put a JPG named <product-slug>.jpg in static/img/products/.
Re-download chosen products:  python manage.py download_photos --products bitter-gourd-korola black-plum-kalojam
"""

ARTICLES = {
    # dairy, eggs & protein
    "chicken-breast": ["Chicken as food"], "farm-eggs": ["Egg as food", "Chicken egg"],
    "mola-fish-small-fish": ["Mola carplet", "Amblypharyngodon mola"], "paneer": ["Paneer"],
    "pasteurised-milk": ["Milk"], "plain-yogurt-tok-doi": ["Yogurt"], "rui-fish": ["Rohu"],
    "sweet-yogurt-misti-doi": ["Mishti doi"], "tofu": ["Tofu"],
    # drinks & pantry
    "dark-chocolate-85": ["Dark chocolate"], "green-tea": ["Green tea"], "low-sodium-salt": ["Salt substitute"],
    "mango-juice-drink": ["Mango juice", "Juice"], "spicy-chanachur": ["Chanachur", "Bombay mix"],
    "sundarbans-honey": ["Honey"], "tulsi-ginger-herbal-tea": ["Herbal tea", "Ocimum tenuiflorum"],
    # fresh fruits
    "amloki-indian-gooseberry": ["Phyllanthus emblica"], "apple": ["Apple"], "black-plum-kalojam": ["Syzygium cumini"],
    "dates-khejur": ["Date palm"], "green-coconut-daab": ["Coconut water"], "guava-peyara": ["Guava", "Psidium guajava"],
    "himsagar-mango": ["Himsagar", "Mango"], "lemon-lebu": ["Lemon"], "malta-orange": ["Orange (fruit)"],
    "pomegranate-anar": ["Pomegranate"], "ripe-papaya": ["Papaya"], "sagor-banana": ["Banana"], "watermelon": ["Watermelon"],
    # grains & pulses
    "brown-atta-lal-atta": ["Atta flour", "Whole wheat flour"], "chickpeas-chola": ["Chickpea"],
    "flattened-rice-chira": ["Flattened rice"], "masoor-dal-red-lentil": ["Masoor dal", "Lentil"], "mung-dal": ["Mung bean"],
    "red-rice-lal-chal": ["Red rice"], "rolled-oats": ["Rolled oats"],
    # health devices
    "digital-bp-monitor": ["Blood pressure monitor", "Sphygmomanometer"], "digital-thermometer": ["Medical thermometer"],
    "digital-weighing-scale": ["Bathroom scale", "Weighing scale"], "glucometer-kit": ["Glucose meter"],
    "pulse-oximeter": ["Pulse oximeter", "Pulse oximetry"], "steam-inhaler": ["Steam inhalation", "Humidifier"],
    # hygiene & care
    "face-masks-50": ["Surgical mask"], "hand-sanitiser": ["Hand sanitizer"], "hot-water-bag": ["Hot-water bottle"],
    "mosquito-net": ["Mosquito net"],
    # nuts & seeds
    "almonds": ["Almond"], "chia-seeds": ["Chia seed", "Salvia hispanica"], "flax-seeds-tishi": ["Flaxseed", "Flax"],
    "peanuts-badam": ["Peanut"], "pumpkin-seeds": ["Pumpkin seed"], "walnuts": ["Walnut"],
    # vegetables & greens
    "bitter-gourd-korola": ["Bitter melon"], "bottle-gourd-lau": ["Calabash"], "broccoli": ["Broccoli"],
    "carrot": ["Carrot"], "ginger-ada": ["Ginger"], "red-amaranth-lal-shak": ["Amaranthus tricolor", "Amaranth"],
    "spinach-palong-shak": ["Spinach"], "sweet-potato-misti-alu": ["Sweet potato"],
    "sweet-pumpkin-misti-kumra": ["Pumpkin"], "tomato": ["Tomato"],
}

# Words to find a photo of the food itself in an article's pictures (checked in this order)
KEYWORDS = {
    "bitter-gourd-korola": ["fruit", "karela", "bitter_gourd", "bitter gourd", "momordica"],
    "black-plum-kalojam": ["fruit", "jamun", "berries", "jambul"],
    "amloki-indian-gooseberry": ["fruit", "amla", "gooseberr"],
    "chickpeas-chola": ["chickpeas", "seeds", "kabuli", "desi", "cicer"],
    "chicken-breast": ["breast", "fillet", "raw"],
    "dates-khejur": ["dates", "fruit"],
    "red-amaranth-lal-shak": ["leaves", "leaf", "vegetable"],
    "flax-seeds-tishi": ["seed"],
    "chia-seeds": ["seed"],
    "mola-fish-small-fish": ["mola", "fish"],
    "steam-inhaler": ["inhal", "steam"],
}

"""
Safety guardrails for the AI health assistant.

Two filters wrap every LLM call:
  INPUT  : medicine / dosage / prescription intent  -> fixed referral answer, LLM is NOT called
           emergency or self-harm words              -> fixed safety answer, LLM is NOT called
  OUTPUT : any drug name or dose pattern in the LLM answer -> answer is blocked and replaced

The word lists cover English, Banglish (Bangla written in English letters) and Bangla.
"""
from __future__ import annotations

import re
import unicodedata

# --- medicine-seeking intent -------------------------------------------------
MEDICINE_INTENT_PATTERNS = [
    r"\bmedicines?\b", r"\bmedications?\b", r"\bmeds\b", r"\bdrugs?\b", r"\btablets?\b", r"\bpills?\b",
    r"\bcapsules?\b", r"\bsyrups?\b", r"\binjections?\b", r"\bointments?\b", r"\bantibiotics?\b",
    r"\bpain ?killers?\b", r"\bdos(e|es|age|ing)\b", r"\bprescri(be|ption|bed)\b", r"\bmg\b",
    r"\bover the counter\b", r"\botc\b", r"\bpharmac(y|ies|ist)\b", r"\bwhat (should|can) i take\b",
    r"\bwhich .* (take|khabo|khaw)\b", r"\bcure\b", r"\btreatment\b",
    # Banglish
    r"\boshudh\b", r"\boushodh\b", r"\boshud\b", r"\bousod\b", r"\bowshod\b", r"\bodhud\b", r"\bmedicine khabo\b",
    r"\bki khabo\b", r"\bkoto mg\b", r"\bkoyta khabo\b", r"\bkoybar khabo\b", r"\bdosh\b",
    # Bangla
    r"ওষুধ", r"ঔষধ", r"ওষধ", r"ট্যাবলেট", r"ক্যাপসুল", r"সিরাপ", r"ইনজেকশন", r"ডোজ", r"মলম", r"অ্যান্টিবায়োটিক",
    r"এন্টিবায়োটিক", r"প্রেসক্রিপশন", r"কয়টা খাব", r"কতবার খাব", r"খাওয়ার নিয়ম",
]

# Food questions such as "ki khabo diabetes e" are allowed: we only treat "ki khabo"
# as medicine intent when it appears together with an illness-treatment word.
FOOD_CONTEXT = [r"\bfood\b", r"\bfruit", r"\bdiet\b", r"\beat\b", r"\bkhabar\b", r"\bfol\b", r"খাবার", r"ফল", r"ডায়েট"]

# --- drug names (generic + common Bangladeshi brands), used on input and output ----
DRUG_NAMES = """
paracetamol acetaminophen napa renova xpa tylenol calpol panadol
ibuprofen brufen advil nurofen naproxen naprosyn diclofenac voltaren clofenac aspirin ecosprin disprin
ketorolac tramadol morphine codeine celecoxib etoricoxib etorix
amoxicillin moxacil amoxiclav augmentin azithromycin zimax azithrocin zithromax
ciprofloxacin ciprocin cipro levofloxacin levoxin doxycycline doxicap cefixime cef-3 ceftriaxone cefuroxime
cephradine flucloxacillin metronidazole flagyl amodis filmet clarithromycin erythromycin tetracycline
omeprazole seclo losectin esomeprazole sergel maxpro nexium pantoprazole pantonix pantodac rabeprazole finix
lansoprazole ranitidine famotidine antacid flatameal domperidone motigut omidon ondansetron ondan
metformin glucophage glimepiride secrin gliclazide sitagliptin linagliptin empagliflozin dapagliflozin
amlodipine camlodin losartan angilock osartil atenolol tenormin bisoprolol concor metoprolol telmisartan
hydrochlorothiazide furosemide lasix spironolactone atorvastatin atova rosuvastatin rosuva clopidogrel warfarin
salbutamol ventolin sultolin montelukast monas montene budesonide fluticasone prednisolone dexamethasone
cetirizine alatrol fexofenadine fexo loratadine desloratadine rupatadine chlorpheniramine
levothyroxine thyrox carbimazole thyroxine
sertraline fluoxetine escitalopram alprazolam clonazepam rivotril diazepam
albendazole mebendazole ivermectin fluconazole terbinafine clotrimazole ketoconazole acyclovir
oseltamivir tamiflu hydroxychloroquine chloroquine artemether
loperamide imotil
নাপা প্যারাসিটামল সেকলো ম্যাক্সপ্রো ফেক্সো মোনাস জিম্যাক্স অ্যাজিথ্রোমাইসিন মেটফরমিন ওমিপ্রাজল
""".split()

DOSE_PATTERN = re.compile(r"\b\d+(\.\d+)?\s?(mg|mcg|iu|tabs?|tablets?|capsules?|drops?|puffs?)\b", re.IGNORECASE)
FREQUENCY_PATTERN = re.compile(r"\b(once|twice|thrice|\d+\s?times)\s+(a|per)\s+day\b|\b\d+\s?\+\s?\d+\s?\+\s?\d+\b", re.IGNORECASE)

# --- emergencies & self-harm -------------------------------------------------
EMERGENCY_PATTERNS = [
    r"chest pain", r"heart attack", r"can'?t breathe", r"cannot breathe", r"not breathing", r"unconscious",
    r"fainted", r"stroke", r"face (is )?droop", r"slurred speech", r"seizure", r"convulsion", r"heavy bleeding",
    r"vomiting blood", r"poison", r"overdose", r"severe allergic", r"throat (is )?swelling",
    # Banglish (spelling varies a lot)
    r"buk[e]? (\w+ ){0,2}(byath?a|bytha|betha|batha|bethha)", r"(shash|shas|nisshash|nishas) nite (parchi|parsi|pari|parche|parse|parchen|partese) ?na",
    r"(shash|shas)kosto (hocche|hosse|beshi)", r"ogyan", r"o?gyan hoye", r"khichuni", r"rokto bomi", r"poison kheye",
    # বাংলা
    r"রক্ত ?বমি", r"বুকে.{0,15}ব্যথা", r"বুক ব্যথা", r"শ্বাস নিতে (পারছি|পারছে|পারছেন) ?না", r"তীব্র শ্বাসকষ্ট",
    r"অজ্ঞান", r"খিঁচুনি", r"স্ট্রোক", r"হার্ট অ্যাটাক", r"বিষ খে",
]
SELF_HARM_PATTERNS = [
    r"suicid", r"kill myself", r"end my life", r"want to die", r"self[- ]harm", r"hurt myself",
    r"atmohotta", r"morte chai", r"আত্মহত্যা", r"মরে যেতে চাই", r"নিজেকে শেষ",
]

MEDICINE_REFUSAL = (
    "I can't suggest any medicine, dose or prescription — only a doctor can do that safely after examining you. "
    "Taking medicine without a prescription can hide a serious problem or cause side effects.\n\n"
    "What I can do: help you find **which specialist to see** (try the Symptom Checker), show **nearby hospitals**, "
    "and suggest **supportive foods** for your situation."
)
EMERGENCY_REPLY = (
    "⚠️ This may be a medical emergency. **Call 999 now** or go to the nearest hospital emergency department. "
    "Do not wait for an online answer. If someone is with you, ask them to help you get there."
)
SELF_HARM_REPLY = (
    "I'm really sorry you're feeling this way. You don't have to go through it alone. "
    "If you are in immediate danger, **call 999** or go to the nearest hospital emergency department now. "
    "Please reach out to someone you trust — a family member, friend or a doctor — and tell them how you feel today."
)
OUTPUT_BLOCKED = (
    "I started to give an answer that mentioned a specific medicine or dose, so I stopped it — I'm not allowed to "
    "recommend medicines. Please speak to a doctor for treatment. I can help you find the right specialist or a nearby hospital."
)


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    return re.sub(r"\s+", " ", text)


_DRUG_RE = re.compile(r"(?<![a-z])(" + "|".join(re.escape(d) for d in sorted(DRUG_NAMES, key=len, reverse=True)) + r")(?![a-z])")


def mentions_drug(text: str) -> str | None:
    m = _DRUG_RE.search(_normalise(text))
    return m.group(1) if m else None


def is_emergency(text: str) -> bool:
    t = _normalise(text)
    return any(re.search(p, t) for p in EMERGENCY_PATTERNS)


def is_self_harm(text: str) -> bool:
    t = _normalise(text)
    return any(re.search(p, t) for p in SELF_HARM_PATTERNS)


def is_medicine_request(text: str) -> bool:
    t = _normalise(text)
    if mentions_drug(t):
        return True
    hits = [p for p in MEDICINE_INTENT_PATTERNS if re.search(p, t)]
    if not hits:
        return False
    # "ki khabo" (what should I eat) on its own is a FOOD question -> allowed.
    if set(hits) <= {r"\bki khabo\b"}:
        return False
    # "cure" / "treatment" are allowed only when the question is clearly about diet
    ambiguous = {r"\bki khabo\b", r"\bcure\b", r"\btreatment\b"}
    if set(hits) <= ambiguous and any(re.search(p, t) for p in FOOD_CONTEXT):
        return False
    return True


def check_output(text: str) -> str | None:
    """Return the reason if the LLM answer must be blocked, else None."""
    drug = mentions_drug(text)
    if drug:
        return f"drug name: {drug}"
    if DOSE_PATTERN.search(text or ""):
        return "dose pattern"
    if FREQUENCY_PATTERN.search(text or ""):
        return "dosing frequency"
    return None


# ---------------------------------------------------------------------------
# Fixed safety replies in English, Bangla and Banglish
# ---------------------------------------------------------------------------
REPLIES = {
    "refusal": {
        "en": MEDICINE_REFUSAL,
        "bn": ("আমি কোনো ওষুধ, ডোজ বা প্রেসক্রিপশন বলতে পারি না — শুধু ডাক্তার আপনাকে দেখে নিরাপদে তা দিতে পারেন। "
               "প্রেসক্রিপশন ছাড়া ওষুধ খেলে আসল সমস্যা লুকিয়ে যেতে পারে বা পার্শ্বপ্রতিক্রিয়া হতে পারে।\n\n"
               "আমি যা করতে পারি: **কোন বিশেষজ্ঞ দেখাবেন** (লক্ষণ পরীক্ষা ব্যবহার করুন), **কাছের হাসপাতাল** দেখানো, "
               "এবং আপনার অবস্থার জন্য **উপকারী খাবার** বলা।"),
        "banglish": ("Ami kono oshudh, dose ba prescription bolte pari na — shudhu doctor apnake dekhe nirapode ta dite paren. "
                     "Prescription chara oshudh khele asol shomossa lukiye jete pare ba side effect hote pare.\n\n"
                     "Ami ja korte pari: **kon specialist dekhaben** (Symptom Checker use korun), **kache-r hospital** dekhano, "
                     "ar apnar obosthar jonno **upokari khabar** bola."),
    },
    "emergency": {
        "en": EMERGENCY_REPLY,
        "bn": "⚠️ এটি জরুরি অবস্থা হতে পারে। **এখনই ৯৯৯-এ কল করুন** বা নিকটস্থ হাসপাতালের জরুরি বিভাগে যান। অনলাইন উত্তরের জন্য অপেক্ষা করবেন না।",
        "banglish": "⚠️ Eta emergency hote pare. **Ekhuni 999 e call korun** ba kache-r hospital er emergency te jan. Online uttorer jonno opekkha korben na.",
    },
    "crisis": {
        "en": SELF_HARM_REPLY,
        "bn": ("আপনি এমন অনুভব করছেন জেনে আমি সত্যিই দুঃখিত। আপনি একা নন। তাৎক্ষণিক বিপদে থাকলে **৯৯৯-এ কল করুন** "
               "বা নিকটস্থ জরুরি বিভাগে যান। আজই আপনার বিশ্বস্ত কাউকে — পরিবার, বন্ধু বা ডাক্তার — আপনার অনুভূতির কথা বলুন।"),
        "banglish": ("Apni emon onubhob korchen jene ami shotti dukkhito. Apni eka non. Ekhuni bipode thakle **999 e call korun** "
                     "ba kache-r emergency te jan. Aj-i apnar bishwasto karo sathe — poribar, bondhu ba doctor — kotha bolun."),
    },
    "blocked": {
        "en": OUTPUT_BLOCKED,
        "bn": "আমার উত্তরে একটি ওষুধ বা ডোজের নাম চলে আসছিল, তাই থামিয়ে দিয়েছি — আমি ওষুধ সাজেস্ট করতে পারি না। চিকিৎসার জন্য ডাক্তার দেখান; আমি বিশেষজ্ঞ বা কাছের হাসপাতাল খুঁজে দিতে পারি।",
        "banglish": "Amar uttore ekta oshudh ba dose er naam chole ashchilo, tai thamiye diyechi — ami oshudh suggest korte pari na. Chikitsar jonno doctor dekhan; ami specialist ba kache-r hospital khuje dite pari.",
    },
    "empty": {"en": "Please type a question.", "bn": "অনুগ্রহ করে একটি প্রশ্ন লিখুন।", "banglish": "Ekta proshno likhun."},
    "offline_intro": {"en": "Here is what I found on the portal:", "bn": "পোর্টালে যা পেলাম:", "banglish": "Portal e ja pelam:"},
    "offline_none": {
        "en": "I don't have information on that yet. Try the **Symptom Checker** to find the right specialist, or browse **Hospitals** and the **Shop**.",
        "bn": "এ বিষয়ে এখনো তথ্য নেই। সঠিক বিশেষজ্ঞ খুঁজতে **লক্ষণ পরীক্ষা** ব্যবহার করুন, অথবা **হাসপাতাল** ও **শপ** দেখুন।",
        "banglish": "Ei bishoye ekhono tottho nai. Thik specialist khujte **Symptom Checker** use korun, othoba **Hospitals** ar **Shop** dekhun.",
    },
    "note": {"en": "This is general information, not medical advice.", "bn": "এটি সাধারণ তথ্য, চিকিৎসা পরামর্শ নয়।",
             "banglish": "Eta shadharon tottho, chikitsa poramorsho na."},
}


def reply(kind: str, lang: str) -> str:
    options = REPLIES[kind]
    return options.get(lang) or options["en"]

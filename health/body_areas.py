"""
Symptoms grouped by body area, so the symptom checker can show them in small, easy groups
instead of one long list. A symptom not listed here goes to "General".
"""

BODY_AREAS = [
    ("general", "General", ["fever", "high-fever", "prolonged-fever", "chills", "sweating", "night-sweats", "fatigue",
                            "body-ache", "weight-loss", "weight-gain", "loss-of-appetite", "dehydration", "excessive-thirst",
                            "increased-hunger", "shakiness", "cold-intolerance", "heat-intolerance", "pale-skin",
                            "cold-hands-feet", "insomnia", "slow-healing"]),
    ("head", "Head, eyes, ears & throat", ["headache", "severe-headache", "sudden-severe-headache", "one-sided-headache",
                                            "pain-behind-eyes", "facial-pain", "dizziness", "spinning-sensation", "loss-of-balance",
                                            "sensitivity-light", "sensitivity-sound", "blurred-vision", "red-eyes", "itchy-eyes",
                                            "watery-eyes", "eye-discharge", "runny-nose", "nasal-congestion", "sneezing",
                                            "reduced-smell", "nosebleed", "sore-throat", "difficulty-swallowing",
                                            "swollen-neck-glands", "swelling-face-throat", "bleeding-gums-nose"]),
    ("chest", "Chest & breathing", ["cough", "cough-with-phlegm", "long-cough", "blood-in-sputum", "wheezing", "breathlessness",
                                     "severe-breathing-difficulty", "chest-tightness", "chest-pain", "chest-pain-breathing",
                                     "pain-arm-jaw", "palpitations"]),
    ("stomach", "Stomach & digestion", ["nausea", "vomiting", "vomiting-blood", "diarrhea", "constipation", "abdominal-pain",
                                         "severe-abdominal-pain", "abdominal-cramps", "burning-stomach-pain", "heartburn",
                                         "acid-reflux", "bloating", "dark-stool", "painful-bowel", "rectal-bleeding",
                                         "anal-itching", "yellow-eyes-skin"]),
    ("urine", "Urine & kidney", ["burning-urination", "frequent-urination", "dark-urine", "cloudy-urine", "blood-in-urine",
                                 "lower-abdominal-pain", "side-back-pain"]),
    ("joints", "Bones, joints & muscles", ["joint-pain", "knee-pain", "joint-stiffness", "morning-stiffness", "swollen-joints",
                                            "muscle-pain", "neck-pain", "back-pain", "numbness-arms"]),
    ("skin", "Skin", ["rash", "itching", "red-patches", "scaling-skin", "pimples", "oily-skin", "blackheads", "blister-rash",
                      "hives", "dry-skin"]),
    ("mind", "Brain & mood", ["fainting", "face-drooping", "one-side-weakness", "slurred-speech", "sudden-confusion", "seizure",
                              "low-mood", "anxiety"]),
]


def grouped(symptoms):
    """[(key, title, [Symptom, ...]), ...] in the order above; unknown symptoms join 'General'."""
    by_slug = {s.slug: s for s in symptoms}
    used, groups = set(), []
    for key, title, slugs in BODY_AREAS:
        items = [by_slug[s] for s in slugs if s in by_slug]
        used |= {s.slug for s in items}
        groups.append([key, title, items])
    groups[0][2] += [s for s in symptoms if s.slug not in used]
    return [tuple(g) for g in groups if g[2]]

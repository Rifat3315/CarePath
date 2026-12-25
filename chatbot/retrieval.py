"""
Retrieval for the assistant (the "R" in RAG).

Documents come from the verified knowledge base plus live portal data
(conditions -> specialist, hospitals, products). We use a character n-gram
TF-IDF index, which works for English, Banglish and Bangla without any large
model download and fits easily in a free hosting plan's memory.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import numpy as np
from django.core.cache import cache
from django.db.models import Count, Max
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel


@dataclass
class Doc:
    title: str
    text: str
    url: str = ""
    kind: str = "article"
    title_bn: str = ""
    text_bn: str = ""


def collect_documents() -> list[Doc]:
    from catalog.models import Product
    from health.models import Condition, Specialty
    from hospitals.models import Hospital

    from .models import KnowledgeArticle

    docs = [Doc(a.title, a.body, "", a.topic or "article") for a in KnowledgeArticle.objects.filter(is_published=True)]
    for d in docs:  # articles written in Bangla can be shown as-is to Bangla readers
        if re.search(r"[\u0980-\u09FF]", d.title):
            d.title_bn, d.text_bn = d.title, d.text
    for c in Condition.objects.select_related("specialty").prefetch_related("symptoms", "helpful_tags", "avoid_tags"):
        syms = ", ".join(s.name.lower() for s in c.symptoms.all())
        helpful = ", ".join(t.name.lower() for t in c.helpful_tags.all()) or "a balanced diet"
        avoid = ", ".join(t.name.lower() for t in c.avoid_tags.all())
        text = (
            f"{c.name}: {c.description} Common symptoms: {syms}. Specialist to see: {c.specialty.name}. "
            f"Urgency: {c.get_urgency_display()}. Self-care (non-medicine): {c.self_care} "
            f"Helpful foods: {helpful}." + (f" Foods to limit: {avoid}." if avoid else "")
        )
        text_bn = ""
        if c.name_bn:
            text_bn = (f"{c.name_bn}। কোন ডাক্তার: {c.specialty.name_bn or c.specialty.name}। "
                       f"ঘরোয়া যত্ন (ওষুধ ছাড়া): {c.self_care_bn}")
        docs.append(Doc(c.name, text, "/symptom-checker/", "condition", c.name_bn, text_bn))
    for s in Specialty.objects.all():
        docs.append(Doc(s.name, f"{s.name}: {s.description}", f"/hospitals/?specialty={s.slug}", "specialty",
                        s.name_bn, s.name_bn))
    for h in Hospital.objects.filter(is_active=True).prefetch_related("specialties"):
        specs = ", ".join(sp.name for sp in h.specialties.all())
        text = (f"{h.name} is a {h.get_facility_type_display()} in {', '.join(h.place()) or 'Bangladesh'}"
                f"{f', {h.division} division' if h.division else ''}. "
                f"Address: {h.address}. Phone: {h.phone or 'not listed'}. "
                f"Emergency department: {'yes' if h.has_emergency else 'no'}. Specialties: {specs}.")
        docs.append(Doc(h.name, text, h.get_absolute_url(), "hospital"))
    for p in Product.objects.available().select_related("category").prefetch_related("tags"):
        tags = ", ".join(t.name.lower() for t in p.tags.all())
        text = (f"{p.name} ({p.category.name}) costs Tk {p.price} {p.get_unit_display()}. {p.nutrition_note} "
                f"Diet tags: {tags}. {p.description}")
        docs.append(Doc(p.name, text, p.get_absolute_url(), "product", p.name_bn,
                        f"{p.name_bn}: দাম ৳{p.price}" if p.name_bn else ""))
    return docs


class Index:
    def __init__(self, docs):
        self.docs = docs
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True, min_df=1)
        self.matrix = self.vectorizer.fit_transform([f"{d.title} {d.title} {d.text}" for d in docs]) if docs else None

    def search(self, query, k=4, min_score=0.08):
        if self.matrix is None or not query.strip():
            return []
        scores = linear_kernel(self.vectorizer.transform([query]), self.matrix)[0]
        best = np.argsort(-scores)[:k]
        return [(self.docs[i], float(scores[i])) for i in best if scores[i] >= min_score]


def _version():
    from catalog.models import Product
    from hospitals.models import Hospital

    from .models import KnowledgeArticle

    parts = [
        KnowledgeArticle.objects.aggregate(n=Count("id"), t=Max("updated_at")),
        Product.objects.aggregate(n=Count("id"), t=Max("updated_at")),
        Hospital.objects.aggregate(n=Count("id")),
    ]
    return "ragidx:" + hashlib.md5("|".join(str(p) for p in parts).encode()).hexdigest()


def get_index() -> Index:
    key = _version()
    idx = cache.get(key)
    if idx is None:
        idx = Index(collect_documents())
        cache.set(key, idx, 60 * 30)
    return idx

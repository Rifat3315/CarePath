"""Adds Bootstrap classes to every Django form widget, so templates stay clean."""
from django import forms

_original_init = forms.BaseForm.__init__


def _styled_init(self, *args, **kwargs):
    _original_init(self, *args, **kwargs)
    for field in self.fields.values():
        w = field.widget
        if isinstance(w, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)):
            if isinstance(w, forms.CheckboxInput):
                w.attrs.setdefault("class", "form-check-input")
            continue
        css = "form-select" if isinstance(w, forms.Select) else "form-control"
        w.attrs["class"] = (w.attrs.get("class", "") + " " + css).strip()


def install():
    if getattr(forms.BaseForm, "_carepath_styled", False):
        return
    forms.BaseForm.__init__ = _styled_init
    forms.BaseForm._carepath_styled = True

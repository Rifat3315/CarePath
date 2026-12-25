from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm

from core.i18n import area, loc, tr
from health.models import Allergen, Condition
from hospitals.locations import AREA_CHOICES, districts_by_division

from .models import HealthProfile, User


def area_choices(first):
    """Dhaka areas in the site's language (built when the form is created, so the language is known)."""
    return [("", tr(first))] + [(a, area(a)) for a, _ in AREA_CHOICES]


def district_choices(first):
    """Districts grouped by division, in the site's language."""
    return [("", tr(first))] + [(area(div), [(d, area(d)) for d in names]) for div, names in districts_by_division().items()]


class LocationFieldsMixin:
    """District (all of Bangladesh) + optional Dhaka area."""

    def setup_location(self, district_label):
        self.fields["district"] = forms.ChoiceField(label=tr("District"), required=False, choices=district_choices(district_label),
                                                    help_text=tr("Used to suggest the nearest hospitals."),
                                                    widget=forms.Select(attrs={"class": "form-select"}))
        self.fields["area"] = forms.ChoiceField(label=tr("Area in Dhaka"), required=False,
                                                choices=area_choices("Only if you live in Dhaka"),
                                                widget=forms.Select(attrs={"class": "form-select", "data-dhaka-only": "1"}))

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("district") != "Dhaka":
            cleaned["area"] = ""
        return cleaned


def localise_choices(field):
    field.choices = [(value, tr(label)) for value, label in field.choices]


class SignUpForm(LocationFieldsMixin, UserCreationForm):
    class Meta:
        model = User
        fields = ["full_name", "email", "phone", "district", "area"]
        widgets = {"phone": forms.TextInput(attrs={"placeholder": "01XXXXXXXXX"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setup_location("Choose your district (optional)")

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(tr("An account with this email already exists."))
        return email


class EmailLoginForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        email, password = cleaned.get("email"), cleaned.get("password")
        if email and password:
            self.user = authenticate(self.request, email=email.lower(), password=password)
            if self.user is None:
                raise forms.ValidationError(tr("Email or password is incorrect."))
            if not self.user.is_active:
                raise forms.ValidationError(tr("This account is disabled."))
        return cleaned


class AccountForm(LocationFieldsMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "phone", "address", "district", "area"]
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setup_location("Choose your district")


class LocalisedChoiceField(forms.ModelMultipleChoiceField):
    """Shows each option in the site's language (Bangla name when available)."""

    def label_from_instance(self, obj):
        return loc(obj, "name") if hasattr(obj, "name_bn") else tr(obj.name)


class HealthProfileForm(forms.ModelForm):
    conditions = LocalisedChoiceField(
        queryset=Condition.objects.filter(selectable_in_profile=True), required=False,
        widget=forms.CheckboxSelectMultiple, label="Known long-term conditions",
    )
    allergies = LocalisedChoiceField(
        queryset=Allergen.objects.all(), required=False, widget=forms.CheckboxSelectMultiple, label="Food allergies",
    )

    class Meta:
        model = HealthProfile
        fields = ["consent", "age_group", "diet_preference", "conditions", "allergies"]
        labels = {"consent": "Use this information to personalise and filter my food suggestions"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        localise_choices(self.fields["age_group"])
        localise_choices(self.fields["diet_preference"])

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("consent") and (cleaned.get("conditions") or cleaned.get("allergies")):
            raise forms.ValidationError(tr("Please tick the consent box to save health information, or leave it empty."))
        return cleaned

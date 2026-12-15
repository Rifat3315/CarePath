from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.i18n import tr

from .forms import AccountForm, EmailLoginForm, HealthProfileForm, SignUpForm
from .models import HealthProfile


def _next_url(request, default="core:home"):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return nxt
    return default


def signup(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        HealthProfile.objects.get_or_create(user=user)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, tr("Welcome, {name}! You can add an optional health profile for safer food suggestions.").format(name=user.first_name_display))
        return redirect("accounts:health_profile")
    return render(request, "accounts/signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = EmailLoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        messages.success(request, tr("Welcome back, {name}!").format(name=form.user.first_name_display))
        return redirect(_next_url(request))
    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, tr("You have been logged out."))
    return redirect("core:home")


@login_required
def profile(request):
    hp, _ = HealthProfile.objects.get_or_create(user=request.user)
    form = AccountForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, tr("Your details were saved."))
        return redirect("accounts:profile")
    recent_orders = request.user.orders.all()[:5]
    return render(request, "accounts/profile.html", {"form": form, "hp": hp, "recent_orders": recent_orders})


@login_required
def health_profile(request):
    hp, _ = HealthProfile.objects.get_or_create(user=request.user)
    form = HealthProfileForm(request.POST or None, instance=hp)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, tr("Health profile saved. Your food suggestions are now filtered for you."))
        return redirect("accounts:profile")
    return render(request, "accounts/health_profile.html", {"form": form})


@login_required
@require_POST
def delete_health_data(request):
    hp, _ = HealthProfile.objects.get_or_create(user=request.user)
    hp.conditions.clear()
    hp.allergies.clear()
    hp.age_group = ""
    hp.consent = False
    hp.save()
    request.user.symptomcheck_set.update(user=None)  # keep anonymous statistics only
    messages.success(request, tr("Your health information was deleted."))
    return redirect("accounts:profile")

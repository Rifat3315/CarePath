import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

log = logging.getLogger(__name__)


def order_email(order, subject):
    try:
        body = render_to_string("orders/email/order_update.txt", {"order": order})
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [order.user.email], fail_silently=False)
    except Exception as exc:  # email must never break checkout
        log.warning("Order email failed for %s: %s", order.number, exc)

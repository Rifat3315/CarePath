from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("cart/", views.cart_detail, name="cart"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:product_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),
    path("checkout/", views.checkout, name="checkout"),
    path("", views.order_list, name="list"),
    path("<str:number>/", views.order_detail, name="detail"),
    path("<str:number>/invoice/", views.invoice, name="invoice"),
    path("<str:number>/cancel/", views.cancel_order, name="cancel"),
    path("<str:number>/pay/", views.pay, name="pay"),
    path("<str:number>/pay/demo/", views.demo_pay, name="demo_pay"),
    path("payment/bkash/callback/", views.bkash_callback, name="bkash_callback"),
    path("payment/aamarpay/return/", views.aamarpay_return, name="aamarpay_return"),
    path("payment/aamarpay/cancel/", views.aamarpay_cancel, name="aamarpay_cancel"),
    path("payment/sslcommerz/success/", views.ssl_success, name="ssl_success"),
    path("payment/sslcommerz/fail/", views.ssl_fail, name="ssl_fail"),
    path("payment/sslcommerz/cancel/", views.ssl_cancel, name="ssl_cancel"),
    path("payment/sslcommerz/ipn/", views.ssl_ipn, name="ssl_ipn"),
]

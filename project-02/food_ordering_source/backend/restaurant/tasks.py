from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from .models import Order


def send_order_email(order_id, subject, template_name):
    order = Order.objects.select_related("customer").prefetch_related("items").get(pk=order_id)
    if not order.customer.email:
        return f"Order {order_id}: customer has no email address"
    context = {"order": order}
    html = render_to_string(template_name, context)
    send_mail(subject, strip_tags(html), settings.DEFAULT_FROM_EMAIL,
              [order.customer.email], html_message=html, fail_silently=False)
    return f"Email sent for order {order_id}"


# A missing order will not appear on retry, so do not retry that case; retry everything else
# (SMTP/network problems) with exponential backoff.
RETRY_OPTIONS = dict(autoretry_for=(Exception,), dont_autoretry_for=(Order.DoesNotExist,),
                     retry_backoff=True, retry_kwargs={"max_retries": 3})


@shared_task(bind=True, **RETRY_OPTIONS)
def send_order_confirmation(self, order_id):
    return send_order_email(order_id, f"Order #{order_id} received", "emails/order_confirmation.html")


@shared_task(bind=True, **RETRY_OPTIONS)
def send_order_status_update(self, order_id):
    return send_order_email(order_id, f"Order #{order_id} status update", "emails/order_status.html")


@shared_task
def generate_invoice_data(order_id):
    # Returns invoice-ready data. PDF rendering can be added without blocking checkout.
    order = Order.objects.select_related("customer").prefetch_related("items").get(pk=order_id)
    return {
        "order_id": order.id,
        "customer": order.customer.username,
        "total": str(order.total),
        "items": [{"name": i.item_name, "quantity": i.quantity, "unit_price": str(i.unit_price)}
                  for i in order.items.all()],
    }

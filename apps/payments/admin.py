from django.contrib import admin
from apps.payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking",
        "installment_number",
        "amount_inr",
        "sender_phone",
        "receiver_phone",
        "utr_number",
        "status",
        "receipt_number",
        "submitted_at",
    )
    list_filter = ("status", "provider")
    search_fields = ("booking__booking_ref", "utr_number", "receipt_number", "sender_phone")

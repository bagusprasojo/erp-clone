from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import DocumentSequence, TimeStampedModel


class Supplier(TimeStampedModel):
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    tax_id = models.CharField(max_length=50, blank=True)
    payment_terms = models.CharField(max_length=50, default="Net 30")
    currency = models.CharField(max_length=10, default="IDR")
    lead_time_days = models.PositiveIntegerField(default=7)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class PurchaseRequest(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("submitted", "Submitted"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("converted", "Converted to PO"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="purchase_requests",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    justification = models.TextField(blank=True)
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_requests_approved",
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"PR-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="purchase_request", defaults={"prefix": prefix}
            )
            self.number = seq.next_value(prefix=prefix)
        super().save(*args, **kwargs)


class PurchaseRequestLine(TimeStampedModel):
    request = models.ForeignKey(
        PurchaseRequest, on_delete=models.CASCADE, related_name="lines"
    )
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    uom = models.CharField(max_length=20, default="Unit")
    target_price = models.DecimalField(max_digits=14, decimal_places=2, default=0)


class PurchaseOrder(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent"),
        ("confirmed", "Confirmed"),
        ("received", "Received"),
        ("billed", "Billed"),
        ("cancelled", "Cancelled"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchase_orders")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    currency = models.CharField(max_length=10, default="IDR")
    expected_date = models.DateField(null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="purchase_orders_created",
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"PO-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="purchase_order", defaults={"prefix": prefix}
            )
            self.number = seq.next_value(prefix=prefix)
        super().save(*args, **kwargs)

    def recalc_totals(self):
        subtotal = Decimal("0")
        tax = Decimal("0")
        discount = Decimal("0")
        for line in self.lines.all():
            subtotal += line.extended_price
            discount += line.discount_amount
            tax += line.tax_amount
        self.total_amount = subtotal + tax - discount
        self.tax_amount = tax
        self.discount_amount = discount
        self.save(update_fields=["total_amount", "tax_amount", "discount_amount"])


class PurchaseOrderLine(TimeStampedModel):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=255, blank=True)
    product_name = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    received_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def extended_price(self) -> Decimal:
        return (self.unit_price * self.quantity) - self.discount_amount

    @property
    def tax_amount(self) -> Decimal:
        from decimal import Decimal as D

        return (self.extended_price * self.tax_rate) / D("100") if self.tax_rate else D("0")


class GoodsReceipt(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("partial", "Partially Received"),
        ("completed", "Completed"),
    ]

    po = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="receipts")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    received_at = models.DateField(default=timezone.now)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="goods_receipts",
    )
    items = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)


class VendorBill(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("posted", "Posted"),
        ("paid", "Paid"),
        ("cancelled", "Cancelled"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="vendor_bills")
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendor_bills",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    bill_date = models.DateField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=10, default="IDR")
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"BILL-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="vendor_bill", defaults={"prefix": prefix}
            )
            self.number = seq.next_value(prefix=prefix)
        super().save(*args, **kwargs)

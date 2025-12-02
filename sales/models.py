from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import DocumentSequence, TimeStampedModel


class Customer(TimeStampedModel):
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    tax_id = models.CharField(max_length=50, blank=True)
    payment_terms = models.CharField(max_length=50, default="Net 30")
    currency = models.CharField(max_length=10, default="IDR")
    credit_limit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Product(TimeStampedModel):
    sku = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    uom = models.CharField(max_length=50, default="Unit")
    default_price = models.DecimalField(max_digits=14, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    track_stock = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.sku} - {self.name}"


class PriceList(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="prices")
    price = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=10, default="IDR")
    is_default = models.BooleanField(default=False)

    class Meta:
        unique_together = ("product", "currency", "is_default")


class SalesQuotation(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
        ("converted", "Converted to SO"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="quotations")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    valid_until = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=10, default="IDR")
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    terms = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="quotations_created",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quotations_approved",
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"QT-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="sales_quotation", defaults={"prefix": prefix}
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


class SalesQuotationLine(TimeStampedModel):
    quotation = models.ForeignKey(
        SalesQuotation, related_name="lines", on_delete=models.CASCADE
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    sequence = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["sequence"]

    @property
    def extended_price(self) -> Decimal:
        return (self.unit_price * self.quantity) - self.discount_amount

    @property
    def tax_amount(self) -> Decimal:
        return (self.extended_price * self.tax_rate) / Decimal("100") if self.tax_rate else Decimal("0")


class SalesOrder(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("confirmed", "Confirmed"),
        ("delivered", "Delivered"),
        ("invoiced", "Invoiced"),
        ("cancelled", "Cancelled"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    quotation = models.ForeignKey(
        SalesQuotation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_orders",
    )
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="sales_orders")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    currency = models.CharField(max_length=10, default="IDR")
    ordered_at = models.DateField(default=timezone.now)
    expected_delivery = models.DateField(null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    backorder_flag = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"SO-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="sales_order", defaults={"prefix": prefix}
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


class SalesOrderLine(TimeStampedModel):
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    delivered_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sequence = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["sequence"]

    @property
    def extended_price(self) -> Decimal:
        return (self.unit_price * self.quantity) - self.discount_amount

    @property
    def tax_amount(self) -> Decimal:
        return (self.extended_price * self.tax_rate) / Decimal("100") if self.tax_rate else Decimal("0")

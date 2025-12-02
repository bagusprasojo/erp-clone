from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import DocumentSequence, TimeStampedModel


class ChartOfAccount(TimeStampedModel):
    ACCOUNT_TYPES = [
        ("asset", "Asset"),
        ("liability", "Liability"),
        ("equity", "Equity"),
        ("income", "Revenue"),
        ("expense", "Expense"),
    ]

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=255)
    type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Tax(TimeStampedModel):
    name = models.CharField(max_length=120)
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    account = models.ForeignKey(
        ChartOfAccount, on_delete=models.PROTECT, related_name="taxes"
    )
    is_purchase_tax = models.BooleanField(default=False)
    is_sales_tax = models.BooleanField(default=True)


class AccountingPeriod(TimeStampedModel):
    name = models.CharField(max_length=20, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_closed = models.BooleanField(default=False)
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="periods_locked",
    )
    locked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-start_date"]


class JournalEntry(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("posted", "Posted"),
        ("reversed", "Reversed"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    date = models.DateField(default=timezone.now)
    memo = models.TextField(blank=True)
    period = models.ForeignKey(AccountingPeriod, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="journal_entries",
    )
    reference = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"JE-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="journal_entry", defaults={"prefix": prefix}
            )
            self.number = seq.next_value(prefix=prefix)
        super().save(*args, **kwargs)

    def total_debit(self) -> Decimal:
        return sum((line.debit for line in self.lines.all()), Decimal("0"))

    def total_credit(self) -> Decimal:
        return sum((line.credit for line in self.lines.all()), Decimal("0"))


class JournalLine(TimeStampedModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(ChartOfAccount, on_delete=models.PROTECT)
    description = models.CharField(max_length=255, blank=True)
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    related_object = models.CharField(max_length=120, blank=True)
    related_object_id = models.CharField(max_length=36, blank=True)

    class Meta:
        indexes = [models.Index(fields=["account"])]


class Invoice(TimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("posted", "Posted"),
        ("paid", "Paid"),
        ("cancelled", "Cancelled"),
    ]
    TYPES = [
        ("customer", "Customer"),
        ("vendor", "Vendor"),
    ]

    number = models.CharField(max_length=40, unique=True, blank=True)
    invoice_type = models.CharField(max_length=20, choices=TYPES)
    customer = models.ForeignKey(
        "sales.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    supplier = models.ForeignKey(
        "purchase.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    sales_order = models.ForeignKey(
        "sales.SalesOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    purchase_order = models.ForeignKey(
        "purchase.PurchaseOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    invoice_date = models.DateField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=10, default="IDR")
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    balance_due = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-invoice_date", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.number:
            prefix = f"INV-{timezone.now():%Y%m}-"
            seq, _ = DocumentSequence.objects.get_or_create(
                code="invoice", defaults={"prefix": prefix}
            )
            self.number = seq.next_value(prefix=prefix)
        if not self.due_date:
            self.due_date = self.invoice_date
        super().save(*args, **kwargs)

    def recalc_totals(self):
        subtotal = Decimal("0")
        tax = Decimal("0")
        for line in self.lines.all():
            subtotal += line.extended_price
            tax += line.tax_amount
        self.tax_amount = tax
        self.total_amount = subtotal + tax
        paid = sum((payment.amount for payment in self.payments.all()), Decimal("0"))
        self.balance_due = self.total_amount - paid
        self.save(update_fields=["tax_amount", "total_amount", "balance_due"])


class InvoiceLine(TimeStampedModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    account = models.ForeignKey(
        ChartOfAccount, on_delete=models.PROTECT, related_name="invoice_lines"
    )

    @property
    def extended_price(self) -> Decimal:
        return self.quantity * self.unit_price

    @property
    def tax_amount(self) -> Decimal:
        if not self.tax_rate:
            return Decimal("0")
        return (self.extended_price * self.tax_rate) / Decimal("100")


class Payment(TimeStampedModel):
    METHODS = [
        ("cash", "Cash"),
        ("bank_transfer", "Bank Transfer"),
        ("credit_card", "Credit Card"),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    payment_date = models.DateField(default=timezone.now)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=30, choices=METHODS)
    reference = models.CharField(max_length=120, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments_received",
    )


class BankStatement(TimeStampedModel):
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="bank_statements",
    )
    file_name = models.CharField(max_length=255)
    imported_rows = models.PositiveIntegerField(default=0)
    source = models.CharField(max_length=120, blank=True)
    data = models.JSONField(default=list, blank=True)

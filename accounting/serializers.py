from rest_framework import serializers

from .models import (
    AccountingPeriod,
    BankStatement,
    ChartOfAccount,
    Invoice,
    InvoiceLine,
    JournalEntry,
    JournalLine,
    Payment,
    Tax,
)


class ChartOfAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChartOfAccount
        fields = ["id", "code", "name", "type", "parent", "is_active"]


class TaxSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tax
        fields = ["id", "name", "rate", "account", "is_purchase_tax", "is_sales_tax"]


class AccountingPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingPeriod
        fields = [
            "id",
            "name",
            "start_date",
            "end_date",
            "is_closed",
            "locked_by",
            "locked_at",
        ]


class JournalLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = JournalLine
        fields = [
            "id",
            "account",
            "description",
            "debit",
            "credit",
            "related_object",
            "related_object_id",
        ]


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True)

    class Meta:
        model = JournalEntry
        fields = [
            "id",
            "number",
            "date",
            "memo",
            "period",
            "status",
            "posted_by",
            "reference",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["number"]

    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        entry = JournalEntry.objects.create(**validated_data)
        self._replace_lines(entry, lines_data)
        return entry

    def update(self, instance, validated_data):
        lines_data = validated_data.pop("lines", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines_data)
        return instance

    def _replace_lines(self, entry, lines_data):
        for line in lines_data:
            JournalLine.objects.create(
                entry=entry,
                **{k: v for k, v in line.items() if k != "id"},
            )


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["id", "description", "quantity", "unit_price", "tax_rate", "account"]


class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "number",
            "invoice_type",
            "customer",
            "supplier",
            "sales_order",
            "purchase_order",
            "status",
            "invoice_date",
            "due_date",
            "currency",
            "total_amount",
            "tax_amount",
            "balance_due",
            "notes",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["number", "total_amount", "tax_amount", "balance_due"]

    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        invoice = Invoice.objects.create(**validated_data)
        self._replace_lines(invoice, lines_data)
        invoice.recalc_totals()
        return invoice

    def update(self, instance, validated_data):
        lines_data = validated_data.pop("lines", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines_data)
            instance.recalc_totals()
        return instance

    def _replace_lines(self, invoice, lines_data):
        for line in lines_data:
            InvoiceLine.objects.create(
                invoice=invoice, **{k: v for k, v in line.items() if k != "id"}
            )


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "invoice",
            "payment_date",
            "amount",
            "method",
            "reference",
            "received_by",
        ]


class BankStatementSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankStatement
        fields = ["id", "file_name", "imported_rows", "source", "data", "uploaded_by"]

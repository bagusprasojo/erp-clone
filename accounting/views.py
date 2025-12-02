from django.db.models import Sum
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.mixins import AuditTrailMixin
from core.models import BackgroundJob
from accounts.permissions import RBACPermission

from .models import (
    AccountingPeriod,
    BankStatement,
    ChartOfAccount,
    Invoice,
    JournalEntry,
    JournalLine,
    Payment,
    Tax,
)
from .serializers import (
    AccountingPeriodSerializer,
    BankStatementSerializer,
    ChartOfAccountSerializer,
    InvoiceSerializer,
    JournalEntrySerializer,
    PaymentSerializer,
    TaxSerializer,
)


class ChartOfAccountViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = ChartOfAccount.objects.all()
    serializer_class = ChartOfAccountSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.coa"
    filterset_fields = ["type", "is_active"]
    search_fields = ["code", "name"]


class TaxViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Tax.objects.select_related("account").all()
    serializer_class = TaxSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.taxes"


class AccountingPeriodViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = AccountingPeriod.objects.all()
    serializer_class = AccountingPeriodSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.periods"

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        period = self.get_object()
        from django.utils import timezone

        period.is_closed = True
        period.locked_by = request.user
        period.locked_at = period.locked_at or timezone.now()
        period.save(update_fields=["is_closed", "locked_by", "locked_at"])
        return Response(self.get_serializer(period).data)


class JournalEntryViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = JournalEntry.objects.prefetch_related("lines").all()
    serializer_class = JournalEntrySerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.journals"
    filterset_fields = ["status", "period"]


class InvoiceViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Invoice.objects.prefetch_related("lines").all()
    serializer_class = InvoiceSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.invoices"
    filterset_fields = ["invoice_type", "status", "customer", "supplier"]

    @action(detail=True, methods=["post"])
    def post_invoice(self, request, pk=None):
        invoice = self.get_object()
        invoice.status = "posted"
        invoice.save(update_fields=["status"])
        return Response(self.get_serializer(invoice).data)


class PaymentViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Payment.objects.select_related("invoice").all()
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.payments"

    def perform_create(self, serializer):
        payment = super().perform_create(serializer)
        payment.invoice.recalc_totals()
        return payment


class BankStatementViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = BankStatement.objects.all()
    serializer_class = BankStatementSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.bank_statements"

    def get_create_save_kwargs(self):
        return {"uploaded_by": self.request.user}

    def perform_create(self, serializer):
        statement = super().perform_create(serializer)
        BackgroundJob.objects.create(
            job_type="import",
            payload={"statement_id": statement.id},
            status="queued",
            message="Bank statement import scheduled",
        )
        return statement


class ReportViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounting.reports"

    def list(self, request):
        return Response({"detail": "Use trial_balance or financial_summary endpoints."})

    @action(detail=False, methods=["get"])
    def trial_balance(self, request):
        start = request.query_params.get("start")
        end = request.query_params.get("end")
        lines = JournalLine.objects.select_related("entry", "account")
        if start:
            lines = lines.filter(entry__date__gte=start)
        if end:
            lines = lines.filter(entry__date__lte=end)
        data = []
        total_debit = 0
        total_credit = 0
        for row in (
            lines.values("account__code", "account__name")
            .annotate(debit=Sum("debit"), credit=Sum("credit"))
            .order_by("account__code")
        ):
            total_debit += row["debit"] or 0
            total_credit += row["credit"] or 0
            data.append(
                {
                    "account_code": row["account__code"],
                    "account_name": row["account__name"],
                    "debit": row["debit"],
                    "credit": row["credit"],
                    "balance": (row["debit"] or 0) - (row["credit"] or 0),
                }
            )
        return Response({"rows": data, "total_debit": total_debit, "total_credit": total_credit})

    @action(detail=False, methods=["get"])
    def financial_summary(self, request):
        start = request.query_params.get("start")
        end = request.query_params.get("end")
        lines = JournalLine.objects.select_related("entry", "account")
        if start:
            lines = lines.filter(entry__date__gte=start)
        if end:
            lines = lines.filter(entry__date__lte=end)
        aggregates = (
            lines.values("account__type")
            .annotate(debit=Sum("debit"), credit=Sum("credit"))
        )
        summary = {key: 0 for key in ["asset", "liability", "equity", "income", "expense"]}
        for row in aggregates:
            balance = (row["debit"] or 0) - (row["credit"] or 0)
            acc_type = row["account__type"]
            if acc_type in summary:
                summary[acc_type] += balance
        return Response(summary)

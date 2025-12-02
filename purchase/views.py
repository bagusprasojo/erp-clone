from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounting.models import ChartOfAccount, Invoice, InvoiceLine
from accounting.serializers import InvoiceSerializer
from accounts.permissions import RBACPermission
from core.mixins import AuditTrailMixin

from .models import GoodsReceipt, PurchaseOrder, PurchaseRequest, Supplier, VendorBill
from .serializers import (
    GoodsReceiptSerializer,
    PurchaseOrderSerializer,
    PurchaseRequestSerializer,
    SupplierSerializer,
    VendorBillSerializer,
)


class SupplierViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "purchase.suppliers"
    search_fields = ["name", "email", "tax_id"]


class PurchaseRequestViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = PurchaseRequest.objects.prefetch_related("lines").all()
    serializer_class = PurchaseRequestSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "purchase.requests"

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        pr = self.get_object()
        pr.status = "submitted"
        pr.save(update_fields=["status"])
        return Response(self.get_serializer(pr).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        pr = self.get_object()
        pr.status = "approved"
        pr.approver = request.user
        pr.save(update_fields=["status", "approver"])
        return Response(self.get_serializer(pr).data)


class PurchaseOrderViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = PurchaseOrder.objects.prefetch_related("lines").all()
    serializer_class = PurchaseOrderSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "purchase.orders"
    filterset_fields = ["status", "supplier"]

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        po = self.get_object()
        po.status = "confirmed"
        po.save(update_fields=["status"])
        return Response(self.get_serializer(po).data)

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        po = self.get_object()
        items = request.data.get("items", [])
        receipt = GoodsReceipt.objects.create(
            po=po,
            received_by=request.user,
            items=items,
            status="completed",
        )
        line_map = {line.id: line for line in po.lines.all()}
        for item in items:
            line_id = item.get("line_id")
            qty = item.get("received_quantity")
            if not line_id or line_id not in line_map:
                continue
            line = line_map[line_id]
            line.received_quantity = qty or line.quantity
            line.save(update_fields=["received_quantity"])
        po.status = "received"
        po.save(update_fields=["status"])
        serializer = GoodsReceiptSerializer(receipt, context=self.get_serializer_context())
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def bill(self, request, pk=None):
        po = self.get_object()
        account_id = request.data.get("account_id")
        account = None
        if account_id:
            account = ChartOfAccount.objects.filter(id=account_id).first()
        if not account:
            account = ChartOfAccount.objects.filter(type="expense").first()
        if not account:
            return Response(
                {"detail": "Expense account is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        invoice = Invoice.objects.create(
            invoice_type="vendor",
            supplier=po.supplier,
            purchase_order=po,
            currency=po.currency,
            notes=f"Vendor bill for {po.number}",
        )
        for line in po.lines.all():
            InvoiceLine.objects.create(
                invoice=invoice,
                description=line.product_name or line.description,
                quantity=line.received_quantity or line.quantity,
                unit_price=line.unit_price,
                tax_rate=line.tax_rate,
                account=account,
            )
        invoice.recalc_totals()
        po.status = "billed"
        po.save(update_fields=["status"])
        vendor_bill = VendorBill.objects.create(
            supplier=po.supplier,
            purchase_order=po,
            status="posted",
            currency=po.currency,
            total_amount=invoice.total_amount,
            tax_amount=invoice.tax_amount,
            due_date=request.data.get("due_date"),
        )
        data = InvoiceSerializer(invoice, context={"request": request}).data
        data["vendor_bill"] = VendorBillSerializer(vendor_bill).data
        return Response(data, status=status.HTTP_201_CREATED)


class GoodsReceiptViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = GoodsReceipt.objects.all()
    serializer_class = GoodsReceiptSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "purchase.receipts"
    filterset_fields = ["status", "po"]


class VendorBillViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = VendorBill.objects.all()
    serializer_class = VendorBillSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "purchase.vendor_bills"

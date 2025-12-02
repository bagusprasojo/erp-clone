from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounting.models import ChartOfAccount, Invoice, InvoiceLine
from accounting.serializers import InvoiceSerializer
from accounts.permissions import RBACPermission
from core.mixins import AuditTrailMixin

from .models import Customer, PriceList, Product, SalesOrder, SalesQuotation
from .serializers import (
    CustomerSerializer,
    PriceListSerializer,
    ProductSerializer,
    SalesOrderSerializer,
    SalesQuotationSerializer,
)


class CustomerViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "sales.customers"
    filterset_fields = ["currency", "is_active"]
    search_fields = ["name", "email", "tax_id"]


class ProductViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "sales.products"
    filterset_fields = ["track_stock", "is_active"]
    search_fields = ["name", "sku"]


class PriceListViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = PriceList.objects.select_related("product").all()
    serializer_class = PriceListSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "sales.price_lists"


class SalesQuotationViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = SalesQuotation.objects.prefetch_related("lines").all()
    serializer_class = SalesQuotationSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "sales.quotations"
    filterset_fields = ["status", "customer"]

    @action(detail=True, methods=["post"])
    def convert_to_order(self, request, pk=None):
        quotation = self.get_object()
        payload = {
            "quotation": quotation.id,
            "customer": quotation.customer_id,
            "currency": quotation.currency,
            "ordered_at": quotation.created_at.date(),
            "expected_delivery": quotation.valid_until,
            "lines": [
                {
                    "product": line.product_id,
                    "description": line.description,
                    "quantity": line.quantity,
                    "unit_price": line.unit_price,
                    "discount_amount": line.discount_amount,
                    "tax_rate": line.tax_rate,
                    "sequence": line.sequence,
                }
                for line in quotation.lines.all()
            ],
        }
        serializer = SalesOrderSerializer(
            data=payload, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        quotation.status = "converted"
        quotation.save(update_fields=["status"])
        return Response(
            SalesOrderSerializer(order, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )


class SalesOrderViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = SalesOrder.objects.prefetch_related("lines").all()
    serializer_class = SalesOrderSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "sales.orders"
    filterset_fields = ["status", "customer"]

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        order = self.get_object()
        order.status = "confirmed"
        order.save(update_fields=["status"])
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    def deliver(self, request, pk=None):
        order = self.get_object()
        delivered_lines = request.data.get("items", [])
        line_map = {line.id: line for line in order.lines.all()}
        for item in delivered_lines:
            line_id = item.get("line_id")
            qty = item.get("delivered_quantity")
            if not line_id or line_id not in line_map:
                continue
            line = line_map[line_id]
            if qty is None:
                qty = line.quantity
            line.delivered_quantity = qty
            line.save(update_fields=["delivered_quantity"])
        order.status = "delivered"
        order.save(update_fields=["status"])
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    def invoice(self, request, pk=None):
        order = self.get_object()
        account_id = request.data.get("account_id")
        account = None
        if account_id:
            account = ChartOfAccount.objects.filter(id=account_id).first()
        if not account:
            account = ChartOfAccount.objects.filter(type="income").first()
        if not account:
            return Response(
                {"detail": "Revenue account is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        invoice = Invoice.objects.create(
            invoice_type="customer",
            customer=order.customer,
            sales_order=order,
            currency=order.currency,
            notes=f"Invoiced from {order.number}",
        )
        for line in order.lines.all():
            InvoiceLine.objects.create(
                invoice=invoice,
                description=line.description or line.product.name,
                quantity=line.quantity,
                unit_price=line.unit_price,
                tax_rate=line.tax_rate,
                account=account,
            )
        invoice.recalc_totals()
        order.status = "invoiced"
        order.save(update_fields=["status"])
        serializer = InvoiceSerializer(invoice, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

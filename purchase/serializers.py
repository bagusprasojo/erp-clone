from rest_framework import serializers

from .models import (
    GoodsReceipt,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    PurchaseRequestLine,
    Supplier,
    VendorBill,
)


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "name",
            "contact_person",
            "email",
            "phone",
            "address",
            "tax_id",
            "payment_terms",
            "currency",
            "lead_time_days",
            "is_active",
        ]


class PurchaseRequestLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseRequestLine
        fields = ["id", "description", "quantity", "uom", "target_price"]


class PurchaseRequestSerializer(serializers.ModelSerializer):
    lines = PurchaseRequestLineSerializer(many=True, required=False)

    class Meta:
        model = PurchaseRequest
        fields = [
            "id",
            "number",
            "requested_by",
            "status",
            "justification",
            "approver",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["number"]

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        request_obj = PurchaseRequest.objects.create(**validated_data)
        for line in lines:
            PurchaseRequestLine.objects.create(
                request=request_obj,
                **{k: v for k, v in line.items() if k != "id"},
            )
        return request_obj

    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines:
                PurchaseRequestLine.objects.create(
                    request=instance, **{k: v for k, v in line.items() if k != "id"}
                )
        return instance


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOrderLine
        fields = [
            "id",
            "description",
            "product_name",
            "quantity",
            "unit_price",
            "discount_amount",
            "tax_rate",
            "received_quantity",
        ]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier_detail = SupplierSerializer(source="supplier", read_only=True)
    lines = PurchaseOrderLineSerializer(many=True, required=False)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id",
            "number",
            "supplier",
            "supplier_detail",
            "status",
            "currency",
            "expected_date",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "notes",
            "created_by",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["number", "discount_amount", "tax_amount", "total_amount"]

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        order = PurchaseOrder.objects.create(**validated_data)
        self._replace_lines(order, lines)
        order.recalc_totals()
        return order

    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            self._replace_lines(instance, lines)
        instance.recalc_totals()
        return instance

    def _replace_lines(self, order, lines):
        for line in lines:
            PurchaseOrderLine.objects.create(
                order=order,
                **{k: v for k, v in line.items() if k != "id"},
            )


class GoodsReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoodsReceipt
        fields = [
            "id",
            "po",
            "status",
            "received_at",
            "received_by",
            "items",
            "notes",
        ]


class VendorBillSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorBill
        fields = [
            "id",
            "number",
            "supplier",
            "purchase_order",
            "status",
            "bill_date",
            "due_date",
            "currency",
            "total_amount",
            "tax_amount",
            "notes",
        ]
        read_only_fields = ["number"]

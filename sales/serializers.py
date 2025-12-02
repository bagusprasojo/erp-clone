from rest_framework import serializers

from .models import (
    Customer,
    PriceList,
    Product,
    SalesOrder,
    SalesOrderLine,
    SalesQuotation,
    SalesQuotationLine,
)


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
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
            "credit_limit",
            "notes",
            "is_active",
        ]


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "id",
            "sku",
            "name",
            "description",
            "uom",
            "default_price",
            "tax_rate",
            "track_stock",
            "is_active",
        ]


class PriceListSerializer(serializers.ModelSerializer):
    product_detail = ProductSerializer(source="product", read_only=True)

    class Meta:
        model = PriceList
        fields = ["id", "product", "product_detail", "price", "currency", "is_default"]


class SalesQuotationLineSerializer(serializers.ModelSerializer):
    product_detail = ProductSerializer(source="product", read_only=True)

    class Meta:
        model = SalesQuotationLine
        fields = [
            "id",
            "product",
            "product_detail",
            "description",
            "quantity",
            "unit_price",
            "discount_amount",
            "tax_rate",
            "sequence",
        ]


class SalesQuotationSerializer(serializers.ModelSerializer):
    customer_detail = CustomerSerializer(source="customer", read_only=True)
    lines = SalesQuotationLineSerializer(many=True, required=False)

    class Meta:
        model = SalesQuotation
        fields = [
            "id",
            "number",
            "customer",
            "customer_detail",
            "status",
            "valid_until",
            "currency",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "notes",
            "terms",
            "created_by",
            "approved_by",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["number", "discount_amount", "tax_amount", "total_amount"]

    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        quotation = SalesQuotation.objects.create(**validated_data)
        self._replace_lines(quotation, lines_data)
        quotation.recalc_totals()
        return quotation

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

    def _replace_lines(self, quotation, lines_data):
        for idx, line in enumerate(lines_data, start=1):
            SalesQuotationLine.objects.create(
                quotation=quotation,
                sequence=line.get("sequence", idx),
                **{k: v for k, v in line.items() if k not in {"id", "sequence"}}
            )


class SalesOrderLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesOrderLine
        fields = [
            "id",
            "product",
            "description",
            "quantity",
            "unit_price",
            "discount_amount",
            "tax_rate",
            "delivered_quantity",
            "sequence",
        ]


class SalesOrderSerializer(serializers.ModelSerializer):
    customer_detail = CustomerSerializer(source="customer", read_only=True)
    quotation_detail = SalesQuotationSerializer(source="quotation", read_only=True)
    lines = SalesOrderLineSerializer(many=True, required=False)

    class Meta:
        model = SalesOrder
        fields = [
            "id",
            "number",
            "quotation",
            "quotation_detail",
            "customer",
            "customer_detail",
            "status",
            "currency",
            "ordered_at",
            "expected_delivery",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "backorder_flag",
            "notes",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["number", "discount_amount", "tax_amount", "total_amount"]

    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        order = SalesOrder.objects.create(**validated_data)
        self._replace_lines(order, lines_data)
        order.recalc_totals()
        return order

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

    def _replace_lines(self, order, lines_data):
        for idx, line in enumerate(lines_data, start=1):
            SalesOrderLine.objects.create(
                order=order,
                sequence=line.get("sequence", idx),
                **{k: v for k, v in line.items() if k not in {"id", "sequence"}}
            )

"""
URL configuration for erp_system project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from accounting.views import (
    AccountingPeriodViewSet,
    BankStatementViewSet,
    ChartOfAccountViewSet,
    InvoiceViewSet,
    JournalEntryViewSet,
    PaymentViewSet,
    ReportViewSet,
    TaxViewSet,
)
from accounts.views import MFAAwareTokenView, RoleViewSet, TeamViewSet, UserViewSet
from core.views import BackgroundJobViewSet, NotificationViewSet
from purchase.views import (
    GoodsReceiptViewSet,
    PurchaseOrderViewSet,
    PurchaseRequestViewSet,
    SupplierViewSet,
    VendorBillViewSet,
)
from sales.views import (
    CustomerViewSet,
    PriceListViewSet,
    ProductViewSet,
    SalesOrderViewSet,
    SalesQuotationViewSet,
)

router = DefaultRouter()
router.register(r"accounts/users", UserViewSet, basename="user")
router.register(r"accounts/roles", RoleViewSet, basename="role")
router.register(r"accounts/teams", TeamViewSet, basename="team")
router.register(r"sales/customers", CustomerViewSet, basename="customer")
router.register(r"sales/products", ProductViewSet, basename="product")
router.register(r"sales/price-lists", PriceListViewSet, basename="price-list")
router.register(r"sales/quotations", SalesQuotationViewSet, basename="sales-quotation")
router.register(r"sales/orders", SalesOrderViewSet, basename="sales-order")
router.register(r"purchase/suppliers", SupplierViewSet, basename="supplier")
router.register(r"purchase/requests", PurchaseRequestViewSet, basename="purchase-request")
router.register(r"purchase/orders", PurchaseOrderViewSet, basename="purchase-order")
router.register(r"purchase/receipts", GoodsReceiptViewSet, basename="goods-receipt")
router.register(r"purchase/vendor-bills", VendorBillViewSet, basename="vendor-bill")
router.register(r"accounting/chart-of-accounts", ChartOfAccountViewSet, basename="coa")
router.register(r"accounting/taxes", TaxViewSet, basename="tax")
router.register(r"accounting/periods", AccountingPeriodViewSet, basename="period")
router.register(r"accounting/journals", JournalEntryViewSet, basename="journal-entry")
router.register(r"accounting/invoices", InvoiceViewSet, basename="invoice")
router.register(r"accounting/payments", PaymentViewSet, basename="payment")
router.register(r"accounting/bank-statements", BankStatementViewSet, basename="bank-statement")
router.register(r"accounting/reports", ReportViewSet, basename="reports")
router.register(r"core/notifications", NotificationViewSet, basename="notification")
router.register(r"core/jobs", BackgroundJobViewSet, basename="background-job")


def root_status_view(_request):
    return JsonResponse(
        {
            "message": "ERP Lite backend is running",
            "api_root": "/api/",
            "api_docs": "/api/docs/",
        }
    )

urlpatterns = [
    path('', root_status_view, name='root'),
    path('admin/', admin.site.urls),
    path('api/auth/token/', MFAAwareTokenView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='api-docs'),
    path('api/', include(router.urls)),
]

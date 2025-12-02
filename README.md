# ERP Lite Backend

Backend Django project that implements the ERP-lite requirements (Accounting, Sales, Purchase Order, RBAC, reporting) described in the provided SRS.

## Key modules

- **Accounts**: Custom user model with roles, teams, JWT auth, optional TOTP-based 2FA, RBAC enforcement, and password policy validator.
- **Sales**: Customers, products, price lists, quotations, sales orders, workflow actions (convert, confirm, deliver, invoice).
- **Purchase**: Suppliers, purchase requests, purchase orders, goods receipt capture, vendor bills linked to accounting invoices.
- **Accounting**: Chart of accounts, taxes, journal entries, invoices/payments, bank statements, reporting endpoints (trial balance & financial summary), audit logging, document sequences.
- **Core**: Notification center, background job tracker, audit log + helper mixins for every CRUD endpoint.

## API endpoints

All API endpoints are mounted under `/api/` and documented via OpenAPI at `/api/docs/`.

Authentication uses JWT (`/api/auth/token/`) with optional `otp` field for 2FA-protected users/roles.

RBAC is enforced per viewset scope via role permissions JSON (e.g. `{"sales.orders": ["view", "create", "update"]}`).

## Local setup

```powershell
python -m venv env
env\Scripts\activate
pip install -r requirements.txt
# Configure DATABASES in erp_system/settings.py to match your MySQL instance
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Testing

The `accounts` app includes a unit test for the password validator. Run `python manage.py test accounts`. (MySQL user must have privileges to create the test database.)

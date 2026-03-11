# ISP Ledger & Management Software (Flask Implementation)

This repository now contains a complete runnable web application implementing the requested ISP management modules:

- Authentication & Security (MD5 login compatibility + session auth)
- Customer Management
- Transactional Ledger (Billing + Activation + Extra Charges)
- Complaint Management (CMS)
- Expense & Inventory Tracking
- HR & Payroll
- Reports & Business Intelligence
- Activity Audit trail

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000/init-db` once, then login with:

- Email: `admin@isp.local`
- Password: `admin123`

## Route Map

- `/login`, `/logout`
- `/dashboard`
- `/customers`
- `/billing/ledger/<customer_id>`
- `/complaints`
- `/expenses`
- `/inventory`
- `/hr/payroll`
- `/reports/profit-loss`

## Data Notes

- Financial events are appended into `ledger_entries`.
- Customer renewals post both payment credit and monthly debit, then extend expiry by 30 days.
- Inventory issue auto-posts corresponding hardware debit into customer ledger.
- Activity logs track key staff actions.


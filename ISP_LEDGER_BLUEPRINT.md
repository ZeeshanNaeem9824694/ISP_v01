# ISP Ledger & Management Software — Authoritative Project Blueprint

## 1) Vision, Scope, and Design Principles

This blueprint defines the complete implementation roadmap for an ISP Ledger & Management Software platform covering:

- Authentication & Security
- Customer Management
- Transactional Ledger (Billing)
- Complaint Management (CMS)
- Expense & Inventory Tracking
- HR & Payroll
- Reports & Business Intelligence

### Core Objectives

1. **Single Source of Truth for money movement** through a unified ledger model.
2. **Operational control** via RBAC, staff audit logs, and complaint lifecycle tracking.
3. **Business visibility** through real-time dashboards and structured reports.
4. **Scalable execution** with modular architecture and strict validation rules.

### Recommended Technology Stack

- **Backend:** CodeIgniter 3.x (standard MVC or HMVC)
- **Database:** MySQL 8+ (InnoDB, foreign keys, indexes)
- **Frontend:** Bootstrap 5 + Admin template
- **Data Grid:** DataTables (server-side mode for large datasets)
- **Auth Session:** CodeIgniter session + custom auth
- **Security:** password_hash/password_verify (recommended), CSRF, input validation, activity logs

> Note: If legacy requirements demand MD5 for backward compatibility, support a migration path: verify MD5 once, then re-hash with `password_hash()`.

---

## 2) High-Level System Architecture

## 2.1 Logical Layers

1. **Presentation Layer (Views + JS):**
   - Dashboard widgets, forms, tables, filters, export controls.
2. **Application Layer (Controllers + Services):**
   - Business flows: activation, ledger posting, payroll computation, complaint transitions.
3. **Domain/Data Layer (Models + Repositories):**
   - Encapsulates database reads/writes and transaction safety.
4. **Infrastructure Layer:**
   - Session management, authentication middleware, audit logger, notification hooks.

## 2.2 Module Boundaries

- `Auth`
- `Users/Roles/Permissions`
- `Customers`
- `Network Profiles`
- `Ledger & Billing`
- `Complaints (CMS)`
- `Expenses`
- `Inventory`
- `HR & Payroll`
- `Reports`
- `Audit/Logs`

## 2.3 Cross-Cutting Components

- **RBAC middleware** checks permission keys before every protected action.
- **Audit logger** captures: actor, action, entity, old/new values, timestamp, IP.
- **Ledger posting service** enforces immutable debit/credit entries.
- **Date and billing scheduler** handles expiry and due generation.

---

## 3) Global Navigation & User Flow Blueprint

## 3.1 Main Navigation Structure

1. **Dashboard**
2. **Customers**
   - Customer Directory
   - Add Customer
   - Bandwidth Profiles
3. **Billing & Ledger**
   - Ledger Search
   - Customer Ledger
   - Activation/Renewal
   - Extra Charges
   - Payment Collection
4. **Complaints (CMS)**
   - Ticket Desk
   - Assigned to Me
   - SLA/Status Board
5. **Expenses & Inventory**
   - Expenses
   - Bandwidth Costing
   - Stock Ledger
6. **HR & Payroll**
   - Staff Profiles
   - Salary Configuration
   - Commission Rules
   - Payroll Run
7. **Reports**
   - Profit/Loss
   - Defaulters & Expiry
   - Collections
   - Activity Audit
8. **Settings**
   - Roles & Permissions
   - Categories (expense, complaint types, inventory)
   - System preferences

## 3.2 Role-Based Navigation Behavior

- Sidebar menu items are rendered dynamically based on permission matrix.
- URL-level authorization is enforced regardless of UI visibility.
- Hidden menu item access attempts are logged as security events.

## 3.3 Core Daily Operational Flow

1. Staff logs in.
2. Dashboard surfaces tasks (expired users, open complaints, pending payroll cycle).
3. Accounts team posts payments and renewals.
4. Support team works complaint queue with technician assignment.
5. Managers monitor P/L and collection summaries.
6. Every critical action writes to immutable audit + ledger records.

---

## 4) Detailed Page-by-Page Functional Roadmap

## 4.1 Authentication & Security

### A. Login Page (`/auth/login`)
**Purpose:** secure system entry.

**Key Fields:** username/email, password.

**Flow & Logic:**
1. Validate input format.
2. Fetch user by username/email.
3. Verify password (legacy MD5 or modern hash policy).
4. Check account active status.
5. Initialize session (`user_id`, `role_id`, permission cache, last_login).
6. Redirect to dashboard.

**Edge Cases:**
- Locked user after N failed attempts.
- Optional OTP extension later.

### B. Logout (`/auth/logout`)
- Destroy session, rotate CSRF token, redirect to login.

### C. User Rights Management (`/settings/permissions`)
**Purpose:** RBAC matrix management.

**Features:**
- Module-action checkboxes: View/Add/Edit/Delete/Approve/Export.
- Bulk apply permissions by role template.

**Logic:**
- Store permissions in normalized tables (`roles`, `permissions`, `role_permissions`, optional `user_overrides`).
- Permission cache rebuild on update.

### D. Staff Profiles (`/hr/staff`)
**Purpose:** employee identity and credential management.

**Data:** employee code, contact, designation, base salary, join date, status.

---

## 4.2 Customer Management

### A. Customer Directory (`/customers`)
**Purpose:** operational control center for all subscribers.

**Features:**
- DataTables search/filter/sort.
- Filters: status, zone, salesperson, plan, expiry range, balance range.
- Quick actions: view ledger, renew, raise complaint, edit profile.

**Logic:**
- Server-side pagination for scale.
- Derived status badges:
  - Active
  - Expiring soon
  - Expired
  - Suspended

### B. Add/Edit Customer (`/customers/create`, `/customers/{id}/edit`)
**Purpose:** subscriber onboarding and lifecycle updates.

**Key Fields:**
- Identity: name, phone, address, NID/reference.
- Billing profile: sales rate, purchase rate, billing cycle start.
- Network profile: PPPoE username, static IP, MAC, ONU/router details.
- Assignment: zone, technician, salesperson.

**Validation:**
- Unique PPPoE ID per active customer.
- MAC format check.
- Duplicate phone warning.

### C. Customer Details (`/customers/{id}`)
**Tabs:** profile, network, ledger summary, complaint history, issued inventory.

---

## 4.3 Transactional Ledger (Billing)

### Ledger Design Principle
All money-affecting operations must create ledger entries; no direct balance edits.

### A. Customer Ledger (`/billing/ledger/{customer_id}`)
**Purpose:** complete debit/credit history.

**Entry Types:**
- Debits: monthly package, installation, hardware sale, penalties.
- Credits: cash collection, digital collection, adjustment credit.

**Logic:**
- Running balance = total_debit - total_credit.
- Filter by date/type/operator.
- Immutable entries; corrections via reversal entries.

### B. Manual Activation/Renewal (`/billing/activate`)
**Purpose:** process package renewal and expiry extension.

**Flow:**
1. Select customer.
2. Show due balance + current expiry.
3. Capture payment received.
4. Post credit entry.
5. Post monthly service debit (sales rate).
6. Set expiry:
   - If active and advance payment policy enabled: extend from current expiry.
   - Else extend from today.
7. New expiry = base_date + 30 days (or plan days).

### C. Extra Charges (`/billing/extra`)
**Purpose:** bill non-monthly charges (router, cable, installation, labor).

**Logic:**
- Manual debit entry linked to category and optional inventory issue.
- Does not alter cycle anchor unless configured.

### D. Payment Collection (`/billing/collect`)
**Purpose:** record cash/bank/mobile wallet receipts.

**Fields:** amount, method, reference, collected_by, remarks.

**Controls:**
- Receipt number generation.
- Duplicate reference detection.
- Optional printable receipt.

---

## 4.4 Complaint Management (CMS)

### A. Ticket Desk (`/complaints`)
**Purpose:** intake and queue management.

**Features:**
- Ticket list with filters: issue type, status, priority, assigned tech, area.
- Quick create from customer profile.

### B. Ticket Create (`/complaints/create`)
**Fields:** customer, issue type, details, priority, preferred visit time, attachments.

**Initial Status:** `Open`.

### C. Ticket Detail (`/complaints/{id}`)
**Purpose:** lifecycle execution.

**Status Workflow:**
- Open → In-Progress → Solved
- Reopen allowed with reason.

**Logic:**
- Assignment change logs actor/time.
- Resolution note mandatory when marking solved.
- SLA breach flag if unresolved beyond threshold.

### D. Technician Workboard (`/complaints/my-tasks`)
- Personalized queue for field staff.

---

## 4.5 Expense & Inventory Tracking

### A. Office Expenses (`/expenses`)
**Purpose:** track non-customer operating costs.

**Categories:** rent, electricity, salaries, internet backbone, transport, misc.

**Flow:** create expense → attach bill/proof → approve (optional) → post.

### B. Bandwidth Costing (`/expenses/bandwidth`)
**Purpose:** upstream provider billing and cost/margin analysis.

**Data:** provider, capacity, monthly charge, effective date.

**Output:** compare total purchase rates vs revenue by period.

### C. Inventory Ledger (`/inventory`)
**Purpose:** stock control for routers/ONU/cables/accessories.

**Subpages:**
- Item master
- Stock in (purchase)
- Stock out (issued to customer / internal use)
- Stock adjustments

**Logic:**
- FIFO or moving average costing.
- Customer-issued items linked to customer and billing debit.

---

## 4.6 HR & Payroll

### A. Salary Management (`/hr/salary-config`)
- Set base salary, pay cycle, allowances/deductions per employee.

### B. Commission Engine (`/hr/commission-rules`)
**Rules Examples:**
- New connection commission fixed amount.
- Installation completion bonus.
- Collection percentage incentive.

### C. Payroll Processing (`/hr/payroll/run`)
**Flow:**
1. Select month.
2. Pull active staff and base salary.
3. Compute commissions from qualifying events.
4. Apply deductions.
5. Freeze payroll snapshot.
6. Generate payslips.

**Controls:**
- Month lock after finalization.
- Reversal/adjustment via supplementary run.

---

## 4.7 Reports & Business Intelligence

### A. Profit/Loss Dashboard (`/reports/profit-loss`)
**Formula:**
`Net Profit = Total Collections - (Bandwidth Purchase + Office Expenses + Payroll + Other Costs)`

**Widgets:**
- MTD/YTD revenue
- Expense breakdown
- Gross margin and net margin

### B. Defaulter & Expiry List (`/reports/defaulters`)
**Rules:**
- Expired users OR balance beyond threshold.
- Export + action links (call, renew, suspend).

### C. Collection Summaries (`/reports/collections`)
- Daily/weekly/monthly cash flow, by collector and method.

### D. Activity Audit (`/reports/activity-log`)
- Full staff action trail with entity-level diffs.

---

## 5) Data Model Blueprint (Core Tables)

- `users`
- `roles`
- `permissions`
- `role_permissions`
- `customers`
- `customer_network_profiles`
- `customer_plans`
- `ledger_entries`
- `payments`
- `billing_cycles`
- `complaints`
- `complaint_logs`
- `expenses`
- `expense_categories`
- `inventory_items`
- `inventory_transactions`
- `staff_salary_configs`
- `commission_rules`
- `payroll_runs`
- `payroll_items`
- `audit_logs`

### Key Integrity Rules

1. `ledger_entries` immutable after posting.
2. Customer balance is derived, not stored as editable field.
3. Every complaint status change logged in `complaint_logs`.
4. Payroll finalized records are immutable snapshots.

---

## 6) Business Logic Rules (Authoritative)

1. **Renewal Rule:** activation posts credit + service debit and recalculates expiry.
2. **Defaulter Rule:** customer flagged if expired OR receivable exceeds threshold.
3. **Inventory Billing Rule:** issued billable hardware auto-generates ledger debit.
4. **Permission Rule:** no controller action executes without permission middleware.
5. **Audit Rule:** create/update/delete/assignment/approval actions are logged.

---

## 7) Implementation Sequence (Delivery Plan)

## Phase 1 — Foundation (Weeks 1–2)
- Project setup, authentication, roles, permissions, menu filtering, audit logging skeleton.

## Phase 2 — Customer Core (Weeks 3–4)
- Customer CRUD, network details, searchable directory, profile view.

## Phase 3 — Ledger & Billing (Weeks 5–7)
- Ledger service, collection, activation, extra charges, receipt printing.

## Phase 4 — Complaints (Weeks 8–9)
- Ticket desk, assignment, status workflow, technician workboard.

## Phase 5 — Expense & Inventory (Weeks 10–11)
- Expense posting, bandwidth costing, inventory stock movements.

## Phase 6 — HR & Payroll (Weeks 12–13)
- Salary config, commission rules, payroll run and slip generation.

## Phase 7 — Reports & Hardening (Weeks 14–16)
- BI dashboards, exports, performance tuning, QA/UAT, production readiness.

---

## 8) Technical Considerations & Non-Functional Requirements

### Security
- CSRF protection on all forms.
- Server-side validation for every endpoint.
- Strong password policy and session timeout.
- Optional 2FA for finance/admin roles.

### Performance
- Index on frequent filters (customer status, expiry, ledger dates, complaint status).
- DataTables server-side mode for large tables.
- Query optimization and pagination everywhere.

### Reliability
- DB transactions for composite actions (e.g., activation posting).
- Nightly backups and tested restore drills.
- Soft-delete for recoverable entities where applicable.

### Audit & Compliance
- Traceable financial events with immutable IDs.
- Exportable audit reports for management reviews.

### Extensibility
- Notification hooks (SMS/WhatsApp/email reminders).
- API readiness for mobile collector or field technician app.

---

## 9) QA, UAT, and Go-Live Checklist

1. Unit tests for ledger calculations and expiry logic.
2. Integration tests for activation/payment workflows.
3. Permission penetration tests (URL access without menu).
4. Data migration verification (if legacy system exists).
5. UAT sign-off by Accounts, Support, HR, Management.
6. Production deploy with rollback + backup plan.

---

## 10) Final Blueprint Outcome

By implementing this roadmap in sequence, the project delivers:

- A secure operational platform for ISP service lifecycle management.
- Accurate financial control through unified ledger architecture.
- End-to-end support operations with accountable complaint handling.
- Full managerial visibility across profitability, collections, workforce, and risk.

This document is intended to be the **authoritative development guide** for sprint planning, feature implementation, testing, and deployment.

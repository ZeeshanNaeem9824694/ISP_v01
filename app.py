from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import hashlib
from decimal import Decimal

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-change-me"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///isp.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


class Role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    permissions = db.Column(db.String(400), default="")


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_md5 = db.Column(db.String(32), nullable=False)
    base_salary = db.Column(db.Numeric(12, 2), default=0)
    active = db.Column(db.Boolean, default=True)
    role_id = db.Column(db.Integer, db.ForeignKey("role.id"), nullable=False)
    role = db.relationship("Role")

    def has_permission(self, key: str) -> bool:
        perms = {p.strip() for p in (self.role.permissions or "").split(",") if p.strip()}
        return "*" in perms or key in perms


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    address = db.Column(db.String(300), default="")
    pppoe_id = db.Column(db.String(100), unique=True, nullable=False)
    static_ip = db.Column(db.String(100), default="")
    mac_address = db.Column(db.String(100), default="")
    sales_rate = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    purchase_rate = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    expiry_date = db.Column(db.Date, default=date.today)
    status = db.Column(db.String(20), default="Active")


class LedgerEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    customer = db.relationship("Customer")
    entry_type = db.Column(db.String(10), nullable=False)  # debit or credit
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    note = db.Column(db.String(300), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Complaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    customer = db.relationship("Customer")
    issue_type = db.Column(db.String(120), nullable=False)
    details = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), default="Open")
    assigned_to = db.Column(db.String(120), default="")
    resolution_note = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    note = db.Column(db.String(300), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class InventoryItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    stock = db.Column(db.Integer, default=0)
    unit_price = db.Column(db.Numeric(12, 2), default=0)


class InventoryIssue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    customer = db.relationship("Customer")
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_item.id"), nullable=False)
    item = db.relationship("InventoryItem")
    qty = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PayrollRun(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    month = db.Column(db.String(20), nullable=False)
    staff_name = db.Column(db.String(120), nullable=False)
    base_salary = db.Column(db.Numeric(12, 2), nullable=False)
    commission = db.Column(db.Numeric(12, 2), nullable=False)
    net_pay = db.Column(db.Numeric(12, 2), nullable=False)


class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor = db.Column(db.String(120), nullable=False)
    action = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id: str):
    return User.query.get(int(user_id))


@dataclass
class LedgerTotals:
    debit: Decimal
    credit: Decimal

    @property
    def balance(self) -> Decimal:
        return self.debit - self.credit


def log_action(action: str) -> None:
    actor = current_user.name if current_user.is_authenticated else "system"
    db.session.add(ActivityLog(actor=actor, action=action))
    db.session.commit()


def post_ledger(customer_id: int, entry_type: str, category: str, amount: Decimal, note: str = "") -> None:
    db.session.add(
        LedgerEntry(customer_id=customer_id, entry_type=entry_type, category=category, amount=amount, note=note)
    )


def ledger_totals(customer_id: int) -> LedgerTotals:
    debit = db.session.query(func.coalesce(func.sum(LedgerEntry.amount), 0)).filter_by(customer_id=customer_id, entry_type="debit").scalar()
    credit = db.session.query(func.coalesce(func.sum(LedgerEntry.amount), 0)).filter_by(customer_id=customer_id, entry_type="credit").scalar()
    return LedgerTotals(Decimal(debit), Decimal(credit))


def activate_customer(customer: Customer, payment: Decimal, cycle_days: int = 30) -> None:
    post_ledger(customer.id, "credit", "payment", payment, "Renewal payment")
    post_ledger(customer.id, "debit", "monthly_service", Decimal(customer.sales_rate), "Monthly package charge")
    today = date.today()
    base_date = customer.expiry_date if customer.expiry_date and customer.expiry_date >= today else today
    customer.expiry_date = base_date + timedelta(days=cycle_days)
    customer.status = "Active"


@app.route("/init-db")
def init_db():
    db.create_all()
    if not Role.query.filter_by(name="Admin").first():
        admin_role = Role(name="Admin", permissions="*")
        staff_role = Role(name="Staff", permissions="dashboard,customers,ledger,complaints,reports")
        db.session.add_all([admin_role, staff_role])
        db.session.flush()
        admin = User(
            name="Admin",
            email="admin@isp.local",
            password_md5=hashlib.md5("admin123".encode()).hexdigest(),
            role_id=admin_role.id,
            base_salary=50000,
        )
        db.session.add(admin)
        db.session.commit()
    return "Database initialized. Login: admin@isp.local / admin123"


@app.route("/", methods=["GET"])
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        user = User.query.filter_by(email=email, active=True).first()
        if user and user.password_md5 == hashlib.md5(password.encode()).hexdigest():
            login_user(user)
            log_action("Logged in")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    log_action("Logged out")
    logout_user()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    metrics = {
        "customers": Customer.query.count(),
        "open_complaints": Complaint.query.filter(Complaint.status != "Solved").count(),
        "monthly_collections": db.session.query(func.coalesce(func.sum(LedgerEntry.amount), 0)).filter(
            LedgerEntry.entry_type == "credit"
        ).scalar(),
        "expenses": db.session.query(func.coalesce(func.sum(Expense.amount), 0)).scalar(),
    }
    return render_template("dashboard.html", metrics=metrics)


@app.route("/customers", methods=["GET", "POST"])
@login_required
def customers():
    if request.method == "POST":
        c = Customer(
            name=request.form["name"],
            phone=request.form["phone"],
            address=request.form["address"],
            pppoe_id=request.form["pppoe_id"],
            static_ip=request.form["static_ip"],
            mac_address=request.form["mac_address"],
            sales_rate=Decimal(request.form["sales_rate"] or 0),
            purchase_rate=Decimal(request.form["purchase_rate"] or 0),
            expiry_date=date.today() + timedelta(days=30),
        )
        db.session.add(c)
        db.session.commit()
        log_action(f"Created customer #{c.id}")
        return redirect(url_for("customers"))
    return render_template("customers.html", customers=Customer.query.order_by(Customer.id.desc()).all())


@app.route("/billing/ledger/<int:customer_id>")
@login_required
def customer_ledger(customer_id: int):
    customer = Customer.query.get_or_404(customer_id)
    entries = LedgerEntry.query.filter_by(customer_id=customer_id).order_by(LedgerEntry.id.desc()).all()
    totals = ledger_totals(customer_id)
    return render_template("ledger.html", customer=customer, entries=entries, totals=totals)


@app.route("/billing/collect", methods=["POST"])
@login_required
def collect_payment():
    customer_id = int(request.form["customer_id"])
    amount = Decimal(request.form["amount"])
    post_ledger(customer_id, "credit", "payment", amount, request.form.get("note", ""))
    db.session.commit()
    log_action(f"Collected payment for customer #{customer_id}")
    return redirect(url_for("customer_ledger", customer_id=customer_id))


@app.route("/billing/activate", methods=["POST"])
@login_required
def activate():
    customer = Customer.query.get_or_404(int(request.form["customer_id"]))
    amount = Decimal(request.form["amount"])
    activate_customer(customer, amount, 30)
    db.session.commit()
    log_action(f"Activated customer #{customer.id}")
    return redirect(url_for("customer_ledger", customer_id=customer.id))


@app.route("/billing/extra", methods=["POST"])
@login_required
def extra_charge():
    customer_id = int(request.form["customer_id"])
    amount = Decimal(request.form["amount"])
    category = request.form["category"]
    post_ledger(customer_id, "debit", category, amount, request.form.get("note", ""))
    db.session.commit()
    log_action(f"Extra charge for customer #{customer_id}")
    return redirect(url_for("customer_ledger", customer_id=customer_id))


@app.route("/complaints", methods=["GET", "POST"])
@login_required
def complaints():
    if request.method == "POST":
        complaint = Complaint(
            customer_id=int(request.form["customer_id"]),
            issue_type=request.form["issue_type"],
            details=request.form["details"],
            assigned_to=request.form.get("assigned_to", ""),
        )
        db.session.add(complaint)
        db.session.commit()
        log_action(f"Created complaint #{complaint.id}")
        return redirect(url_for("complaints"))
    return render_template(
        "complaints.html",
        complaints=Complaint.query.order_by(Complaint.id.desc()).all(),
        customers=Customer.query.order_by(Customer.id.desc()).all(),
    )


@app.route("/complaints/<int:complaint_id>", methods=["POST"])
@login_required
def update_complaint(complaint_id: int):
    complaint = Complaint.query.get_or_404(complaint_id)
    complaint.status = request.form["status"]
    complaint.assigned_to = request.form["assigned_to"]
    complaint.resolution_note = request.form.get("resolution_note", "")
    db.session.commit()
    log_action(f"Updated complaint #{complaint_id}")
    return redirect(url_for("complaints"))


@app.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    if request.method == "POST":
        exp = Expense(category=request.form["category"], amount=Decimal(request.form["amount"]), note=request.form["note"])
        db.session.add(exp)
        db.session.commit()
        log_action(f"Created expense #{exp.id}")
        return redirect(url_for("expenses"))
    return render_template("expenses.html", expenses=Expense.query.order_by(Expense.id.desc()).all())


@app.route("/inventory", methods=["GET", "POST"])
@login_required
def inventory():
    if request.method == "POST":
        item = InventoryItem(name=request.form["name"], stock=int(request.form["stock"]), unit_price=Decimal(request.form["unit_price"]))
        db.session.add(item)
        db.session.commit()
        log_action(f"Added inventory item #{item.id}")
        return redirect(url_for("inventory"))
    return render_template(
        "inventory.html",
        items=InventoryItem.query.order_by(InventoryItem.id.desc()).all(),
        customers=Customer.query.order_by(Customer.id.desc()).all(),
    )


@app.route("/inventory/issue", methods=["POST"])
@login_required
def issue_inventory():
    item = InventoryItem.query.get_or_404(int(request.form["item_id"]))
    customer_id = int(request.form["customer_id"])
    qty = int(request.form["qty"])
    if item.stock < qty:
        flash("Insufficient stock", "danger")
        return redirect(url_for("inventory"))
    item.stock -= qty
    db.session.add(InventoryIssue(customer_id=customer_id, item_id=item.id, qty=qty))
    post_ledger(customer_id, "debit", "hardware", Decimal(item.unit_price) * qty, f"Issued {item.name} x{qty}")
    db.session.commit()
    log_action(f"Issued inventory item #{item.id} to customer #{customer_id}")
    return redirect(url_for("inventory"))


@app.route("/hr/payroll", methods=["GET", "POST"])
@login_required
def payroll():
    if request.method == "POST":
        month = request.form["month"]
        for user in User.query.filter_by(active=True).all():
            commission = Decimal("0")
            runs = PayrollRun.query.filter_by(month=month, staff_name=user.name).count()
            if runs == 0:
                net = Decimal(user.base_salary) + commission
                db.session.add(PayrollRun(month=month, staff_name=user.name, base_salary=user.base_salary, commission=commission, net_pay=net))
        db.session.commit()
        log_action(f"Processed payroll for {month}")
        return redirect(url_for("payroll"))
    return render_template("payroll.html", runs=PayrollRun.query.order_by(PayrollRun.id.desc()).all())


@app.route("/reports/profit-loss")
@login_required
def profit_loss():
    income = db.session.query(func.coalesce(func.sum(LedgerEntry.amount), 0)).filter_by(entry_type="credit").scalar()
    bandwidth_cost = db.session.query(func.coalesce(func.sum(Customer.purchase_rate), 0)).scalar()
    expenses_total = db.session.query(func.coalesce(func.sum(Expense.amount), 0)).scalar()
    payroll_total = db.session.query(func.coalesce(func.sum(PayrollRun.net_pay), 0)).scalar()
    net = Decimal(income) - (Decimal(bandwidth_cost) + Decimal(expenses_total) + Decimal(payroll_total))
    return render_template(
        "reports.html",
        income=income,
        bandwidth_cost=bandwidth_cost,
        expenses_total=expenses_total,
        payroll_total=payroll_total,
        net=net,
        defaulters=Customer.query.filter((Customer.expiry_date < date.today()) | (Customer.status == "Suspended")).all(),
        logs=ActivityLog.query.order_by(ActivityLog.id.desc()).limit(50).all(),
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

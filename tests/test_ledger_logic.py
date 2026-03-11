from datetime import date, timedelta
from decimal import Decimal

from app import app, db, Customer, ledger_totals, post_ledger, activate_customer


def setup_function():
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    app.config["TESTING"] = True
    with app.app_context():
        db.drop_all()
        db.create_all()


def test_ledger_totals_balance():
    with app.app_context():
        c = Customer(name="A", phone="1", pppoe_id="u1", sales_rate=1000, purchase_rate=500)
        db.session.add(c)
        db.session.commit()

        post_ledger(c.id, "debit", "monthly_service", Decimal("1000"))
        post_ledger(c.id, "credit", "payment", Decimal("400"))
        db.session.commit()

        totals = ledger_totals(c.id)
        assert totals.debit == Decimal("1000.00")
        assert totals.credit == Decimal("400.00")
        assert totals.balance == Decimal("600.00")


def test_activation_extends_expiry_from_current_if_active():
    with app.app_context():
        current_expiry = date.today() + timedelta(days=5)
        c = Customer(name="B", phone="2", pppoe_id="u2", sales_rate=1200, purchase_rate=700, expiry_date=current_expiry)
        db.session.add(c)
        db.session.commit()

        activate_customer(c, Decimal("1200"), cycle_days=30)
        db.session.commit()

        assert c.expiry_date == current_expiry + timedelta(days=30)
        totals = ledger_totals(c.id)
        assert totals.debit == Decimal("1200.00")
        assert totals.credit == Decimal("1200.00")

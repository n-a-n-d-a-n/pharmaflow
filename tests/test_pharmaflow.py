"""Run from the repository root with python -m unittest discover -s tests."""
import os
import sqlite3
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

with patch.dict(os.environ, DATABASE_URL="sqlite:///:memory:", SECRET_KEY="test-only"):
    from app import (app, db, Customer, Medicine, Order, OrderItem, PurchaseOrder,
                     PurchaseOrderItem, Supplier, User, MessageLog)


class DatabaseCase(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        with app.app_context():
            self.assertEqual(db.engine.url.database, ":memory:")
            db.create_all()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def role(self, name):
        with self.client.session_transaction() as session:
            session.update(user_id=1, user_role=name, user_name="Test")


class Transactions(DatabaseCase):
    def setUp(self):
        super().setUp()
        self.role("admin")
        with app.app_context():
            db.session.add(Customer(name="Example customer"))
            db.session.add(Supplier(name="Example supplier"))
            for name, stock in [("A", 10), ("B", 2)]:
                db.session.add(Medicine(name=name, stock=stock, price=12.5,
                                        expiry_date=date(2099, 1, 1), category="Demo"))
            db.session.commit()

    def submit(self, quantities, ids=("1", "2"), purchase=False, owner="1"):
        return self.client.post("/purchase_orders" if purchase else "/orders", data={
            "supplier_id" if purchase else "customer_id": owner,
            "item_medicine_id[]": list(ids), "item_quantity[]": list(quantities),
        })

    def status(self, value):
        return self.client.post("/purchase_orders/1/status", data={"status": value})

    def stock(self):
        with app.app_context():
            return [m.stock for m in Medicine.query.order_by(Medicine.medicine_id)]

    def test_sale_and_pdf(self):
        result = self.submit(["3", "1"])
        self.assertEqual(result.location, "/invoice/1")
        self.assertEqual(self.stock(), [7, 1])
        pdf = self.client.get(result.location)
        self.assertEqual(pdf.mimetype, "application/pdf")
        self.assertTrue(pdf.data.startswith(b"%PDF-"))
        with app.app_context():
            self.assertEqual(OrderItem.query.count(), 2)

    def test_shortage_rolls_back_prior_lines(self):
        self.submit(["4", "3"])
        self.assertEqual(self.stock(), [10, 2])
        with app.app_context():
            self.assertEqual(Order.query.count(), 0)
            self.assertEqual(OrderItem.query.count(), 0)

    def test_duplicate_rows_use_combined_quantity(self):
        self.submit(["6", "5"], ["1", "1"])
        self.assertEqual(self.stock(), [10, 2])
        self.submit(["6", "4"], ["1", "1"])
        self.assertEqual(self.stock(), [0, 2])
        with app.app_context():
            self.assertEqual(OrderItem.query.one().quantity, 10)

    def test_bad_forms_leave_no_records(self):
        for purchase in (False, True):
            for ids, qty, owner in [([], [], "1"), (["1"], ["0"], "1"),
                                    (["1"], ["-1"], "1"), (["1"], ["x"], "1"),
                                    (["1", "2"], ["1"], "1"), (["42"], ["2"], "1"),
                                    (["1"], ["1"], "42")]:
                with self.subTest(purchase=purchase, ids=ids, qty=qty, owner=owner):
                    self.assertEqual(self.submit(qty, ids, purchase, owner).status_code, 302)
                    with app.app_context():
                        for model in (Order, OrderItem, PurchaseOrder, PurchaseOrderItem):
                            self.assertEqual(model.query.count(), 0)
        self.assertEqual(self.stock(), [10, 2])

    def test_receipt_replay_and_cancellation(self):
        self.submit(["5", "8"], purchase=True)
        self.assertEqual(self.stock(), [10, 2])
        for status, expected in [("Received", [15, 10]), ("Received", [15, 10]),
                                 ("Cancelled", [10, 2]), ("Pending", [10, 2])]:
            self.status(status)
            self.assertEqual(self.stock(), expected)
            with app.app_context():
                self.assertEqual(PurchaseOrder.query.one().status, status)

    def test_insufficient_stock_prevents_partial_reversal(self):
        self.submit(["5", "8"], purchase=True)
        self.status("Received")
        self.submit(["1", "9"])
        self.status("Cancelled")
        self.assertEqual(self.stock(), [14, 1])
        with app.app_context():
            self.assertEqual(PurchaseOrder.query.one().status, "Received")

    def test_unknown_status(self):
        self.submit(["2", "3"], purchase=True)
        self.assertEqual(self.status("Invalid").status_code, 400)
        with app.app_context():
            self.assertEqual(PurchaseOrder.query.one().status, "Pending")

    def test_read_only_roles(self):
        self.submit(["2", "3"], purchase=True)
        self.role("auditor")
        self.assertNotIn(b"Place Order", self.client.get("/orders").data)
        self.assertEqual(self.submit(["1", "1"]).status_code, 403)
        for name in ("auditor", "supplier"):
            self.role(name)
            self.assertNotIn(b"Create Purchase Order", self.client.get("/purchase_orders").data)
            self.assertEqual(self.submit(["1", "1"], purchase=True).status_code, 403)
            self.status("Received")
        self.assertEqual(self.stock(), [10, 2])

    def test_invoice_permissions(self):
        self.submit(["2", "1"])
        self.role("supplier")
        self.assertEqual(self.client.get("/invoice/1").location, "/")
        self.client.get("/logout")
        self.assertTrue(self.client.get("/invoice/1").location.startswith("/login"))


class Setup(DatabaseCase):
    def test_demo_login_and_pages(self):
        cli = app.test_cli_runner()
        self.assertEqual(cli.invoke(args=["init-demo"]).exit_code, 0)
        self.assertIn("skipped", cli.invoke(args=["init-demo"]).output)
        with app.app_context():
            self.assertEqual([m.query.count() for m in
                              (User, Medicine, Customer, Supplier, Order, PurchaseOrder)],
                             [12, 80, 50, 10, 100, 50])
        login = self.client.post("/login?next=https://example.org", data={
            "email": "admin@pharma.com", "password": "admin123"})
        self.assertEqual(login.location, "/")
        for page in ("", "dashboard", "orders", "purchase_orders", "medicines",
                     "customers", "suppliers", "features", "about", "contact"):
            with self.subTest(page=page):
                self.assertEqual(self.client.get("/" + page).status_code, 200)

    def test_contact_subject(self):
        self.client.post("/contact", data={"name": "Demo", "email": "demo@example.org",
                                           "subject": "Inventory", "message": "Test"})
        with app.app_context():
            self.assertEqual(MessageLog.query.one().subject, "Inventory")

    def test_sqlite_checks_foreign_keys(self):
        with app.app_context():
            self.assertEqual(db.session.execute(db.text("PRAGMA foreign_keys")).scalar(), 1)

    def test_sql_example_matches_model_columns_and_links(self):
        with sqlite3.connect(":memory:") as con:
            con.executescript((Path(__file__).resolve().parents[1] / "database.sql").read_text(encoding="utf-8"))
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            for name, table in db.metadata.tables.items():
                columns = {r[1] for r in con.execute(f"PRAGMA table_info({name})")}
                self.assertEqual(columns, set(table.columns.keys()))
                links = {(r[3], r[2], r[4]) for r in con.execute(f"PRAGMA foreign_key_list({name})")}
                self.assertEqual(links, {(fk.parent.name, fk.column.table.name, fk.column.name)
                                         for fk in table.foreign_keys})

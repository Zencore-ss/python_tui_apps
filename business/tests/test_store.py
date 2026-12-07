import pytest

from wrench_ledger import core
from wrench_ledger.store import LedgerStore


@pytest.fixture()
def store(tmp_path):
    s = LedgerStore(tmp_path / "test.db")
    yield s
    s.close()


@pytest.fixture()
def customer(store):
    return store.add_customer("Ada Lovelace", "555-0100", "12 Lyndale Ave S", "Minneapolis")


def make_lines():
    return [
        core.LineItem("Standard tune-up", "labor", 15000),
        core.LineItem("Chain", "parts", 4000),
        core.LineItem("Service call / travel", "travel", 2500),
    ]


class TestSeeding:
    def test_default_menu_seeded(self, store):
        names = [s["name"] for s in store.list_services()]
        assert "Basic tune-up" in names
        assert "Visit minimum" in names
        assert len(names) == 10

    def test_default_tax_rates_seeded(self, store):
        rates = store.tax_rates()
        assert rates["MN state"] == 6875
        assert rates["Minneapolis"] == 7775
        assert rates["St. Paul"] == 7875
        notes = store.tax_rate_notes()
        assert "verify current rate with MN DOR" in notes["Minneapolis"]

    def test_migrations_table(self, store):
        rows = store.conn.execute("SELECT version FROM migrations ORDER BY version").fetchall()
        assert [r["version"] for r in rows] == [1]


class TestQuoteToInvoice:
    def test_convert_assigns_sequential_number(self, store, customer):
        q1 = store.create_job("quote", customer["id"], "2027-03-01", make_lines())
        q2 = store.create_job("quote", customer["id"], "2027-03-02", make_lines())
        inv1 = store.convert_quote_to_invoice(q1["id"])
        inv2 = store.convert_quote_to_invoice(q2["id"])
        assert inv1["number"] == "INV-2027-0001"
        assert inv2["number"] == "INV-2027-0002"
        assert inv1["status"] == "booked"
        assert inv1["kind"] == "invoice"
        assert [l["description"] for l in inv1["lines"]] == [l.description for l in make_lines()]
        # quote stays a quote
        assert store.get_job(q1["id"])["kind"] == "quote"

    def test_year_in_number_matches_job_date(self, store, customer):
        q = store.create_job("quote", customer["id"], "2028-01-15", make_lines())
        inv = store.convert_quote_to_invoice(q["id"])
        assert inv["number"].startswith("INV-2028-")

    def test_cannot_convert_invoice(self, store, customer):
        q = store.create_job("quote", customer["id"], "2027-03-01", make_lines())
        inv = store.convert_quote_to_invoice(q["id"])
        with pytest.raises(ValueError):
            store.convert_quote_to_invoice(inv["id"])

    def test_totals_tax_uses_customer_city(self, store):
        mpls = store.add_customer("Mpls Rider", city="Minneapolis")
        stp = store.add_customer("Stp Rider", city="St. Paul")
        q_mpls = store.create_job("quote", mpls["id"], "2027-03-01", make_lines())
        q_stp = store.create_job("quote", stp["id"], "2027-03-01", make_lines())
        t_mpls = store.get_job(q_mpls["id"])["totals"]
        t_stp = store.get_job(q_stp["id"])["totals"]
        # parts $40: 7.775% -> $3.11 ; 7.875% -> $3.15
        assert t_mpls.tax_cents == 311
        assert t_stp.tax_cents == 315


class TestPaymentsAndTime:
    def test_mark_paid(self, store, customer):
        inv = store.convert_quote_to_invoice(
            store.create_job("quote", customer["id"], "2027-03-01", make_lines())["id"]
        )
        updated = store.mark_paid(inv["id"], "square")
        assert updated["status"] == "paid"
        assert updated["payment_method"] == "square"

    def test_mark_paid_rejects_quote(self, store, customer):
        q = store.create_job("quote", customer["id"], "2027-03-01", make_lines())
        with pytest.raises(ValueError):
            store.mark_paid(q["id"], "cash")

    def test_invalid_payment_method(self, store, customer):
        inv = store.convert_quote_to_invoice(
            store.create_job("quote", customer["id"], "2027-03-01", make_lines())["id"]
        )
        with pytest.raises(ValueError):
            store.mark_paid(inv["id"], "venmo")

    def test_log_time(self, store, customer):
        q = store.create_job("quote", customer["id"], "2027-03-01", make_lines())
        store.log_time(q["id"], 45, "on site")
        job = store.log_time(q["id"], 30)
        assert sum(l["minutes"] for l in job["time_logs"]) == 75

    def test_log_time_rejects_zero(self, store, customer):
        q = store.create_job("quote", customer["id"], "2027-03-01", make_lines())
        with pytest.raises(ValueError):
            store.log_time(q["id"], 0)


class TestReports:
    def test_monthly_report(self, store, customer):
        inv = store.convert_quote_to_invoice(
            store.create_job("quote", customer["id"], "2027-04-10", make_lines())["id"]
        )
        store.mark_paid(inv["id"], "cash")
        summary = store.monthly_summary("2027-04")
        assert summary.job_count == 1
        assert summary.labor_cents == 15000
        assert summary.parts_cents == 4000
        assert summary.travel_cents == 2500
        # Minneapolis 7.775% of $40 = $3.11
        assert summary.tax_cents == 311
        assert summary.cash_cents == summary.revenue_cents

    def test_hourly_report(self, store, customer):
        inv = store.convert_quote_to_invoice(
            store.create_job("quote", customer["id"], "2027-04-10", [core.LineItem("Flat fix", "labor", 3000)])["id"]
        )
        store.set_status(inv["id"], "done")
        store.log_time(inv["id"], 60)
        rows = store.hourly_report()
        assert len(rows) == 1
        assert rows[0].service == "Flat fix"
        assert rows[0].cents_per_hour == 3000  # $30/hr
        assert rows[0].flagged  # under $90/hr


class TestMenuEditing:
    def test_add_edit_remove(self, store):
        s = store.add_service("Bell install", 1500, "labor", 15)
        assert s["price_cents"] == 1500
        s = store.edit_service(s["id"], price_cents=2000, tax_class="parts")
        assert s["price_cents"] == 2000
        assert s["tax_class"] == "parts"
        store.remove_service(s["id"])
        with pytest.raises(KeyError):
            store.get_service(s["id"])

    def test_invalid_tax_class(self, store):
        with pytest.raises(ValueError):
            store.add_service("Bad", 100, "bogus")

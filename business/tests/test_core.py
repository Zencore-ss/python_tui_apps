import pytest

from wrench_ledger import core


def line(desc, tax_class, cents, qty=1):
    return core.LineItem(desc, tax_class, cents, qty)


class TestMoneyParsing:
    def test_parse_plain(self):
        assert core.parse_money("12.34") == 1234

    def test_parse_dollar_and_comma(self):
        assert core.parse_money("$1,234.56") == 123456

    def test_parse_whole_dollars(self):
        assert core.parse_money("100") == 10000

    def test_parse_one_decimal_digit(self):
        assert core.parse_money("7.5") == 750

    def test_invalid(self):
        with pytest.raises(ValueError):
            core.parse_money("abc")
        with pytest.raises(ValueError):
            core.parse_money("")

    def test_format(self):
        assert core.format_money(123456) == "$1,234.56"
        assert core.format_money(5) == "$0.05"
        assert core.format_money(-250) == "-$2.50"


class TestTaxMath:
    def test_state_rate_on_parts(self):
        # 6.875% of $100.00 = $6.875 -> $6.88
        assert core.compute_tax_cents(10000, 6875) == 688

    def test_minneapolis_rate(self):
        # 7.775% of $100.00 = $7.775 -> $7.78
        assert core.compute_tax_cents(10000, 7775) == 778

    def test_st_paul_rate(self):
        # 7.875% of $20.00 = $1.575 -> $1.58
        assert core.compute_tax_cents(2000, 7875) == 158

    def test_no_tax_on_labor_or_travel(self):
        lines = [
            line("Tune-up", "labor", 15000),
            line("Travel", "travel", 2500),
        ]
        totals = core.compute_totals(lines, 7875)
        assert totals.tax_cents == 0
        assert totals.grand_total_cents == 17500

    def test_tax_only_on_parts(self):
        lines = [
            line("Tune-up", "labor", 15000),
            line("Chain", "parts", 4000),
            line("Travel", "travel", 2500),
        ]
        totals = core.compute_totals(lines, 6875)
        # 6.875% of $40 = $2.75
        assert totals.tax_cents == 275
        assert totals.labor_cents == 15000
        assert totals.parts_cents == 4000
        assert totals.travel_cents == 2500
        assert totals.grand_total_cents == 15000 + 4000 + 2500 + 275

    def test_zero_parts_no_tax(self):
        assert core.compute_tax_cents(0, 6875) == 0

    def test_rate_lookup_case_insensitive(self):
        rates = {"MN state": 6875, "Minneapolis": 7775, "St. Paul": 7875}
        assert core.tax_rate_for_city("minneapolis", rates) == 7775
        assert core.tax_rate_for_city("ST. PAUL", rates) == 7875
        assert core.tax_rate_for_city("Nowhere", rates) == 6875
        assert core.tax_rate_for_city("", rates) == 6875


class TestFS152:
    def test_combined_line_warns(self):
        warning = core.fs152_check("Parts and labor combo repair")
        assert warning == core.FS152_WARNING
        assert "Fact Sheet 152" in warning

    def test_separate_lines_do_not_warn(self):
        assert core.fs152_check("Brake pads per wheel") is None
        assert core.fs152_check("Basic tune-up labor") is None
        assert core.fs152_check("Chain replacement parts") is None


class TestEffectiveHourly:
    def test_basic(self):
        # $150 over 60 min = $150/hr
        assert core.effective_hourly_cents(15000, 60) == 15000

    def test_no_minutes(self):
        assert core.effective_hourly_cents(15000, 0) is None

    def test_flag_under_90(self):
        assert core.is_hourly_flagged(8999)
        assert not core.is_hourly_flagged(9000)
        assert not core.is_hourly_flagged(None)
        # $75 over 60 min = $75/hr -> flagged
        cph = core.effective_hourly_cents(7500, 60)
        assert core.is_hourly_flagged(cph)

    def test_hourly_report_aggregation(self):
        rows = [("Flat fix", 3000, 30), ("Flat fix", 3000, 30)]
        report = core.hourly_report(rows)
        assert len(report) == 1
        row = report[0]
        assert row.service == "Flat fix"
        assert row.jobs == 2
        assert row.minutes == 60
        assert row.cents_per_hour == 6000
        assert row.flagged


class TestInvoiceNumbering:
    def test_format(self):
        assert core.invoice_number(2027, 1) == "INV-2027-0001"
        assert core.invoice_number(2027, 123) == "INV-2027-0123"

    def test_next_sequence(self):
        numbers = ["INV-2027-0001", "INV-2027-0002", "INV-2026-0099"]
        assert core.next_invoice_sequence(numbers, 2027) == 3
        assert core.next_invoice_sequence(numbers, 2028) == 1
        assert core.next_invoice_sequence([], 2027) == 1


class TestMonthlySummary:
    def test_summary(self):
        jobs = [
            {"date": "2027-01-05", "labor_cents": 10000, "parts_cents": 2000, "travel_cents": 2500, "tax_cents": 138, "payment_method": "cash"},
            {"date": "2027-01-20", "labor_cents": 15000, "parts_cents": 0, "travel_cents": 0, "tax_cents": 0, "payment_method": "square"},
            {"date": "2027-02-01", "labor_cents": 99999, "parts_cents": 0, "travel_cents": 0, "tax_cents": 0, "payment_method": "cash"},
        ]
        s = core.summarize_month(jobs, "2027-01")
        assert s.job_count == 2
        assert s.labor_cents == 25000
        assert s.parts_cents == 2000
        assert s.travel_cents == 2500
        assert s.tax_cents == 138
        assert s.revenue_cents == 29638
        assert s.cash_cents == 14638
        assert s.square_cents == 15000
        assert s.average_ticket_cents == 14819

    def test_empty_month(self):
        s = core.summarize_month([], "2027-03")
        assert s.job_count == 0
        assert s.revenue_cents == 0
        assert s.average_ticket_cents == 0


class TestLineItem:
    def test_invalid_tax_class(self):
        with pytest.raises(ValueError):
            core.LineItem("x", "bogus", 100)

    def test_line_total(self):
        assert line("Chain", "parts", 2500, 3).total_cents == 7500

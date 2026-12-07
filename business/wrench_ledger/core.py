"""Pure business logic for wrench-ledger.

This module has zero CLI/TUI imports. All money is integer cents, all
timestamps ISO-8601 strings, and every calculation here is a pure function
so it can be unit-tested without a database or a terminal.
"""

from __future__ import annotations

from dataclasses import dataclass, field

LABOR = "labor"
PARTS = "parts"
TRAVEL = "travel"
TAX_CLASSES = (LABOR, PARTS, TRAVEL)

STATUSES = ("quote", "booked", "done", "paid")
PAYMENT_METHODS = ("cash", "square", "other")

FS152_WARNING = (
    "Combined parts+labor charges may make the entire invoice taxable under "
    "MN DOR Fact Sheet 152. Keep them on separate lines."
)

HOURLY_FLAG_THRESHOLD_CENTS = 9000  # $90.00/hr

DEFAULT_MENU = (
    ("Basic tune-up", 10000, LABOR, 60),
    ("Standard tune-up", 15000, LABOR, 90),
    ("Overhaul", 35000, LABOR, 240),
    ("Flat fix", 3000, LABOR, 20),
    ("Brake pads per wheel", 2500, LABOR, 30),
    ("Chain replacement", 2500, LABOR, 30),
    ("Cassette replacement", 3000, LABOR, 45),
    ("Wheel true", 3000, LABOR, 30),
    ("Service call / travel", 2500, TRAVEL, 30),
    ("Visit minimum", 7500, LABOR, 45),
)

# rate is stored as thousandths of a percent: 6875 == 6.875%
DEFAULT_TAX_RATES = (
    ("MN state", 6875, "verify current rate with MN DOR"),
    ("Minneapolis", 7775, "verify current rate with MN DOR"),
    ("St. Paul", 7875, "verify current rate with MN DOR"),
)

DEFAULT_TAX_CITY = "MN state"


@dataclass(frozen=True)
class LineItem:
    description: str
    tax_class: str
    unit_cents: int
    quantity: int = 1

    def __post_init__(self):
        if self.tax_class not in TAX_CLASSES:
            raise ValueError(f"invalid tax class: {self.tax_class!r}")
        if self.unit_cents < 0 or self.quantity <= 0:
            raise ValueError("unit price must be >= 0 and quantity > 0")

    @property
    def total_cents(self) -> int:
        return self.unit_cents * self.quantity


@dataclass(frozen=True)
class Totals:
    labor_cents: int
    parts_cents: int
    travel_cents: int
    tax_cents: int
    grand_total_cents: int

    @property
    def billable_cents(self) -> int:
        return self.grand_total_cents


@dataclass
class MonthlySummary:
    year_month: str
    job_count: int
    labor_cents: int
    parts_cents: int
    travel_cents: int
    tax_cents: int
    revenue_cents: int
    cash_cents: int
    square_cents: int
    other_cents: int
    average_ticket_cents: int


@dataclass
class HourlyRow:
    service: str
    jobs: int
    minutes: int
    revenue_cents: int
    cents_per_hour: int
    flagged: bool = field(default=False)


def parse_money(text: str) -> int:
    """Parse a dollar string like '12.34' or '$12.34' into integer cents."""
    cleaned = text.strip().replace("$", "").replace(",", "")
    if not cleaned:
        raise ValueError("empty amount")
    if cleaned.count(".") > 1:
        raise ValueError(f"invalid amount: {text!r}")
    whole, _, frac = cleaned.partition(".")
    if whole == "":
        whole = "0"
    if not whole.isdigit() or (frac and not frac.isdigit()):
        raise ValueError(f"invalid amount: {text!r}")
    frac = (frac + "00")[:2]
    return int(whole) * 100 + int(frac)


def format_money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def tax_rate_for_city(city: str, rates: dict[str, int], default: str = DEFAULT_TAX_CITY) -> int:
    """Look up the rate (thousandths of a percent) for a city, case-insensitive.

    Falls back to the default (MN state) rate for unknown cities.
    """
    if not city:
        return rates[default]
    key = city.strip().lower()
    for name, rate in rates.items():
        if name.strip().lower() == key:
            return rate
    return rates[default]


def compute_tax_cents(parts_cents: int, rate_thousandths_pct: int) -> int:
    """Tax on parts only. rate_thousandths_pct: 6875 == 6.875%.

    Rounds half-up to the nearest cent.
    """
    if parts_cents <= 0 or rate_thousandths_pct <= 0:
        return 0
    return (parts_cents * rate_thousandths_pct * 2 + 100000) // 200000


def compute_totals(lines: list[LineItem], rate_thousandths_pct: int) -> Totals:
    labor = sum(l.total_cents for l in lines if l.tax_class == LABOR)
    parts = sum(l.total_cents for l in lines if l.tax_class == PARTS)
    travel = sum(l.total_cents for l in lines if l.tax_class == TRAVEL)
    tax = compute_tax_cents(parts, rate_thousandths_pct)
    return Totals(
        labor_cents=labor,
        parts_cents=parts,
        travel_cents=travel,
        tax_cents=tax,
        grand_total_cents=labor + parts + travel + tax,
    )


def fs152_check(description: str) -> str | None:
    """Return the FS152 warning if a single line's text combines parts and labor."""
    text = description.lower()
    has_parts = "part" in text
    has_labor = "labor" in text or "labour" in text
    if has_parts and has_labor:
        return FS152_WARNING
    return None


def effective_hourly_cents(billable_cents: int, minutes: int) -> int | None:
    """Billable total divided by logged minutes, as cents per hour."""
    if minutes <= 0:
        return None
    return round(billable_cents * 60 / minutes)


def is_hourly_flagged(cents_per_hour: int | None) -> bool:
    return cents_per_hour is not None and cents_per_hour < HOURLY_FLAG_THRESHOLD_CENTS


def invoice_number(year: int, sequence: int) -> str:
    return f"INV-{year}-{sequence:04d}"


def next_invoice_sequence(numbers: list[str], year: int) -> int:
    """Given existing invoice numbers, return the next sequence for `year`."""
    best = 0
    prefix = f"INV-{year}-"
    for number in numbers:
        if number.startswith(prefix):
            try:
                best = max(best, int(number[len(prefix):]))
            except ValueError:
                continue
    return best + 1


def summarize_month(jobs: list[dict], year_month: str) -> MonthlySummary:
    """Aggregate paid/done jobs for a YYYY-MM month.

    Each job dict needs: date ('YYYY-MM-DD'), labor_cents, parts_cents,
    travel_cents, tax_cents, payment_method ('' if unpaid/unknown).
    """
    labor = parts = travel = tax = revenue = 0
    cash = square = other = 0
    count = 0
    for job in jobs:
        if not job.get("date", "").startswith(year_month):
            continue
        count += 1
        labor += job.get("labor_cents", 0)
        parts += job.get("parts_cents", 0)
        travel += job.get("travel_cents", 0)
        tax += job.get("tax_cents", 0)
        job_total = (
            job.get("labor_cents", 0)
            + job.get("parts_cents", 0)
            + job.get("travel_cents", 0)
            + job.get("tax_cents", 0)
        )
        revenue += job_total
        method = job.get("payment_method") or ""
        if method == "cash":
            cash += job_total
        elif method == "square":
            square += job_total
        elif method == "other":
            other += job_total
    avg = round(revenue / count) if count else 0
    return MonthlySummary(
        year_month=year_month,
        job_count=count,
        labor_cents=labor,
        parts_cents=parts,
        travel_cents=travel,
        tax_cents=tax,
        revenue_cents=revenue,
        cash_cents=cash,
        square_cents=square,
        other_cents=other,
        average_ticket_cents=avg,
    )


def hourly_report(rows: list[tuple[str, int, int]]) -> list[HourlyRow]:
    """rows: (service_name, billable_cents, minutes) per completed job."""
    by_service: dict[str, list[int]] = {}
    for service, cents, minutes in rows:
        by_service.setdefault(service, [0, 0, 0])
        by_service[service][0] += 1
        by_service[service][1] += minutes
        by_service[service][2] += cents
    result = []
    for service in sorted(by_service):
        jobs, minutes, cents = by_service[service]
        cph = effective_hourly_cents(cents, minutes)
        result.append(
            HourlyRow(
                service=service,
                jobs=jobs,
                minutes=minutes,
                revenue_cents=cents,
                cents_per_hour=cph if cph is not None else 0,
                flagged=is_hourly_flagged(cph),
            )
        )
    return result

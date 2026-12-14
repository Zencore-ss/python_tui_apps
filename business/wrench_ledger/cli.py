"""argparse CLI for wrench-ledger. Thin layer over store + core + render."""

from __future__ import annotations

import argparse
import sys
from datetime import date

from . import core, render
from .store import LedgerStore


def _resolve_job(store: LedgerStore, ref: str) -> dict:
    try:
        return store.get_job(int(ref))
    except (ValueError, KeyError):
        job = store.find_job_by_number(ref)
        if job is None:
            raise SystemExit(f"error: no quote or invoice matching '{ref}'")
        return job


def _print_fs152_warnings(lines: list[core.LineItem]) -> None:
    for line in lines:
        warning = core.fs152_check(line.description)
        if warning:
            print(f"WARNING: {warning}", file=sys.stderr)


def _print_job(job: dict) -> None:
    fmt = "txt"
    print(render.render(job, fmt), end="")
    for line in job["lines"]:
        warning = core.fs152_check(line["description"])
        if warning:
            print(f"WARNING: {warning}")


# ---- menu ----

def cmd_menu_list(store: LedgerStore, args) -> None:
    services = store.list_services()
    if not services:
        print("No services in the menu.")
        return
    print(f"{'ID':>4}  {'Name':<28} {'Price':>9}  {'Class':<7} {'Min':>5}")
    for s in services:
        print(f"{s['id']:>4}  {s['name']:<28} {core.format_money(s['price_cents']):>9}  {s['tax_class']:<7} {s['duration_min']:>5}")


def cmd_menu_add(store: LedgerStore, args) -> None:
    price = core.parse_money(args.price)
    service = store.add_service(args.name, price, args.tax_class, args.minutes)
    print(f"Added service #{service['id']}: {service['name']} {core.format_money(service['price_cents'])} ({service['tax_class']})")


def cmd_menu_edit(store: LedgerStore, args) -> None:
    price = core.parse_money(args.price) if args.price is not None else None
    service = store.edit_service(args.id, name=args.name, price_cents=price, tax_class=args.tax_class, duration_min=args.minutes)
    print(f"Updated service #{service['id']}: {service['name']} {core.format_money(service['price_cents'])} ({service['tax_class']}, {service['duration_min']} min)")


def cmd_menu_rm(store: LedgerStore, args) -> None:
    service = store.get_service(args.id)
    store.remove_service(args.id)
    print(f"Removed service #{args.id}: {service['name']}")


# ---- customer ----

def cmd_customer_add(store: LedgerStore, args) -> None:
    customer = store.add_customer(args.name, args.phone or "", args.address or "", args.city or "", args.notes or "")
    print(f"Added customer #{customer['id']}: {customer['name']} ({customer['city'] or 'no city'})")


def cmd_customer_list(store: LedgerStore, args) -> None:
    customers = store.list_customers()
    if not customers:
        print("No customers yet.")
        return
    print(f"{'ID':>4}  {'Name':<24} {'Phone':<15} {'City':<14}")
    for c in customers:
        print(f"{c['id']:>4}  {c['name']:<24} {c['phone']:<15} {c['city']:<14}")


def cmd_customer_show(store: LedgerStore, args) -> None:
    c = store.get_customer(args.id)
    print(f"#{c['id']} {c['name']}")
    print(f"  Phone:   {c['phone'] or '-'}")
    print(f"  Address: {c['address'] or '-'}")
    print(f"  City:    {c['city'] or '-'}")
    print(f"  Notes:   {c['notes'] or '-'}")
    rate = store.rate_for_city(c["city"])
    print(f"  Tax rate for this city: {rate / 1000:.3f}%")


# ---- quote ----

def _prompt_lines(store: LedgerStore) -> list[core.LineItem]:
    services = store.list_services()
    print("Service menu:")
    for s in services:
        print(f"  [{s['id']}] {s['name']} - {core.format_money(s['price_cents'])} ({s['tax_class']})")
    lines: list[core.LineItem] = []
    while True:
        choice = input("Menu service ID (blank to finish, 'c' for custom line): ").strip()
        if choice == "":
            if lines:
                break
            print("Add at least one line item.")
            continue
        if choice.lower() == "c":
            desc = input("Description: ").strip()
            tax_class = input("Tax class (labor/parts/travel): ").strip().lower()
            if tax_class not in core.TAX_CLASSES:
                print(f"Invalid tax class; must be one of {core.TAX_CLASSES}")
                continue
            amount = core.parse_money(input("Amount ($): "))
            qty = int(input("Quantity [1]: ").strip() or "1")
            lines.append(core.LineItem(desc, tax_class, amount, qty))
        else:
            try:
                s = store.get_service(int(choice))
            except (ValueError, KeyError):
                print("Unknown service ID.")
                continue
            qty = int(input(f"Quantity for '{s['name']}' [1]: ").strip() or "1")
            lines.append(core.LineItem(s["name"], s["tax_class"], s["price_cents"], qty))
    return lines


def cmd_quote_new(store: LedgerStore, args) -> None:
    customers = store.list_customers()
    if not customers:
        raise SystemExit("No customers yet. Add one first: wrench-ledger customer add ...")
    print("Customers:")
    for c in customers:
        print(f"  [{c['id']}] {c['name']} ({c['city'] or 'no city'})")
    customer_id = int(input("Customer ID: ").strip())
    store.get_customer(customer_id)
    job_date = input(f"Date (YYYY-MM-DD) [{date.today().isoformat()}]: ").strip() or date.today().isoformat()
    date.fromisoformat(job_date)
    lines = _prompt_lines(store)
    _print_fs152_warnings(lines)
    job = store.create_job("quote", customer_id, job_date, lines)
    print(f"Created quote {job['number']} (id {job['id']})")
    _print_job(job)


def cmd_quote_show(store: LedgerStore, args) -> None:
    _print_job(_resolve_job(store, args.id))


def cmd_quote_convert(store: LedgerStore, args) -> None:
    job = _resolve_job(store, args.id)
    if job["kind"] != "quote":
        raise SystemExit(f"error: '{args.id}' is not a quote")
    invoice = store.convert_quote_to_invoice(job["id"])
    print(f"Converted quote {job['number']} -> invoice {invoice['number']}")
    _print_job(invoice)


# ---- invoice ----

def cmd_invoice_show(store: LedgerStore, args) -> None:
    _print_job(_resolve_job(store, args.id))


def cmd_invoice_mark_paid(store: LedgerStore, args) -> None:
    job = _resolve_job(store, args.id)
    updated = store.mark_paid(job["id"], args.method)
    print(f"Marked {updated['number']} paid via {updated['payment_method']}")


# ---- time ----

def cmd_time_log(store: LedgerStore, args) -> None:
    job = _resolve_job(store, args.id)
    updated = store.log_time(job["id"], args.minutes, args.note or "")
    total = sum(l["minutes"] for l in updated["time_logs"])
    print(f"Logged {args.minutes} min on {job['number']} (total {total} min)")


# ---- report ----

def cmd_report_month(store: LedgerStore, args) -> None:
    year_month = args.month
    date.fromisoformat(year_month + "-01")
    summary = store.monthly_summary(year_month)
    print(f"Monthly summary for {summary.year_month}")
    print(f"  Jobs:            {summary.job_count}")
    print(f"  Labor revenue:   {core.format_money(summary.labor_cents)}")
    print(f"  Parts revenue:   {core.format_money(summary.parts_cents)}")
    print(f"  Travel revenue:  {core.format_money(summary.travel_cents)}")
    print(f"  Sales tax:       {core.format_money(summary.tax_cents)}")
    print(f"  Total revenue:   {core.format_money(summary.revenue_cents)}")
    print(f"  Cash:            {core.format_money(summary.cash_cents)}")
    print(f"  Square:          {core.format_money(summary.square_cents)}")
    print(f"  Other:           {core.format_money(summary.other_cents)}")
    print(f"  Average ticket:  {core.format_money(summary.average_ticket_cents)}")


def cmd_report_hourly(store: LedgerStore, args) -> None:
    rows = store.hourly_report()
    if not rows:
        print("No completed jobs with logged time yet.")
        return
    print(f"Effective hourly by service (flag = under {core.format_money(core.HOURLY_FLAG_THRESHOLD_CENTS)}/hr)")
    print(f"{'Service':<28} {'Jobs':>4} {'Minutes':>8} {'Revenue':>10} {'$/hr':>8}  Flag")
    for row in rows:
        marker = "  <-- UNDER $90/hr" if row.flagged else ""
        cph = core.format_money(row.cents_per_hour) if row.minutes else "-"
        print(f"{row.service:<28} {row.jobs:>4} {row.minutes:>8} {core.format_money(row.revenue_cents):>10} {cph:>8}{marker}")


# ---- export ----

def cmd_export(store: LedgerStore, args) -> None:
    job = _resolve_job(store, args.id)
    output = render.render(job, args.format)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(output)
        print(f"Wrote {args.format} export to {args.output}")
    else:
        print(output, end="" if output.endswith("\n") else "\n")


# ---- tui ----

def cmd_tui(store: LedgerStore, args) -> None:
    from .tui import WrenchLedgerApp

    WrenchLedgerApp(store).run()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wrench-ledger",
        description="Offline invoicing and billing calculator for a solo mobile bike mechanic.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    menu = sub.add_parser("menu", help="Manage the service menu")
    menu_sub = menu.add_subparsers(dest="menu_command", required=True)
    p = menu_sub.add_parser("list", help="List services")
    p.set_defaults(func=cmd_menu_list)
    p = menu_sub.add_parser("add", help="Add a service")
    p.add_argument("name")
    p.add_argument("price", help="default price in dollars, e.g. 25.00")
    p.add_argument("tax_class", choices=core.TAX_CLASSES)
    p.add_argument("--minutes", type=int, default=0, help="estimated duration")
    p.set_defaults(func=cmd_menu_add)
    p = menu_sub.add_parser("edit", help="Edit a service")
    p.add_argument("id", type=int)
    p.add_argument("--name")
    p.add_argument("--price")
    p.add_argument("--tax-class", dest="tax_class", choices=core.TAX_CLASSES)
    p.add_argument("--minutes", type=int)
    p.set_defaults(func=cmd_menu_edit)
    p = menu_sub.add_parser("rm", help="Remove a service")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_menu_rm)

    customer = sub.add_parser("customer", help="Manage customers")
    customer_sub = customer.add_subparsers(dest="customer_command", required=True)
    p = customer_sub.add_parser("add", help="Add a customer")
    p.add_argument("name")
    p.add_argument("--phone", default="")
    p.add_argument("--address", default="")
    p.add_argument("--city", default="", help="drives the sales tax rate")
    p.add_argument("--notes", default="")
    p.set_defaults(func=cmd_customer_add)
    p = customer_sub.add_parser("list", help="List customers")
    p.set_defaults(func=cmd_customer_list)
    p = customer_sub.add_parser("show", help="Show a customer")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_customer_show)

    quote = sub.add_parser("quote", help="Quotes")
    quote_sub = quote.add_subparsers(dest="quote_command", required=True)
    p = quote_sub.add_parser("new", help="Create a quote interactively")
    p.set_defaults(func=cmd_quote_new)
    p = quote_sub.add_parser("show", help="Show a quote")
    p.add_argument("id", help="quote id or number, e.g. Q-1")
    p.set_defaults(func=cmd_quote_show)
    p = quote_sub.add_parser("convert", help="Convert a quote to a numbered invoice")
    p.add_argument("id", help="quote id or number")
    p.set_defaults(func=cmd_quote_convert)

    invoice = sub.add_parser("invoice", help="Invoices")
    invoice_sub = invoice.add_subparsers(dest="invoice_command", required=True)
    p = invoice_sub.add_parser("show", help="Show an invoice")
    p.add_argument("id", help="invoice id or number, e.g. INV-2027-0001")
    p.set_defaults(func=cmd_invoice_show)
    p = invoice_sub.add_parser("mark-paid", help="Mark an invoice paid")
    p.add_argument("id")
    p.add_argument("--method", required=True, choices=core.PAYMENT_METHODS)
    p.set_defaults(func=cmd_invoice_mark_paid)

    time = sub.add_parser("time", help="Time tracking")
    time_sub = time.add_subparsers(dest="time_command", required=True)
    p = time_sub.add_parser("log", help="Log time on a job")
    p.add_argument("id", help="job id or number")
    p.add_argument("--minutes", type=int, required=True)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_time_log)

    report = sub.add_parser("report", help="Reports")
    report_sub = report.add_subparsers(dest="report_command", required=True)
    p = report_sub.add_parser("month", help="Monthly summary")
    p.add_argument("month", help="YYYY-MM")
    p.set_defaults(func=cmd_report_month)
    p = report_sub.add_parser("hourly", help="Effective hourly rate per service")
    p.set_defaults(func=cmd_report_hourly)

    export = sub.add_parser("export", help="Export a quote or invoice")
    export.add_argument("id", help="quote/invoice id or number")
    export.add_argument("--format", required=True, choices=sorted(render.RENDERERS))
    export.add_argument("--output", "-o", help="write to file instead of stdout")
    export.set_defaults(func=cmd_export)

    p = sub.add_parser("tui", help="Launch the Textual TUI")
    p.set_defaults(func=cmd_tui)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "tui":
        args.func(LedgerStore(), args)
        return
    with LedgerStore() as store:
        args.func(store, args)


if __name__ == "__main__":
    main()

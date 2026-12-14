"""Textual TUI for wrench-ledger. Thin layer over the store and core."""

from __future__ import annotations

from datetime import date

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Label, Select, Static

from . import core, render
from .store import LedgerStore

EXPORT_DIR_NAME = "exports"


class DashboardScreen(Screen):
    BINDINGS = [
        ("b", "builder", "New quote/invoice"),
        ("m", "menu", "Service menu"),
        ("i", "invoices", "Invoices"),
        ("r", "refresh", "Refresh"),
        ("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield VerticalScroll(
            Static(id="dashboard"),
            id="dashboard-scroll",
        )
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_dashboard()

    def refresh_dashboard(self) -> None:
        store: LedgerStore = self.app.store
        today = date.today().isoformat()
        month = today[:7]
        jobs = store.list_jobs()
        todays = [j for j in jobs if j["job_date"] == today]
        unpaid = [j for j in jobs if j["kind"] == "invoice" and j["status"] != "paid"]
        summary = store.monthly_summary(month)
        lines = [f"== Dashboard — {today} ==", ""]
        lines.append(f"Today's jobs ({len(todays)}):")
        for j in todays or []:
            lines.append(f"  {j['number']} [{j['kind']}/{j['status']}] {j['job_date']}")
        if not todays:
            lines.append("  none")
        lines.append("")
        lines.append(f"Unpaid invoices ({len(unpaid)}):")
        for j in unpaid:
            total = store.totals_for(store.get_job(j["id"]))
            lines.append(f"  {j['number']} {j['job_date']} — {core.format_money(total.grand_total_cents)}")
        if not unpaid:
            lines.append("  none")
        lines.append("")
        lines.append(f"Revenue {month}: {core.format_money(summary.revenue_cents)} "
                     f"across {summary.job_count} jobs "
                     f"(avg ticket {core.format_money(summary.average_ticket_cents)})")
        lines.append(f"  cash {core.format_money(summary.cash_cents)} / "
                     f"square {core.format_money(summary.square_cents)} / "
                     f"other {core.format_money(summary.other_cents)}")
        self.query_one("#dashboard", Static).update("\n".join(lines))

    def action_refresh(self) -> None:
        self.refresh_dashboard()

    def action_builder(self) -> None:
        self.app.push_screen(BuilderScreen())

    def action_menu(self) -> None:
        self.app.push_screen(MenuScreen())

    def action_invoices(self) -> None:
        self.app.push_screen(InvoiceListScreen())


class BuilderScreen(Screen):
    BINDINGS = [
        ("escape", "back", "Back"),
        ("s", "save_quote", "Save as quote"),
        ("v", "save_invoice", "Save as invoice"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[core.LineItem] = []

    def compose(self) -> ComposeResult:
        store: LedgerStore = self.app.store
        customers = [(f"{c['name']} ({c['city'] or 'no city'})", c["id"]) for c in store.list_customers()]
        services = [(f"{s['name']} — {core.format_money(s['price_cents'])} [{s['tax_class']}]", s["id"]) for s in store.list_services()]
        yield Header()
        with VerticalScroll():
            yield Label("Customer:")
            yield Select(customers, id="customer", prompt="Pick a customer")
            yield Label("Job date (YYYY-MM-DD):")
            yield Input(date.today().isoformat(), id="job-date")
            yield Label("Add from menu:")
            with Horizontal():
                yield Select(services, id="service", prompt="Pick a service")
                yield Input("1", id="service-qty")
                yield Button("Add", id="add-service")
            yield Label("Custom line:")
            with Horizontal():
                yield Input("", id="custom-desc", placeholder="Description")
                yield Select([(c, c) for c in core.TAX_CLASSES], id="custom-class", prompt="Class")
                yield Input("0.00", id="custom-amount", placeholder="Amount $")
                yield Input("1", id="custom-qty")
                yield Button("Add custom", id="add-custom")
            yield Label("Lines:")
            yield Static(id="lines", classes="lines")
            yield Static(id="totals", classes="totals")
            with Horizontal():
                yield Button("Save as QUOTE (s)", id="save-quote", variant="warning")
                yield Button("Save as INVOICE (v)", id="save-invoice", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_lines()

    def _selected_customer_id(self) -> int | None:
        sel = self.query_one("#customer", Select)
        return sel.value if isinstance(sel.value, int) else None

    def _refresh_lines(self) -> None:
        store: LedgerStore = self.app.store
        customer_id = self._selected_customer_id()
        rate = store.rate_for_city(store.get_customer(customer_id)["city"]) if customer_id else store.rate_for_city("")
        lines_widget = self.query_one("#lines", Static)
        if not self.lines:
            lines_widget.update("(no lines yet)")
        else:
            rows = [f"  {l.description} [{l.tax_class}] x{l.quantity} — {core.format_money(l.total_cents)}" for l in self.lines]
            lines_widget.update("\n".join(rows))
        totals = core.compute_totals(self.lines, rate)
        self.query_one("#totals", Static).update(
            f"Labor {core.format_money(totals.labor_cents)} | "
            f"Parts {core.format_money(totals.parts_cents)} | "
            f"Travel {core.format_money(totals.travel_cents)} | "
            f"Tax {core.format_money(totals.tax_cents)} | "
            f"TOTAL {core.format_money(totals.grand_total_cents)}"
        )

    @on(Button.Pressed, "#add-service")
    def add_service(self) -> None:
        store: LedgerStore = self.app.store
        sel = self.query_one("#service", Select)
        if not isinstance(sel.value, int):
            return
        service = store.get_service(sel.value)
        qty_raw = self.query_one("#service-qty", Input).value.strip() or "1"
        try:
            qty = int(qty_raw)
        except ValueError:
            return
        if qty <= 0:
            return
        self.lines.append(core.LineItem(service["name"], service["tax_class"], service["price_cents"], qty))
        self._refresh_lines()

    @on(Button.Pressed, "#add-custom")
    def add_custom(self) -> None:
        desc = self.query_one("#custom-desc", Input).value.strip()
        tax_class = self.query_one("#custom-class", Select).value
        amount_raw = self.query_one("#custom-amount", Input).value.strip()
        qty_raw = self.query_one("#custom-qty", Input).value.strip() or "1"
        if not desc or not isinstance(tax_class, str):
            return
        try:
            amount = core.parse_money(amount_raw)
            qty = int(qty_raw)
        except ValueError:
            return
        if qty <= 0:
            return
        line = core.LineItem(desc, tax_class, amount, qty)
        warning = core.fs152_check(desc)
        if warning:
            self.app.notify(warning, severity="warning", timeout=8)
        self.lines.append(line)
        self.query_one("#custom-desc", Input).value = ""
        self._refresh_lines()

    def _save(self, kind: str) -> None:
        store: LedgerStore = self.app.store
        customer_id = self._selected_customer_id()
        if customer_id is None:
            self.app.notify("Pick a customer first.", severity="error")
            return
        if not self.lines:
            self.app.notify("Add at least one line item.", severity="error")
            return
        job_date = self.query_one("#job-date", Input).value.strip() or date.today().isoformat()
        try:
            date.fromisoformat(job_date)
        except ValueError:
            self.app.notify("Date must be YYYY-MM-DD.", severity="error")
            return
        job = store.create_job(kind, customer_id, job_date, self.lines)
        self.app.notify(f"Saved {job['number']}", severity="information")
        self.app.pop_screen()

    def action_save_quote(self) -> None:
        self._save("quote")

    def action_save_invoice(self) -> None:
        self._save("invoice")

    @on(Button.Pressed, "#save-quote")
    def _save_quote_btn(self) -> None:
        self._save("quote")

    @on(Button.Pressed, "#save-invoice")
    def _save_invoice_btn(self) -> None:
        self._save("invoice")

    def action_back(self) -> None:
        self.app.pop_screen()


class MenuScreen(Screen):
    BINDINGS = [
        ("escape", "back", "Back"),
        ("a", "focus_add", "Add service"),
        ("r", "refresh", "Refresh"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll():
            yield DataTable(id="menu-table")
            yield Label("Add/edit service:")
            with Horizontal():
                yield Input("", id="menu-name", placeholder="Name")
                yield Input("0.00", id="menu-price", placeholder="Price $")
                yield Select([(c, c) for c in core.TAX_CLASSES], id="menu-class", prompt="Class")
                yield Input("0", id="menu-minutes", placeholder="Min")
                yield Button("Add", id="menu-add")
                yield Button("Delete selected", id="menu-del")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#menu-table", DataTable)
        table.add_columns("ID", "Name", "Price", "Class", "Min")
        self.refresh_table()

    def refresh_table(self) -> None:
        store: LedgerStore = self.app.store
        table = self.query_one("#menu-table", DataTable)
        table.clear()
        for s in store.list_services():
            table.add_row(str(s["id"]), s["name"], core.format_money(s["price_cents"]), s["tax_class"], str(s["duration_min"]))

    def action_refresh(self) -> None:
        self.refresh_table()

    def action_focus_add(self) -> None:
        self.query_one("#menu-name", Input).focus()

    @on(Button.Pressed, "#menu-add")
    def add_service(self) -> None:
        store: LedgerStore = self.app.store
        name = self.query_one("#menu-name", Input).value.strip()
        price_raw = self.query_one("#menu-price", Input).value.strip()
        tax_class = self.query_one("#menu-class", Select).value
        minutes_raw = self.query_one("#menu-minutes", Input).value.strip() or "0"
        if not name or not isinstance(tax_class, str):
            self.app.notify("Name and tax class are required.", severity="error")
            return
        try:
            price = core.parse_money(price_raw)
            minutes = int(minutes_raw)
        except ValueError:
            self.app.notify("Invalid price or minutes.", severity="error")
            return
        store.add_service(name, price, tax_class, minutes)
        self.query_one("#menu-name", Input).value = ""
        self.refresh_table()

    @on(Button.Pressed, "#menu-del")
    def delete_service(self) -> None:
        store: LedgerStore = self.app.store
        table = self.query_one("#menu-table", DataTable)
        row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
        if row_key.value is None:
            return
        store.remove_service(int(row_key.value))
        self.refresh_table()

    def action_back(self) -> None:
        self.app.pop_screen()


class InvoiceListScreen(Screen):
    BINDINGS = [
        ("escape", "back", "Back"),
        ("v", "view_selected", "View selected"),
        ("r", "refresh", "Refresh"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(id="invoice-table")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#invoice-table", DataTable)
        table.add_columns("Number", "Date", "Status", "Method", "Total")
        self.refresh_table()

    def refresh_table(self) -> None:
        store: LedgerStore = self.app.store
        table = self.query_one("#invoice-table", DataTable)
        table.clear()
        for job in store.list_jobs("invoice"):
            full = store.get_job(job["id"])
            table.add_row(
                job["number"], job["job_date"], job["status"], job["payment_method"] or "-",
                core.format_money(full["totals"].grand_total_cents),
                key=str(job["id"]),
            )

    def action_refresh(self) -> None:
        self.refresh_table()

    def _selected_job_id(self) -> int | None:
        table = self.query_one("#invoice-table", DataTable)
        row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
        if row_key.value is None:
            return None
        return int(row_key.value)

    def action_view_selected(self) -> None:
        job_id = self._selected_job_id()
        if job_id is not None:
            self.app.push_screen(InvoiceViewScreen(job_id))

    @on(DataTable.RowSelected, "#invoice-table")
    def _row_selected(self, event: DataTable.RowSelected) -> None:
        if event.row_key.value is not None:
            self.app.push_screen(InvoiceViewScreen(int(event.row_key.value)))

    def action_back(self) -> None:
        self.app.pop_screen()


class InvoiceViewScreen(Screen):
    BINDINGS = [
        ("escape", "back", "Back"),
        ("e", "export_txt", "Export txt"),
        ("h", "export_html", "Export html"),
        ("p", "mark_paid", "Mark paid"),
    ]

    def __init__(self, job_id: int) -> None:
        super().__init__()
        self.job_id = job_id

    def compose(self) -> ComposeResult:
        yield Header()
        yield VerticalScroll(Static(id="invoice-view"))
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_view()

    def refresh_view(self) -> None:
        store: LedgerStore = self.app.store
        job = store.get_job(self.job_id)
        self.query_one("#invoice-view", Static).update(render.render_txt(job))
        self.title = job["number"]

    def _export(self, fmt: str) -> None:
        store: LedgerStore = self.app.store
        job = store.get_job(self.job_id)
        out_dir = store.path.parent / EXPORT_DIR_NAME
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{job['number']}.{fmt}"
        path.write_text(render.render(job, fmt), encoding="utf-8")
        self.app.notify(f"Exported {fmt} to {path}")

    def action_export_txt(self) -> None:
        self._export("txt")

    def action_export_html(self) -> None:
        self._export("html")

    def action_mark_paid(self) -> None:
        store: LedgerStore = self.app.store
        job = store.get_job(self.job_id)
        if job["status"] == "paid":
            self.app.notify("Already paid.")
            return
        store.mark_paid(self.job_id, "cash")
        self.app.notify(f"Marked {job['number']} paid (cash)")
        self.refresh_view()

    def action_back(self) -> None:
        self.app.pop_screen()


class WrenchLedgerApp(App):
    TITLE = "wrench-ledger"
    CSS = """
    .lines, .totals { padding: 1; }
    .totals { text-style: bold; }
    DataTable { height: 1fr; }
    """

    def __init__(self, store: LedgerStore) -> None:
        super().__init__()
        self.store = store

    def on_mount(self) -> None:
        self.push_screen(DashboardScreen())


def main() -> None:
    with LedgerStore() as store:
        WrenchLedgerApp(store).run()


if __name__ == "__main__":
    main()

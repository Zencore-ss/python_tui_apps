"""Document renderers shared by the CLI and the TUI.

All output keeps labor, parts, and travel as separately stated lines,
per MN DOR Fact Sheet 152. HTML is print-friendly: inline CSS only, no
external assets, no webfonts.
"""

from __future__ import annotations

import csv
import html
import io

from . import core


def _header_lines(job: dict, kind_label: str) -> list[str]:
    customer = job["customer"]
    t = job["totals"]
    lines = [
        kind_label,
        f"Number: {job['number']}",
        f"Date: {job['job_date']}",
        f"Status: {job['status']}",
        f"Customer: {customer['name']}",
    ]
    if customer.get("phone"):
        lines.append(f"Phone: {customer['phone']}")
    address = ", ".join(p for p in (customer.get("address"), customer.get("city")) if p)
    if address:
        lines.append(f"Address: {address}")
    if job.get("payment_method"):
        lines.append(f"Payment method: {job['payment_method']}")
    lines.append("")
    return lines


def _money_rows(job: dict) -> list[tuple[str, str, str]]:
    rows = []
    for line in job["lines"]:
        rows.append(
            (
                line["description"],
                line["tax_class"],
                core.format_money(line["unit_cents"] * line["quantity"]),
            )
        )
    return rows


def _totals_lines(job: dict) -> list[str]:
    t = job["totals"]
    return [
        f"Labor subtotal: {core.format_money(t.labor_cents)}",
        f"Parts subtotal: {core.format_money(t.parts_cents)}",
        f"Travel: {core.format_money(t.travel_cents)}",
        f"Sales tax (parts only): {core.format_money(t.tax_cents)}",
        f"Grand total: {core.format_money(t.grand_total_cents)}",
    ]


def render_txt(job: dict) -> str:
    label = "QUOTE" if job["kind"] == "quote" else "INVOICE"
    out = _header_lines(job, label)
    width = max([len(r[0]) for r in _money_rows(job)] + [10])
    out.append(f"{'Description'.ljust(width)}  {'Class':<7}  Amount")
    out.append("-" * (width + 18))
    for desc, tax_class, amount in _money_rows(job):
        out.append(f"{desc.ljust(width)}  {tax_class:<7}  {amount:>8}")
    out.append("")
    out.extend(_totals_lines(job))
    minutes = sum(l["minutes"] for l in job.get("time_logs", []))
    if minutes:
        out.append(f"Time logged: {minutes} min")
    return "\n".join(out) + "\n"


def render_md(job: dict) -> str:
    label = "QUOTE" if job["kind"] == "quote" else "INVOICE"
    out = [f"# {label} {job['number']}", ""]
    out.extend(f"- {line}" for line in _header_lines(job, label)[1:-1])
    out.append("")
    out.append("| Description | Tax class | Amount |")
    out.append("|---|---|---:|")
    for desc, tax_class, amount in _money_rows(job):
        out.append(f"| {desc} | {tax_class} | {amount} |")
    out.append("")
    for line in _totals_lines(job):
        out.append(f"- **{line}**" if line.startswith("Grand") else f"- {line}")
    return "\n".join(out) + "\n"


def render_csv(job: dict) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    label = "QUOTE" if job["kind"] == "quote" else "INVOICE"
    writer.writerow([label, job["number"], job["job_date"], job["status"]])
    writer.writerow(["customer", job["customer"]["name"], job["customer"].get("city", "")])
    writer.writerow([])
    writer.writerow(["description", "tax_class", "unit_cents", "quantity", "line_total_cents"])
    for line in job["lines"]:
        writer.writerow(
            [
                line["description"],
                line["tax_class"],
                line["unit_cents"],
                line["quantity"],
                line["unit_cents"] * line["quantity"],
            ]
        )
    t = job["totals"]
    writer.writerow([])
    writer.writerow(["labor_cents", t.labor_cents])
    writer.writerow(["parts_cents", t.parts_cents])
    writer.writerow(["travel_cents", t.travel_cents])
    writer.writerow(["tax_cents", t.tax_cents])
    writer.writerow(["grand_total_cents", t.grand_total_cents])
    return buf.getvalue()


_HTML_CSS = """
body { font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       max-width: 42rem; margin: 2rem auto; padding: 0 1rem; color: #1a1a1a; }
h1 { font-size: 1.5rem; letter-spacing: 0.05em; border-bottom: 2px solid #1a1a1a;
     padding-bottom: 0.25rem; }
.meta p { margin: 0.15rem 0; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
th, td { text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid #ccc; }
td.amount, th.amount { text-align: right; }
.totals { margin-top: 1rem; }
.totals p { margin: 0.15rem 0; }
.grand { font-weight: bold; font-size: 1.1rem; }
@media print { body { margin: 0; } }
"""


def render_html(job: dict) -> str:
    label = "QUOTE" if job["kind"] == "quote" else "INVOICE"
    customer = job["customer"]
    t = job["totals"]
    e = html.escape
    meta = [f"<p><strong>Number:</strong> {e(job['number'])}</p>",
            f"<p><strong>Date:</strong> {e(job['job_date'])}</p>",
            f"<p><strong>Status:</strong> {e(job['status'])}</p>",
            f"<p><strong>Customer:</strong> {e(customer['name'])}</p>"]
    if customer.get("phone"):
        meta.append(f"<p><strong>Phone:</strong> {e(customer['phone'])}</p>")
    address = ", ".join(p for p in (customer.get("address"), customer.get("city")) if p)
    if address:
        meta.append(f"<p><strong>Address:</strong> {e(address)}</p>")
    if job.get("payment_method"):
        meta.append(f"<p><strong>Payment method:</strong> {e(job['payment_method'])}</p>")
    rows = "".join(
        f"<tr><td>{e(desc)}</td><td>{e(tax_class)}</td>"
        f"<td class='amount'>{e(amount)}</td></tr>"
        for desc, tax_class, amount in _money_rows(job)
    )
    minutes = sum(l["minutes"] for l in job.get("time_logs", []))
    time_html = f"<p><strong>Time logged:</strong> {minutes} min</p>" if minutes else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{e(label)} {e(job['number'])}</title>
<style>{_HTML_CSS}</style>
</head>
<body>
<h1>{e(label)} {e(job['number'])}</h1>
<div class="meta">
{''.join(meta)}
</div>
<table>
<thead><tr><th>Description</th><th>Tax class</th><th class="amount">Amount</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<div class="totals">
<p>Labor subtotal: {e(core.format_money(t.labor_cents))}</p>
<p>Parts subtotal: {e(core.format_money(t.parts_cents))}</p>
<p>Travel: {e(core.format_money(t.travel_cents))}</p>
<p>Sales tax (parts only): {e(core.format_money(t.tax_cents))}</p>
<p class="grand">Grand total: {e(core.format_money(t.grand_total_cents))}</p>
{time_html}
</div>
</body>
</html>
"""


RENDERERS = {
    "md": render_md,
    "txt": render_txt,
    "csv": render_csv,
    "html": render_html,
}


def render(job: dict, fmt: str) -> str:
    if fmt not in RENDERERS:
        raise ValueError(f"format must be one of {sorted(RENDERERS)}")
    return RENDERERS[fmt](job)

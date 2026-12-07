# wrench-ledger

Offline-first invoicing and billing calculator for a solo mobile bicycle
mechanic in the Twin Cities, Minnesota. CLI plus a Textual TUI over a shared,
pure-Python core. Runs in Termux on Android (Python 3.11+) and on desktop
Linux; no network calls anywhere.

## Install

```sh
pip install ./business            # from the repo root, or:
pip install .                     # from this directory
pip install -e .[test]            # with pytest for the test suite
```

This provides the `wrench-ledger` console entry point. The only runtime
dependency is `textual`; everything else is stdlib (`sqlite3`, `argparse`,
`json`, `csv`, `dataclasses`, `pathlib`, `datetime`).

## Storage

A single SQLite database at `$HOME/.local/share/wrench-ledger/ledger.db`
by default, overridable with the `WRENCH_LEDGER_DB` environment variable.
All financial records live only in this per-user location outside the
repository; the app never writes a database into the repo, and this
directory's `.gitignore` excludes any stray `*.db` files. Schema is
versioned through a `migrations` table. All money is stored as integer
cents; all timestamps are ISO-8601.

## CLI

```sh
wrench-ledger menu list
wrench-ledger menu add "Bell install" 15.00 labor --minutes 15
wrench-ledger menu edit 3 --price 160.00
wrench-ledger menu rm 3

wrench-ledger customer add "Ada Lovelace" --phone 555-0100 \
    --address "12 Lyndale Ave S" --city Minneapolis
wrench-ledger customer list
wrench-ledger customer show 1

wrench-ledger quote new                  # interactive prompts
wrench-ledger quote show Q-1
wrench-ledger quote convert Q-1          # -> INV-YYYY-0001

wrench-ledger invoice show INV-2027-0001
wrench-ledger invoice mark-paid INV-2027-0001 --method square

wrench-ledger time log INV-2027-0001 --minutes 90

wrench-ledger report month 2027-03
wrench-ledger report hourly

wrench-ledger export INV-2027-0001 --format html -o invoice.html
wrench-ledger export Q-1 --format md|txt|csv|html

wrench-ledger tui
```

IDs for `show`/`convert`/`mark-paid`/`time log`/`export` accept either the
numeric row id or the document number (`Q-1`, `INV-2027-0001`).

## TUI

`wrench-ledger tui` opens a keyboard-driven Textual app:

| Screen | Keys |
|---|---|
| Dashboard | `b` new quote/invoice, `m` service menu, `i` invoices, `r` refresh, `q` quit |
| Builder | add lines from the menu or custom, live totals with tax breakdown, `s` save as quote, `v` save as invoice, `esc` back |
| Menu editor | `a` focus add form, `r` refresh, `esc` back |
| Invoice list | `v`/`enter` view selected, `r` refresh, `esc` back |
| Invoice viewer | `e` export txt, `h` export html, `p` mark paid, `esc` back |

TUI exports are written to an `exports/` directory next to the database.

## Minnesota sales tax rules

- Sales tax is computed on `parts` lines only, at the rate for the job's
  city. `labor` and `travel` are never taxable and always render as
  separately stated lines on every invoice and quote.
- Seeded rates: MN state 6.875%, Minneapolis 7.775%, St. Paul 7.875% — each
  annotated "verify current rate with MN DOR". Unknown cities fall back to
  the MN state rate. Rates are editable in the `tax_rates` table.
- If a single line combines parts and labor, the tool prints:
  "Combined parts+labor charges may make the entire invoice taxable under
  MN DOR Fact Sheet 152. Keep them on separate lines."

## Architecture

```
wrench_ledger/
  core.py     pure business logic (tax, totals, hourly, numbering); zero CLI/TUI imports
  store.py    SQLite storage, migrations, seeding, quote->invoice conversion
  render.py   md/txt/csv/html document renderers shared by CLI and TUI
  cli.py      argparse CLI (thin layer)
  tui.py      Textual TUI (thin layer)
tests/        pytest suite (core math, FS152, hourly, numbering, conversion, render)
```

## Tests

```sh
python3 -m pytest        # from this directory, no network, no root needed
```

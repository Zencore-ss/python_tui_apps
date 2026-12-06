import pytest

from wrench_ledger import core, render
from wrench_ledger.store import LedgerStore


@pytest.fixture()
def job(tmp_path):
    store = LedgerStore(tmp_path / "render.db")
    customer = store.add_customer("Ada", "555-0100", "1 Main St", "St. Paul")
    q = store.create_job(
        "quote",
        customer["id"],
        "2027-05-01",
        [
            core.LineItem("Standard tune-up", "labor", 15000),
            core.LineItem("Cassette", "parts", 5000),
            core.LineItem("Service call / travel", "travel", 2500),
        ],
    )
    yield store.get_job(q["id"])
    store.close()


def test_txt_keeps_classes_separate(job):
    out = render.render_txt(job)
    assert out.startswith("QUOTE")
    assert "labor" in out and "parts" in out and "travel" in out
    assert "Sales tax (parts only)" in out
    # St. Paul 7.875% of $50 = $3.9375 -> $3.94
    assert "$3.94" in out
    assert "Grand total: $228.94" in out  # 150 + 50 + 25 + 3.94


def test_md(job):
    out = render.render_md(job)
    assert out.startswith("# QUOTE")
    assert "| Standard tune-up | labor | $150.00 |" in out


def test_csv(job):
    out = render.render_csv(job)
    assert "Standard tune-up,labor,15000,1,15000" in out
    assert "grand_total_cents,22894" in out


def test_html_is_self_contained(job):
    out = render.render_html(job)
    assert "<style>" in out
    assert "http://" not in out and "https://" not in out
    assert "@font-face" not in out
    assert "Grand total: $228.94" in out
    assert "<table>" in out


def test_invalid_format(job):
    with pytest.raises(ValueError):
        render.render(job, "pdf")

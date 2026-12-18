import pytest

from app.ledger import account_status


@pytest.mark.parametrize("c,p,status,bal,recv", [
    (0, 0, "NO_ACTIVITY", 0, 0),
    (600, 0, "PENDING", 600, 600),
    (1000, 400, "PARTIAL", 600, 600),
    (500, 500, "SETTLED", 0, 0),
    (0, 300, "ADVANCE", -300, 0),
])
def test_status(c, p, status, bal, recv):
    r = account_status(c, p)
    assert (r["status"], r["balance"], r["receivable"]) == (status, bal, recv)


def test_advance_absorbs_new_job():
    # B = -300, new job 200 -> -100 (still advance); new job 500 -> 200 partial
    assert account_status(0 + 200, 300)["balance"] == -100
    r = account_status(500, 300)
    assert r["balance"] == 200 and r["status"] == "PARTIAL"

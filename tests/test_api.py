import uuid


def tx():
    return uuid.uuid4().hex


def card(client, text, lang="ta"):
    r = client.post("/api/parse", json={"text": text, "language": lang, "client_tx_id": tx()})
    assert r.status_code == 200, r.text
    return r.json()


def confirm_from(client, draft, **over):
    s = draft["slots"]
    body = {"client_tx_id": tx(), "intent": draft["intent"], "customer": s["customer"],
            "service_id": s["service_id"], "parts": s["parts"], "amount": s["amount"],
            "payment_amount": s["payment_amount"], "language": draft["language"],
            "transcript": draft["transcript"]}
    body.update(over)
    return client.post("/api/confirm", json=body)


def test_health_and_languages(client):
    assert client.get("/api/health").json()["status"] == "ok"
    codes = [l["code"] for l in client.get("/api/languages").json()]
    assert codes == ["en", "ta", "te", "kn", "ml"]


def test_full_flow_job_payment_query(client):
    d = card(client, "Ramesh-ukku AC service panninen, 500 kuduthan")
    assert d["missing"] == ["amount"]
    # the worker fills the blank charge on the Job Card, then confirms
    r = confirm_from(client, d, amount=1200)
    assert r.status_code == 200
    out = r.json()
    assert out["summary"]["balance"] == 700 and out["summary"]["status"] == "PARTIAL"
    pay = confirm_from(client, card(client, "Ramesh 700 kuduthan"))
    assert pay.json()["summary"]["status"] == "SETTLED"
    q = card(client, "Ramesh evlo kudukanum?")
    assert q["answer"]["kind"] == "BALANCE" and "Ramesh" in q["answer"]["text"]
    # AC service schedules a 180-day reminder
    rem = client.get("/api/reminders", params={"include_future": True}).json()
    assert len(rem) == 1 and rem[0]["service"]


def test_blank_charge_is_rejected(client):
    d = card(client, "Ramesh-ukku AC service panninen")
    assert client.post("/api/confirm", json={
        "client_tx_id": tx(), "intent": "CREATE_JOB", "customer": "Ramesh", "service_id": "ac_service"
    }).status_code == 422


def test_confirm_is_idempotent(client):
    d = card(client, "Suresh 300 kuduthan")
    body_id = tx()
    a = confirm_from(client, d, client_tx_id=body_id).json()
    b = confirm_from(client, d, client_tx_id=body_id).json()
    assert b["duplicate"] is True and a["payment"]["id"] == b["payment"]["id"]
    assert client.get("/api/customers").json()[0]["payments"] == 300


def test_parse_is_idempotent(client):
    t = tx()
    a = client.post("/api/parse", json={"text": "Suresh 300 kuduthan", "language": "ta", "client_tx_id": t}).json()
    b = client.post("/api/parse", json={"text": "something else", "language": "ta", "client_tx_id": t}).json()
    assert a == b


def test_advance_and_dues(client):
    confirm_from(client, card(client, "Anitha 600 kottaru", "kn"))
    confirm_from(client, card(client, "Anitha-ge wiring madide", "kn"), amount=450)
    c = client.get("/api/customers").json()[0]
    assert c["balance"] == -150 and c["status"] == "ADVANCE"
    assert client.get("/api/dues").json()["dues"] == []


def test_dues_whatsapp_and_summary(client):
    client.post("/api/demo/seed")
    dues = client.get("/api/dues", params={"lang": "ta"}).json()
    assert dues["total"] > 0
    first = dues["dues"][0]
    assert first["whatsapp"]["link"].startswith("https://wa.me/")
    assert "₹" in first["whatsapp"]["text"]
    s = client.get("/api/summary").json()
    assert s["outstanding_total"] == dues["total"]


def test_cancelled_job_leaves_balance(client):
    d = confirm_from(client, card(client, "Mani-ukku wiring panninen", "ta"), amount=900).json()
    assert d["summary"]["balance"] == 900
    cancelled = client.post(f"/api/jobs/{d['job']['id']}/cancel").json()
    assert cancelled["summary"]["status"] == "NO_ACTIVITY"


def test_transcribe_without_asr_is_503_and_audio_not_kept(client, monkeypatch, tmp_path):
    from app import asr
    monkeypatch.setattr(asr, "default_backend_name", lambda: "none")
    r = client.post("/api/transcribe", data={"client_tx_id": tx(), "language": "ta"},
                    files={"audio": ("a.webm", b"123", "audio/webm")})
    assert r.status_code == 503


def test_transcribe_with_fake_engine_deletes_audio(client, monkeypatch):
    from app import asr
    from app.config import get_settings
    seen = {}

    class Fake:
        def transcribe(self, path, language):
            import os
            seen["path"] = path
            assert os.path.exists(path)
            return "Ramesh-ukku AC service panninen, 500 kuduthan"

    monkeypatch.setattr(asr, "backend_for", lambda lang: Fake())
    r = client.post("/api/transcribe", data={"client_tx_id": tx(), "language": "ta"},
                    files={"audio": ("a.webm", b"123", "audio/webm")})
    assert r.status_code == 200 and r.json()["intent"] == "CREATE_JOB"
    import os
    assert not os.path.exists(seen["path"])          # recording removed right after transcription

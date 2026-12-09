from .conftest import grey_image, note_image


def upload(client, url, data, **form):
    return client.post(url, files={"file": ("n.jpg", data, "image/jpeg")}, data=form)


def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["storage"] == "MemoryRepository"


def test_index_page(client):
    r = client.get("/")
    assert r.status_code == 200 and "VisionPay" in r.text


def test_cash_counting_session(client, fake_ocr):
    fake_ocr.set_lines("BANGLADESH BANK", "100", "একশত টাকা", "100", height=40)
    r = upload(client, "/api/cash/scan", note_image()).json()
    assert r["recognised"] and r["denomination"] == 100
    sid = r["session"]["id"]
    assert "একশো টাকার নোট" in r["speech"]

    fake_ocr.set_lines("৫০০", "500", "পাঁচশত টাকা", height=40)
    r = upload(client, "/api/cash/scan", note_image((120, 60, 160)), session_id=sid).json()
    assert r["denomination"] == 500
    assert r["session"]["total"] == 600 and r["session"]["count"] == 2
    assert r["session"]["breakdown"] == {"500": 1, "100": 1}
    assert "মোট ছয়শো টাকা" in r["speech"]

    r = client.post(f"/api/cash/sessions/{sid}/undo").json()
    assert r["session"]["total"] == 100


def test_cash_unrecognised(client, fake_ocr):
    fake_ocr.set_lines("hello")
    r = upload(client, "/api/cash/scan", grey_image()).json()
    assert r["recognised"] is False and r["session"]["total"] == 0


def test_verify_genuine_vs_copy(client, fake_ocr):
    fake_ocr.set_lines("BANGLADESH BANK", "GOVERNOR", "কখ 1234567", "100", height=30)
    good = upload(client, "/api/cash/verify", note_image()).json()
    assert good["verdict"] == "likely_genuine", good

    fake_ocr.set_lines("100")
    bad = upload(client, "/api/cash/verify", note_image((150, 150, 160), sharp=False)).json()
    assert bad["verdict"] == "likely_fake", bad
    assert "জাল" in bad["speech"]


def test_mobile_scan(client, fake_ocr):
    fake_ocr.set_lines("Rahim Store", "Mobile: 01712-345678", "bKash ০১৯১২৩৪৫৬৭৮")
    r = upload(client, "/api/scan/mobile", grey_image()).json()
    assert [n["number"] for n in r["numbers"]] == ["01712345678", "01912345678"]
    assert r["speech"].startswith("দুইটি নম্বর")


def test_document_scan_receipt(client, fake_ocr):
    fake_ocr.set_lines("Nagad", "Cash Out", "Amount: 2,000", "TrxID: 7A9KX2M4P1")
    r = upload(client, "/api/scan/document", grey_image()).json()
    assert r["fields"]["provider"] == "Nagad" and r["fields"]["amount"] == 2000
    assert "দুই হাজার টাকা" in r["speech"]


def test_history_records_scans(client, fake_ocr):
    fake_ocr.set_lines("01812345678")
    upload(client, "/api/scan/mobile", grey_image())
    kinds = [h["kind"] for h in client.get("/api/history").json()]
    assert "mobile" in kinds


def test_rejects_non_image(client):
    r = client.post("/api/scan/mobile", files={"file": ("x.txt", b"not an image", "text/plain")})
    assert r.status_code == 400

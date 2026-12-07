import io
from fastapi.testclient import TestClient
from app.main import app
from app.sample_policy import build

client = TestClient(app)

def test_health_and_policies():
    assert client.get("/health").json()["ok"] is True
    assert any(p["id"] == "sample-shield" for p in client.get("/api/policies").json())

def test_ask_endpoint():
    r = client.post("/api/ask", json={"policy_id": "sample-shield", "question": "Is maternity covered?"})
    assert r.status_code == 200 and r.json()["status"] == "answered" and r.json()["citations"]

def test_unknown_policy_404():
    assert client.post("/api/ask", json={"policy_id": "nope", "question": "Is maternity covered?"}).status_code == 404

def test_validation_rejects_empty_and_long():
    assert client.post("/api/ask", json={"policy_id": "sample-shield", "question": "hi"}).status_code == 422
    assert client.post("/api/ask", json={"policy_id": "sample-shield", "question": "x" * 600}).status_code == 422

def test_upload_rejects_non_pdf():
    r = client.post("/api/policies/upload", files={"file": ("a.pdf", io.BytesIO(b"hello"), "application/pdf")})
    assert r.status_code == 400

def test_upload_and_query_a_pdf(tmp_path):
    pdf = tmp_path / "p.pdf"; build(pdf)
    r = client.post("/api/policies/upload", files={"file": ("My Policy.pdf", pdf.read_bytes(), "application/pdf")})
    assert r.status_code == 200
    pid = r.json()["id"]
    a = client.post("/api/ask", json={"policy_id": pid, "question": "What is the free-look period?"}).json()
    assert a["status"] == "answered" and "15 days" in a["answer"]

def test_stats_and_index():
    assert client.get("/api/stats").json()["total"] >= 1
    assert "CareCover" in client.get("/").text

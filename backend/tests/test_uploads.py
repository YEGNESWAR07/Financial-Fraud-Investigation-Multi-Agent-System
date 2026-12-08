"""File upload API tests for the Cases and Knowledge pages."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

from app.models.models import Alert, Customer, FraudCase, Transaction, UploadHistory

pytestmark = pytest.mark.integration


@pytest.fixture
def client(shared_client, loaded_db):
    return shared_client


@pytest.fixture(autouse=True)
def cleanup_uploaded_case(loaded_db):
    """Keep the isolated test database free of upload fixtures between tests."""
    yield
    uploaded_cases = loaded_db.query(FraudCase).filter(FraudCase.case_number.like("CASE-9%")).all()
    for case in uploaded_cases:
        loaded_db.delete(case)
    loaded_db.query(UploadHistory).delete()
    loaded_db.commit()

CASES_CSV = (
    "case_id,title,description,priority\n"
    "CASE-900,Uploaded review case,Created from upload validation.,MEDIUM\n"
)
CUSTOMERS_CSV = (
    "customer_id,name,risk_rating,account_open_date,country,customer_type,"
    "pep_status,sanctions_flag,occupation,annual_income,account_number,branch,cases\n"
    "CUST-900,Uploaded Customer,HIGH,2026-11-01,US,Individual,0,0,Analyst,"
    "50000,ACC-90000,North Branch,CASE-900\n"
)
ALERTS_CSV = (
    "alert_id,case_id,alert_type,severity,trigger_reason,source_system,"
    "alert_timestamp,customer_ids\n"
    "ALT-900,CASE-900,Upload Pattern,HIGH,Uploaded validation alert,CSV Upload,"
    "2026-11-02 09:00:00,CUST-900\n"
)
TRANSACTIONS_CSV = (
    "transaction_id,case_id,customer_id,transaction_date,amount,currency,"
    "transaction_type,channel,counterparty,counterparty_country,description,is_suspicious\n"
    "TXN-90001,CASE-900,CUST-900,2026-11-02 10:00:00,9500,USD,Cash Deposit,"
    "Branch,Self,US,Uploaded transaction,1\n"
)


def csv_file(name: str, content: str):
    return ("files", (name, content.encode("ascii"), "text/csv"))


@pytest.fixture
def case_upload_dirs(monkeypatch, tmp_path):
    upload_dir = tmp_path / "case_uploads"
    upload_dir.mkdir()
    monkeypatch.setattr("app.services.data_upload.UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr("app.services.upload_history.CASES_UPLOAD_ROOT", str(upload_dir))
    return upload_dir


def cases_csv(case_id: str, title: str = "Uploaded case") -> str:
    return (
        "case_id,title,description,priority\n"
        f"{case_id},{title},Created from upload validation.,MEDIUM\n"
    )


def customers_csv(customer_id: str, case_ids: str) -> str:
    return (
        "customer_id,name,risk_rating,account_open_date,country,customer_type,"
        "pep_status,sanctions_flag,occupation,annual_income,account_number,branch,cases\n"
        f"{customer_id},Uploaded Customer,HIGH,2026-11-01,US,Individual,0,0,Analyst,"
        f"50000,ACC-{customer_id},North Branch,{case_ids}\n"
    )


def alerts_csv(alert_id: str, case_id: str, severity: str = "HIGH") -> str:
    return (
        "alert_id,case_id,alert_type,severity,trigger_reason,source_system,"
        "alert_timestamp,customer_ids\n"
        f"{alert_id},{case_id},Upload Pattern,{severity},Uploaded validation alert,CSV Upload,"
        "2026-11-02 09:00:00,CUST-900\n"
    )


def transactions_csv(transaction_id: str, case_id: str, customer_id: str) -> str:
    return (
        "transaction_id,case_id,customer_id,transaction_date,amount,currency,"
        "transaction_type,channel,counterparty,counterparty_country,description,is_suspicious\n"
        f"{transaction_id},{case_id},{customer_id},2026-11-02 10:00:00,9500,USD,Cash Deposit,"
        "Branch,Self,US,Uploaded transaction,1\n"
    )


def sample_pdf() -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "Approved upload policy text for validation.")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_csv_upload_upserts_records_and_refreshes_inventory(client, monkeypatch, tmp_path):
    upload_dir = tmp_path / "case_uploads"
    upload_dir.mkdir()
    monkeypatch.setattr("app.services.data_upload.UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr("app.services.upload_history.CASES_UPLOAD_ROOT", str(upload_dir))

    response = client.post(
        "/api/data/upload",
        files=[
            csv_file("cases.csv", CASES_CSV),
            csv_file("customers.csv", CUSTOMERS_CSV),
            csv_file("alerts.csv", ALERTS_CSV),
            csv_file("transactions.csv", TRANSACTIONS_CSV),
        ],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "OK"
    assert [item["dataset"] for item in data["files"]] == [
        "cases", "customers", "alerts", "transactions"
    ]
    assert data["inserted"] == 4
    assert data["cases"] == 6
    assert data["customers"] == 51
    assert data["transactions"] == 407
    assert data["alerts"] == 6

    detail = client.get("/api/cases/CASE-900").json()
    assert detail["title"] == "Uploaded review case"
    assert len(detail["transactions"]) == 1
    assert detail["transactions"][0]["transaction_id"] == "TXN-90001"

    history = client.get("/api/uploads/history").json()
    assert len(history) == 4
    assert all(item["category"] == "CASES" for item in history)
    assert all(item["file_exists"] for item in history)

    file_target = next(item for item in history if item["filename"] == "transactions.csv")
    file_delete = client.delete(f"/api/uploads/history/{file_target['id']}/file")
    assert file_delete.status_code == 200
    assert not Path(file_target["stored_path"]).exists()
    remaining = client.get("/api/uploads/history").json()
    assert len(remaining) == 3
    assert all(item["id"] != file_target["id"] for item in remaining)
    assert all(Path(item["stored_path"]).exists() for item in remaining)

    updated = client.post(
        "/api/data/upload",
        files=[csv_file("cases.csv", CASES_CSV.replace("review case", "updated case"))],
    )
    assert updated.status_code == 200
    assert updated.json()["updated"] == 1
    assert updated.json()["cases"] == 6
    assert client.get("/api/cases/CASE-900").json()["title"] == "Uploaded updated case"


def test_csv_upload_rejects_unsupported_formats(client):
    bad_extension = client.post(
        "/api/data/upload",
        files=[("files", ("invalid.txt", b"case_id\nCASE-901\n", "text/plain"))],
    )
    assert bad_extension.status_code == 400
    assert ".csv" in bad_extension.json()["detail"]

    bad_headers = client.post(
        "/api/data/upload", files=[csv_file("invalid.csv", "foo,bar\n1,2\n")]
    )
    assert bad_headers.status_code == 400
    assert "supported format" in bad_headers.json()["detail"]

    non_ascii = CASES_CSV.replace("review case", "review case e")
    non_ascii_bytes = non_ascii.encode("ascii") + b"x\xe9\n"
    response = client.post(
        "/api/data/upload",
        files=[("files", ("cases.csv", non_ascii_bytes, "text/csv"))],
    )
    assert response.status_code == 400
    assert "ASCII" in response.json()["detail"]


def test_pdf_upload_validates_saves_and_rebuilds_index(client, monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.knowledge_upload.KNOWLEDGE_PACK_DIR", str(tmp_path))
    monkeypatch.setattr("app.api.knowledge.KNOWLEDGE_PACK_DIR", str(tmp_path))
    monkeypatch.setattr("app.services.upload_history.KNOWLEDGE_UPLOAD_ROOT", str(tmp_path))
    monkeypatch.setattr("app.api.uploads.KNOWLEDGE_PACK_DIR", str(tmp_path))
    monkeypatch.setattr(
        "app.api.knowledge.ingest_knowledge_pack",
        lambda force=False: {"status": "indexed", "vectors_indexed": 42},
    )
    monkeypatch.setattr(
        "app.api.uploads.ingest_knowledge_pack",
        lambda force=False: {"status": "indexed", "vectors_indexed": 42},
    )
    monkeypatch.setattr(
        "app.api.uploads.clear_knowledge_index",
        lambda: {"status": "cleared", "vector_count": 0},
    )

    payload = sample_pdf()
    response = client.post(
        "/api/knowledge/upload",
        files=[("files", ("UPLOAD_POLICY.pdf", payload, "application/pdf"))],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["vector_count"] == 42
    assert data["files"][0]["filename"] == "UPLOAD_POLICY.pdf"
    assert data["files"][0]["pages"] == 1
    assert (tmp_path / "UPLOAD_POLICY.pdf").exists()

    duplicate = client.post(
        "/api/knowledge/upload",
        files=[("files", ("UPLOAD_POLICY.pdf", payload, "application/pdf"))],
    )
    assert duplicate.status_code == 400
    assert "already exist" in duplicate.json()["detail"]

    replaced = client.post(
        "/api/knowledge/upload",
        files=[("files", ("UPLOAD_POLICY.pdf", payload, "application/pdf"))],
        data={"replace": "true"},
    )
    assert replaced.status_code == 200
    assert replaced.json()["vector_count"] == 42

    invalid = client.post(
        "/api/knowledge/upload",
        files=[("files", ("invalid.txt", b"not a pdf", "text/plain"))],
    )
    assert invalid.status_code == 400
    assert ".pdf" in invalid.json()["detail"]

    history = client.get("/api/uploads/history").json()
    assert len(history) == 2
    assert all(item["category"] == "KNOWLEDGE" for item in history)
    assert all(item["pages_count"] == 1 for item in history)

    deleted = client.delete(f"/api/uploads/history/{history[0]['id']}/file")
    assert deleted.status_code == 200
    assert not (tmp_path / "UPLOAD_POLICY.pdf").exists()
    assert len(client.get("/api/uploads/history").json()) == 1


def test_csv_upload_rejects_cross_case_id_reuse(client, loaded_db, case_upload_dirs):
    first = client.post(
        "/api/data/upload",
        files=[
            csv_file("cases.csv", cases_csv("CASE-910")),
            csv_file("customers.csv", customers_csv("CUST-910", "CASE-910")),
            csv_file("alerts.csv", alerts_csv("ALT-910", "CASE-910")),
            csv_file("transactions.csv", transactions_csv("TXN-91001", "CASE-910", "CUST-910")),
        ],
    )
    assert first.status_code == 200
    assert first.json()["inserted"] == 4

    alert_conflict = client.post(
        "/api/data/upload",
        files=[
            csv_file("cases.csv", cases_csv("CASE-911")),
            csv_file("customers.csv", customers_csv("CUST-911", "CASE-911")),
            csv_file("alerts.csv", alerts_csv("ALT-910", "CASE-911")),
        ],
    )
    assert alert_conflict.status_code == 400
    assert "cannot be reused" in alert_conflict.json()["detail"]
    assert loaded_db.query(Alert).filter_by(alert_id="ALT-910").one().fraud_case.case_number == (
        "CASE-910"
    )

    transaction_conflict = client.post(
        "/api/data/upload",
        files=[
            csv_file("cases.csv", cases_csv("CASE-912")),
            csv_file("customers.csv", customers_csv("CUST-912", "CASE-912")),
            csv_file(
                "transactions.csv",
                transactions_csv("TXN-91001", "CASE-912", "CUST-912"),
            ),
        ],
    )
    assert transaction_conflict.status_code == 400
    assert "cannot be reused" in transaction_conflict.json()["detail"]
    assert loaded_db.query(Transaction).filter_by(transaction_id="TXN-91001").count() == 1
    assert loaded_db.query(FraudCase).filter_by(case_number="CASE-912").count() == 0


def test_csv_upload_rejects_invalid_alert_severity(client, case_upload_dirs):
    response = client.post(
        "/api/data/upload",
        files=[csv_file("alerts.csv", alerts_csv("ALT-920", "CASE-920", "URGENT"))],
    )
    assert response.status_code == 400
    assert "severity" in response.json()["detail"]


def test_csv_upload_requires_existing_customer_for_transactions(client, loaded_db, case_upload_dirs):
    response = client.post(
        "/api/data/upload",
        files=[
            csv_file(
                "transactions.csv",
                transactions_csv("TXN-93001", "CASE-930", "CUST-UNKNOWN"),
            )
        ],
    )
    assert response.status_code == 400
    assert "does not exist" in response.json()["detail"]
    assert loaded_db.query(Customer).filter_by(customer_id="CUST-UNKNOWN").count() == 0


def test_csv_upload_is_idempotent_for_unchanged_rows(client, case_upload_dirs):
    files = [
        csv_file("cases.csv", cases_csv("CASE-940")),
        csv_file("customers.csv", customers_csv("CUST-940", "CASE-940")),
        csv_file("alerts.csv", alerts_csv("ALT-940", "CASE-940")),
        csv_file("transactions.csv", transactions_csv("TXN-94001", "CASE-940", "CUST-940")),
    ]

    first = client.post("/api/data/upload", files=files)
    assert first.status_code == 200
    assert first.json()["inserted"] == 4
    assert first.json()["updated"] == 0
    assert first.json()["skipped"] == 0
    inventory = {
        key: first.json()[key] for key in ("cases", "customers", "alerts", "transactions")
    }

    second = client.post("/api/data/upload", files=files)
    assert second.status_code == 200
    data = second.json()
    assert data["inserted"] == 0
    assert data["updated"] == 0
    assert data["skipped"] == 4
    for key, value in inventory.items():
        assert data[key] == value

    changed = client.post(
        "/api/data/upload",
        files=[csv_file("cases.csv", cases_csv("CASE-940", "Uploaded case changed"))],
    )
    assert changed.status_code == 200
    assert changed.json()["updated"] == 1
    assert changed.json()["skipped"] == 0

import io
import os
import sys
import shutil
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.seed import seed_initial_data  # noqa: E402


TEST_DEMO_PW = "TestFixturePass!2026"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    work_dir = tmp_path_factory.mktemp("v3_run")
    db_file = work_dir / "test_v3_grc.db"
    storage_dir = work_dir / "storage"
    prev_storage = os.environ.get("GRC_STORAGE_DIR")
    os.environ["GRC_STORAGE_DIR"] = str(storage_dir)

    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    db = TestSessionLocal()
    seed_initial_data(db, demo_password=TEST_DEMO_PW)
    db.close()

    def override_get_db():
        s = TestSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    if prev_storage is None:
        os.environ.pop("GRC_STORAGE_DIR", None)
    else:
        os.environ["GRC_STORAGE_DIR"] = prev_storage
    shutil.rmtree(work_dir, ignore_errors=True)


def login_as(client, email, password=TEST_DEMO_PW):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def test_g09_nonconformity_requires_root_cause_and_verification(client):
    aud_token = login_as(client, "auditor@acme-grc.demo")["access_token"]
    owner_token = login_as(client, "owner@acme-grc.demo")["access_token"]
    aud_headers = {"Authorization": f"Bearer {aud_token}"}
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    # Raise a new nonconformity
    nc_res = client.post(
        "/api/audits/nonconformities",
        json={
            "title": "Missing DB log retention audit",
            "severity": "major",
            "clause_or_control_code": "A.8.15",
            "description": "Audit logs on staging RDS retained for 14 days instead of 90 days.",
            "due_date": str(date.today() + timedelta(days=7)),
        },
        headers=aud_headers,
    )
    assert nc_res.status_code == 201, nc_res.text
    nc = nc_res.json()

    # Attempt one-click close without root cause / corrective action -> MUST FAIL (422)
    close_fail1 = client.patch(
        f"/api/audits/nonconformities/{nc['id']}",
        json={"status": "closed"},
        headers=aud_headers,
    )
    assert close_fail1.status_code == 422

    # Add corrective action with root cause
    ca_res = client.post(
        f"/api/audits/nonconformities/{nc['id']}/actions",
        json={
            "title": "Set RDS log retention parameter group to 90 days",
            "action_plan": "Update Terraform module and verify in AWS console.",
            "root_cause_notes": "Default Terraform template omitted log_retention_days.",
            "due_date": str(date.today() + timedelta(days=5)),
        },
        headers=owner_headers,
    )
    assert ca_res.status_code == 201, ca_res.text
    ca = ca_res.json()

    # Attempt closing NC before CA effectiveness verification -> MUST FAIL (422)
    close_fail2 = client.patch(
        f"/api/audits/nonconformities/{nc['id']}",
        json={"status": "closed"},
        headers=aud_headers,
    )
    assert close_fail2.status_code == 422

    # Verify effectiveness as Auditor
    verify_res = client.patch(
        f"/api/audits/actions/{ca['id']}",
        json={
            "status": "verified_closed",
            "effectiveness_verified": True,
            "effectiveness_check_notes": "Verified Terraform state and 90-day RDS retention setting.",
        },
        headers=aud_headers,
    )
    assert verify_res.status_code == 200, verify_res.text
    assert verify_res.json()["effectiveness_verified"] is True

    # Now closing NC succeeds
    close_ok = client.patch(
        f"/api/audits/nonconformities/{nc['id']}",
        json={"status": "closed"},
        headers=aud_headers,
    )
    assert close_ok.status_code == 200, close_ok.text
    assert close_ok.json()["status"] == "closed"


def test_g10_dashboard_is_live(client):
    comp_token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {comp_token}"}

    dash1 = client.get("/api/dashboard", headers=headers).json()
    before_pct = dash1["readiness_pct"]

    # Change a not_yet_assessed item to compliant
    items = client.get("/api/checklist?status=not_yet_assessed", headers=headers).json()["items"]
    assert len(items) > 0
    target = items[0]

    upd = client.patch(
        f"/api/checklist/{target['assessment_id']}",
        json={"status": "compliant", "implementation_notes": "Implemented and verified."},
        headers=headers,
    )
    assert upd.status_code == 200

    dash2 = client.get("/api/dashboard", headers=headers).json()
    after_pct = dash2["readiness_pct"]
    assert after_pct > before_pct


def test_g11_overdue_tracking(client):
    aud_token = login_as(client, "auditor@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {aud_token}"}

    past_due = str(date.today() - timedelta(days=5))
    nc = client.post(
        "/api/audits/nonconformities",
        json={
            "title": "Overdue Access Review Finding",
            "severity": "minor",
            "clause_or_control_code": "A.5.18",
            "description": "Q3 access review missed 2 service accounts.",
            "due_date": past_due,
        },
        headers=headers,
    ).json()
    assert nc["is_overdue"] is True

    dash = client.get("/api/dashboard", headers=headers).json()
    assert dash["overdue_count"] >= 1
    assert any(item["title"].endswith("Overdue Access Review Finding") for item in dash["overdue_items"])


def test_g12_reports_export_pdf_and_xlsx(client):
    token = login_as(client, "management@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    for rtype in ["gap_assessment", "soa", "risk_register", "evidence_index", "audit_report", "management_review"]:
        pdf_res = client.get(f"/api/reports/export?report_type={rtype}&format=pdf", headers=headers)
        assert pdf_res.status_code == 200, f"PDF failed for {rtype}"
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content[:4] == b"%PDF"
        assert len(pdf_res.content) > 1000

        xlsx_res = client.get(f"/api/reports/export?report_type={rtype}&format=xlsx", headers=headers)
        assert xlsx_res.status_code == 200, f"XLSX failed for {rtype}"
        wb = load_workbook(io.BytesIO(xlsx_res.content))
        ws = wb.active
        assert ws.max_row >= 6
        # Verify non-certification disclaimer is inside the exported Excel file
        disclaimer_cell = ws["A3"].value or ""
        assert "NOT constitute formal ISO/IEC 27001 certification" in disclaimer_cell

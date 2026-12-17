import io
import os
import sys
import shutil
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.models import EvidenceVersion, User  # noqa: E402
from app.seed import seed_initial_data  # noqa: E402


TEST_DEMO_PW = "TestFixturePass!2026"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    work_dir = tmp_path_factory.mktemp("v4_run")
    db_file = work_dir / "test_v4_grc.db"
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
        c._test_session_local = TestSessionLocal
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


def test_g13_server_side_permissions_management_readonly(client):
    mgmt_token = login_as(client, "management@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {mgmt_token}"}

    # Management can read dashboard & checklist
    assert client.get("/api/dashboard", headers=headers).status_code == 200
    items = client.get("/api/checklist", headers=headers).json()["items"]
    first_id = items[0]["assessment_id"]

    # Management CANNOT edit via API across any module (403 Forbidden)
    assert client.patch(f"/api/checklist/{first_id}", json={"status": "compliant"}, headers=headers).status_code == 403
    assert client.put(
        "/api/organization",
        json={"name": "Hijack", "scope_statement": "Unauthorized"},
        headers=headers,
    ).status_code == 403
    assert client.post(
        "/api/risks",
        json={
            "title": "Illegal Risk",
            "asset": "DB",
            "threat": "T",
            "vulnerability": "V",
            "likelihood": 3,
            "impact": 3,
        },
        headers=headers,
    ).status_code == 403
    assert client.patch(
        f"/api/soa/{first_id}",
        json={"applicability": "applicable", "status": "compliant", "rationale": "x"},
        headers=headers,
    ).status_code == 403
    assert client.post(
        "/api/policies",
        json={"title": "Test Policy", "category": "Access Control", "summary": "Test"},
        headers=headers,
    ).status_code == 403
    assert client.post(
        "/api/auth/users",
        json={"email": "x@y.com", "full_name": "Test User", "role": "administrator", "password": "Password123"},
        headers=headers,
    ).status_code == 403


def test_g14_audit_log_records_who_what_when(client):
    comp_token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {comp_token}"}

    risks = client.get("/api/risks", headers=headers).json()["items"]
    r = risks[0]
    old_decision = r["treatment_decision"]
    new_decision = "transfer" if old_decision != "transfer" else "mitigate"

    upd = client.patch(
        f"/api/risks/{r['id']}",
        json={"treatment_decision": new_decision},
        headers=headers,
    )
    assert upd.status_code == 200

    logs = client.get("/api/audit-logs?entity_type=risk", headers=headers).json()
    matching = [l for l in logs if l["entity_id"] == r["risk_code"] and l["action"] == "update_risk"]
    assert len(matching) >= 1
    latest = matching[0]
    assert latest["actor_email"] == "compliance@acme-grc.demo"
    assert latest["created_at"] is not None
    assert latest["old_value"]["treatment_decision"] == old_decision
    assert latest["new_value"]["treatment_decision"] == new_decision


def test_g15_tenant_isolation(client):
    # Create/fetch record in Org 1 (Acme), then attempt to open it by ID as Org 2 (Northstar)
    acme_token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    north_token = login_as(client, "admin@northstar-grc.demo")["access_token"]
    acme_headers = {"Authorization": f"Bearer {acme_token}"}
    north_headers = {"Authorization": f"Bearer {north_token}"}

    acme_risks = client.get("/api/risks", headers=acme_headers).json()["items"]
    acme_risk_id = acme_risks[0]["id"]
    acme_items = client.get("/api/checklist", headers=acme_headers).json()["items"]
    acme_assessment_id = acme_items[0]["assessment_id"]
    acme_policies = client.get("/api/policies", headers=acme_headers).json()
    acme_policy_id = acme_policies[0]["id"]

    # Northstar user attempts to read/edit Acme records by ID -> 403 Access Denied
    assert client.get(f"/api/risks/{acme_risk_id}", headers=north_headers).status_code == 403
    assert client.patch(f"/api/risks/{acme_risk_id}", json={"status": "closed"}, headers=north_headers).status_code == 403
    assert client.get(f"/api/checklist/{acme_assessment_id}", headers=north_headers).status_code == 403
    assert client.get(f"/api/policies/{acme_policy_id}", headers=north_headers).status_code == 403


def test_g16_no_certification_claim_and_security_controls(client):
    token = login_as(client, "admin@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    dash = client.get("/api/dashboard", headers=headers).json()
    disclaimer = dash["disclaimer"].lower()
    assert "readiness" in disclaimer
    assert "does not constitute formal iso/iec 27001 certification" in disclaimer
    assert "fully compliant" not in disclaimer

    # Verify passwords stored hashed with bcrypt, never plaintext
    db = client._test_session_local()
    users = db.query(User).all()
    for u in users:
        assert u.password_hash.startswith("$2")
        assert u.password_hash != TEST_DEMO_PW

    # Verify encrypted evidence storage on disk does not contain plaintext bytes
    owner_token = login_as(client, "owner@acme-grc.demo")["access_token"]
    secret_bytes = b"TOP-SECRET-INTERNAL-CONTROL-PROOF-XYZ"
    ev_res = client.post(
        "/api/evidence",
        data={"title": "Encrypted Storage Test", "description": "Check disk ciphertext"},
        files={"file": ("secret_proof.txt", secret_bytes, "text/plain")},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert ev_res.status_code == 201
    ev_id = ev_res.json()["id"]
    ver = db.query(EvidenceVersion).filter(EvidenceVersion.evidence_id == ev_id).first()
    assert ver.is_encrypted is True
    on_disk = open(os.path.join(os.environ["GRC_STORAGE_DIR"], f"org_{users[0].organization_id}", ver.stored_filename), "rb").read()
    assert secret_bytes not in on_disk
    db.close()

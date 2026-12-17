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
from app.seed import seed_initial_data  # noqa: E402


TEST_DEMO_PW = "TestFixturePass!2026"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    work_dir = tmp_path_factory.mktemp("v2_run")
    db_file = work_dir / "test_v2_grc.db"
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


def test_g05_evidence_versions_preserved(client):
    token = login_as(client, "owner@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Find control A.8.5
    controls = client.get("/api/checklist?item_type=control&search=A.8.5", headers=headers).json()["items"]
    ctrl = next(c for c in controls if c["code"] == "A.8.5")

    # Upload version 1
    res1 = client.post(
        "/api/evidence",
        data={
            "title": "Okta MFA Enforcement Export",
            "description": "MFA configuration proof",
            "collection_date": "2026-12-16",
            "assessment_item_ids": str(ctrl["assessment_id"]),
            "version_notes": "Initial Q4 capture",
        },
        files={"file": ("mfa_v1.txt", b"MFA policy v1 content", "text/plain")},
        headers=headers,
    )
    assert res1.status_code == 201, res1.text
    ev_id = res1.json()["id"]
    assert res1.json()["version_count"] == 1

    # Upload same evidence twice (via same title OR version endpoint) -> preserves both versions
    res2 = client.post(
        "/api/evidence",
        data={
            "title": "Okta MFA Enforcement Export",
            "description": "Updated MFA capture",
            "collection_date": "2026-12-16",
            "assessment_item_ids": str(ctrl["assessment_id"]),
            "version_notes": "Updated with contractor group",
        },
        files={"file": ("mfa_v2.txt", b"MFA policy v2 content", "text/plain")},
        headers=headers,
    )
    assert res2.status_code == 201, res2.text
    body2 = res2.json()
    assert body2["id"] == ev_id
    assert body2["version_count"] == 2
    assert [v["version_number"] for v in body2["versions"]] == [2, 1]
    assert any(m["code"] == "A.8.5" for m in body2["mapped_items"])

    # Verify both version 1 and version 2 download with intact original bytes
    v2 = body2["versions"][0]
    v1 = body2["versions"][1]
    d1 = client.get(f"/api/evidence/{ev_id}/versions/{v1['id']}/download", headers=headers)
    d2 = client.get(f"/api/evidence/{ev_id}/versions/{v2['id']}/download", headers=headers)
    assert d1.status_code == 200 and d1.content == b"MFA policy v1 content"
    assert d2.status_code == 200 and d2.content == b"MFA policy v2 content"


def test_g06_risk_rating_formula(client):
    token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.post(
        "/api/risks",
        json={
            "title": "Unencrypted database backup snapshot",
            "asset": "Customer Analytics RDS",
            "threat": "Unauthorized snapshot access",
            "vulnerability": "Snapshot copy missing KMS CMK",
            "likelihood": 4,
            "impact": 5,
            "treatment_decision": "mitigate",
            "linked_control_codes": ["A.8.13", "A.8.24"],
        },
        headers=headers,
    )
    assert res.status_code == 201, res.text
    risk = res.json()
    assert risk["risk_score"] == 20
    assert risk["risk_rating"] == "High"


def test_g07_soa_builder_exclusion_and_justification(client):
    token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    soa = client.get("/api/soa", headers=headers).json()
    assert soa["summary"]["total_controls"] == 93
    target = next(c for c in soa["items"] if c["code"] == "A.7.12")

    # Excluding without justification fails
    bad = client.patch(
        f"/api/soa/{target['assessment_id']}",
        json={"applicability": "excluded", "status": "not_applicable", "rationale": ""},
        headers=headers,
    )
    assert bad.status_code == 422

    # Excluding with justification succeeds and reflects in SoA
    ok = client.patch(
        f"/api/soa/{target['assessment_id']}",
        json={
            "applicability": "excluded",
            "status": "not_applicable",
            "rationale": "All production infrastructure is serverless/cloud-hosted; no structured cabling managed by org.",
        },
        headers=headers,
    )
    assert ok.status_code == 200, ok.text

    soa_after = client.get("/api/soa", headers=headers).json()
    updated = next(c for c in soa_after["items"] if c["code"] == "A.7.12")
    assert updated["applicability"] == "excluded"
    assert updated["status"] == "not_applicable"
    assert "serverless/cloud-hosted" in updated["rationale"]


def test_g08_treatment_plan_and_residual_risk_acceptance(client):
    comp_token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    owner_token = login_as(client, "owner@acme-grc.demo")["access_token"]
    comp_headers = {"Authorization": f"Bearer {comp_token}"}
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    risks = client.get("/api/risks", headers=comp_headers).json()["items"]
    r = risks[0]

    # Add treatment action
    t_res = client.post(
        f"/api/risks/{r['id']}/treatments",
        json={
            "title": "Enable KMS CMK encryption on all RDS snapshots",
            "description": "Enforce AWS Config rule blocking unencrypted snapshots.",
            "selected_controls": ["A.8.13", "A.8.24"],
            "target_date": "2026-12-30",
            "progress_pct": 100,
            "status": "completed",
        },
        headers=owner_headers,
    )
    assert t_res.status_code == 201, t_res.text
    action = t_res.json()
    assert action["owner_name"] == "Vikram Desai"
    assert action["target_date"] == "2026-12-30"
    assert action["progress_pct"] == 100

    # Accept residual risk as Compliance Manager
    acc_res = client.post(
        f"/api/risks/{r['id']}/accept-residual",
        json={
            "residual_likelihood": 1,
            "residual_impact": 3,
            "acceptance_notes": "KMS CMK automated guardrails verified; residual score 3 (Low) accepted.",
        },
        headers=comp_headers,
    )
    assert acc_res.status_code == 200, acc_res.text
    updated_risk = acc_res.json()
    assert updated_risk["residual_accepted"] is True
    assert updated_risk["residual_score"] == 3
    assert updated_risk["residual_rating"] == "Low"
    assert updated_risk["residual_approver_name"] == "Meera Kapoor"
    assert updated_risk["residual_accepted_at"] is not None

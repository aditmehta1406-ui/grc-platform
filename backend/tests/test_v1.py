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
    work_dir = tmp_path_factory.mktemp("v1_run")
    db_file = work_dir / "test_v1_grc.db"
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


def test_g01_login_and_5_roles(client):
    roles = {
        "admin@acme-grc.demo": "administrator",
        "compliance@acme-grc.demo": "compliance_manager",
        "owner@acme-grc.demo": "control_owner",
        "auditor@acme-grc.demo": "auditor",
        "management@acme-grc.demo": "management",
    }
    perm_sets = {}
    for email, expected_role in roles.items():
        data = login_as(client, email)
        assert data["user"]["role"] == expected_role
        perm_sets[expected_role] = set(data["user"]["permissions"])

    # Every role has distinct capabilities
    assert "users:manage" in perm_sets["administrator"]
    assert "users:manage" not in perm_sets["compliance_manager"]
    assert "org:write" in perm_sets["compliance_manager"]
    assert "org:write" not in perm_sets["control_owner"]
    assert "checklist:write" in perm_sets["control_owner"]
    assert "checklist:write" not in perm_sets["auditor"]
    assert "checklist:comment" in perm_sets["auditor"]
    assert "checklist:comment" not in perm_sets["management"]
    assert perm_sets["management"] == {
        "org:read", "checklist:read", "evidence:read", "risk:read",
        "soa:read", "policy:read", "audit:read", "reports:read", "reports:export",
    }


def test_g02_onboarding_persists(client):
    token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    org = client.get("/api/organization", headers=headers).json()
    org["name"] = "Acme Cloud Solutions Updated"
    org["scope_statement"] = "Updated ISMS Scope for Cloud SaaS & Internal Operations"
    org["business_units"].append({"name": "Security Operations", "lead": "Alex", "description": "24x7 SOC"})

    put_res = client.put("/api/organization", json=org, headers=headers)
    assert put_res.status_code == 200, put_res.text

    refetched = client.get("/api/organization", headers=headers).json()
    assert refetched["name"] == "Acme Cloud Solutions Updated"
    assert refetched["scope_statement"] == "Updated ISMS Scope for Cloud SaaS & Internal Operations"
    assert any(bu["name"] == "Security Operations" for bu in refetched["business_units"])


def test_g03_clauses_and_93_controls(client):
    token = login_as(client, "admin@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/checklist", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["edition"] == "ISO/IEC 27001:2022"
    themes = body["summary"]["control_themes"]
    assert themes["Organisational"] == 37
    assert themes["People"] == 8
    assert themes["Physical"] == 14
    assert themes["Technological"] == 34
    assert body["summary"]["controls_total"] == 93
    assert body["summary"]["clauses_total"] >= 28


def test_g04_not_applicable_requires_rationale(client):
    token = login_as(client, "compliance@acme-grc.demo")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    items = client.get("/api/checklist?item_type=control", headers=headers).json()["items"]
    target = items[0]

    # Mark Not Applicable with empty rationale -> refused (422)
    fail_res = client.patch(
        f"/api/checklist/{target['assessment_id']}",
        json={"status": "not_applicable", "rationale": "   "},
        headers=headers,
    )
    assert fail_res.status_code == 422

    # Mark Not Applicable with valid rationale -> succeeds
    ok_res = client.patch(
        f"/api/checklist/{target['assessment_id']}",
        json={"status": "not_applicable", "rationale": "Legacy physical control outside cloud scope."},
        headers=headers,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "not_applicable"
    assert ok_res.json()["applicability"] == "excluded"

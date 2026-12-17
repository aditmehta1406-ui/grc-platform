"""Security, admin bootstrap, production config, and Fernet key lifecycle tests."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import threading

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.auth import bootstrap_initial_admin, has_admin_account, maybe_bootstrap_admin_from_env  # noqa: E402
from app.config import DEV_DEFAULT_JWT_SECRET, GrcSettings  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Organization, StandardItem, User  # noqa: E402
from app.seed import ensure_standard_catalog  # noqa: E402
from app.storage import (  # noqa: E402
    EvidenceKeyError,
    read_stored_bytes,
    rotate_evidence_key,
    save_uploaded_bytes,
)


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "sec_test_grc.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("GRC_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("GRC_EVIDENCE_KEY", raising=False)

    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    ensure_standard_catalog(db)

    app = create_app()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, db, storage_dir

    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def test_admin_bootstrap_refuses_duplicate_and_allows_user_creation(isolated_env):
    client, db, _storage = isolated_env

    # Catalog preserved (Clauses 4-10 + 93 Annex A controls)
    assert db.query(StandardItem).count() >= 100

    # Initially no admin exists
    assert client.get("/api/auth/bootstrap-status").json()["admin_exists"] is False
    assert client.get("/api/dashboard").status_code == 401

    # Bootstrap initial admin
    admin_pw = "OwnerSecureAdmin!2026"
    res = client.post(
        "/api/auth/bootstrap-admin",
        json={
            "email": "adit.admin@example.org",
            "full_name": "Adit Admin",
            "organization_name": "Test Org",
            "password": admin_pw,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    assert res.json()["user"]["role"] == "administrator"
    assert "password" not in res.json()["user"]

    # Duplicate bootstrap refused via API and helper
    assert client.get("/api/auth/bootstrap-status").json()["admin_exists"] is True
    dup = client.post(
        "/api/auth/bootstrap-admin",
        json={"email": "rogue@example.org", "password": "RoguePassword!2026"},
    )
    assert dup.status_code == 409
    with pytest.raises(ValueError):
        bootstrap_initial_admin(db, "rogue2@example.org", "RoguePassword!2026")
    assert has_admin_account(db) is True

    # Password stored as bcrypt hash; invalid password rejected
    stored_admin = db.query(User).filter(User.email == "adit.admin@example.org").first()
    assert stored_admin is not None
    assert stored_admin.password_hash.startswith("$2")
    assert admin_pw not in stored_admin.password_hash
    assert client.post("/api/auth/login", json={"email": "adit.admin@example.org", "password": "Wrong!"}).status_code == 401

    # Admin creates control_owner; non-admin cannot create users
    admin_headers = {"Authorization": f"Bearer {token}"}
    owner_res = client.post(
        "/api/auth/users",
        headers=admin_headers,
        json={
            "email": "owner@example.org",
            "full_name": "Control Owner",
            "role": "control_owner",
            "password": "OwnerUser!2026",
        },
    )
    assert owner_res.status_code == 201
    assert "password" not in owner_res.json()

    owner_login = client.post(
        "/api/auth/login",
        json={"email": "owner@example.org", "password": "OwnerUser!2026"},
    )
    assert owner_login.status_code == 200
    owner_headers = {"Authorization": f"Bearer {owner_login.json()['access_token']}"}
    assert (
        client.post(
            "/api/auth/users",
            headers=owner_headers,
            json={"email": "x@example.org", "full_name": "X", "role": "administrator", "password": "UserPass!2026"},
        ).status_code
        == 403
    )


def test_production_rejects_dev_jwt_secret_missing_fernet_key_and_wildcard_cors():
    valid_fernet = Fernet.generate_key().decode("utf-8")

    # Dev JWT secret rejected in production
    with pytest.raises(ValidationError):
        GrcSettings(
            environment="production",
            jwt_secret_key=DEV_DEFAULT_JWT_SECRET,
            grc_evidence_key=valid_fernet,
        )

    # Missing Fernet key rejected in production
    with pytest.raises(ValidationError):
        GrcSettings(
            environment="production",
            jwt_secret_key="9f8c7e6d5b4a3210fedcba9876543210abcdef0123456789",
            grc_evidence_key="",
        )

    # Invalid Fernet key rejected in production
    with pytest.raises(ValidationError):
        GrcSettings(
            environment="production",
            jwt_secret_key="9f8c7e6d5b4a3210fedcba9876543210abcdef0123456789",
            grc_evidence_key="not-a-valid-fernet-key",
        )

    # Wildcard CORS rejected in production
    with pytest.raises(ValidationError):
        GrcSettings(
            environment="production",
            jwt_secret_key="9f8c7e6d5b4a3210fedcba9876543210abcdef0123456789",
            grc_evidence_key=valid_fernet,
            cors_origins="*",
        )


def test_fernet_key_persistence_failure_safety_and_rotation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    storage_dir = tmp_path / "vault"
    monkeypatch.setenv("GRC_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("GRC_EVIDENCE_KEY", raising=False)

    plaintext = b"ISO27001-CONFIDENTIAL-EVIDENCE-PAYLOAD"
    meta = save_uploaded_bytes(org_id=1, original_filename="policy.txt", raw_bytes=plaintext, encrypt=True)

    # Key file created once and persisted; reused to decrypt
    key_file = storage_dir / ".fernet.key"
    assert key_file.exists()
    first_key = key_file.read_text(encoding="utf-8").strip()
    assert read_stored_bytes(1, meta["stored_filename"], True) == plaintext

    # Subsequent upload reuses exact same key (never overwritten)
    meta2 = save_uploaded_bytes(org_id=1, original_filename="audit.txt", raw_bytes=b"SECOND-PROOF", encrypt=True)
    assert key_file.read_text(encoding="utf-8").strip() == first_key
    assert read_stored_bytes(1, meta2["stored_filename"], True) == b"SECOND-PROOF"

    # If key is removed while .enc files exist, system MUST fail safely instead of generating a mismatched key
    key_file.unlink()
    with pytest.raises(EvidenceKeyError):
        read_stored_bytes(1, meta["stored_filename"], True)
    assert not key_file.exists()

    # Restore key and safely rotate to a new key; old files remain decryptable under new key
    key_file.write_text(first_key, encoding="utf-8")
    new_key = Fernet.generate_key().decode("utf-8")
    rotated_count = rotate_evidence_key(old_key=first_key, new_key=new_key, storage_root=storage_dir)
    assert rotated_count == 2
    assert key_file.read_text(encoding="utf-8").strip() == new_key
    assert read_stored_bytes(1, meta["stored_filename"], True) == plaintext
    assert read_stored_bytes(1, meta2["stored_filename"], True) == b"SECOND-PROOF"

    # Invalid env key fails safely
    monkeypatch.setenv("GRC_EVIDENCE_KEY", "corrupted-key")
    with pytest.raises(EvidenceKeyError):
        read_stored_bytes(1, meta["stored_filename"], True)


def test_fernet_rotation_rolls_back_atomically_on_mid_write_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """If os.replace fails mid-rotation, all .enc files and .fernet.key roll back cleanly."""
    storage_dir = tmp_path / "rollback_vault"
    monkeypatch.setenv("GRC_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("GRC_EVIDENCE_KEY", raising=False)

    m1 = save_uploaded_bytes(1, "doc1.txt", b"ARTIFACT-ONE", encrypt=True)
    m2 = save_uploaded_bytes(1, "doc2.txt", b"ARTIFACT-TWO", encrypt=True)
    key_file = storage_dir / ".fernet.key"
    old_key = key_file.read_text(encoding="utf-8").strip()
    new_key = Fernet.generate_key().decode("utf-8")

    real_replace = os.replace
    calls = {"count": 0}

    def flaky_replace(src, dst):
        calls["count"] += 1
        if calls["count"] == 2:
            raise OSError("Simulated disk I/O error on second file")
        return real_replace(src, dst)

    monkeypatch.setattr("app.storage.os.replace", flaky_replace)
    with pytest.raises(EvidenceKeyError):
        rotate_evidence_key(old_key=old_key, new_key=new_key, storage_root=storage_dir)

    monkeypatch.setattr("app.storage.os.replace", real_replace)
    assert key_file.read_text(encoding="utf-8").strip() == old_key
    assert read_stored_bytes(1, m1["stored_filename"], True) == b"ARTIFACT-ONE"
    assert read_stored_bytes(1, m2["stored_filename"], True) == b"ARTIFACT-TWO"
    assert not list(storage_dir.rglob("*.rotatetmp"))


def test_concurrent_bootstrap_creates_single_admin_and_blocks_env_bootstrap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Simultaneous bootstrap requests create exactly one org and one admin, blocking env bootstrap."""
    db_file = tmp_path / "concurrent_grc.db"
    storage_dir = tmp_path / "concurrent_storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("GRC_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("ENVIRONMENT", "development")

    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    Base.metadata.create_all(bind=eng)
    app = create_app()

    def override_db():
        s = LocalSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    barrier = threading.Barrier(6)

    def attempt(idx: int) -> int:
        with TestClient(app) as c:
            barrier.wait(timeout=5)
            res = c.post(
                "/api/auth/bootstrap-admin",
                json={
                    "email": f"admin{idx}@example.org",
                    "full_name": f"Admin {idx}",
                    "organization_name": f"Org {idx}",
                    "password": f"StrongAdmin!{idx}0000",
                },
            )
            return res.status_code

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            statuses = list(pool.map(attempt, range(6)))

        assert sorted(statuses) == [201, 409, 409, 409, 409, 409]

        verify_db = LocalSession()
        try:
            assert verify_db.query(Organization).count() == 1
            admins = verify_db.query(User).filter(User.role == "administrator").all()
            assert len(admins) == 1
            assert admins[0].password_hash.startswith("$2")

            monkeypatch.setenv("INITIAL_ADMIN_USERNAME", "env_override@example.org")
            monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "EnvOverride!2026")
            assert maybe_bootstrap_admin_from_env(verify_db) is False
            assert verify_db.query(User).filter(User.role == "administrator").count() == 1
        finally:
            verify_db.close()
    finally:
        app.dependency_overrides.clear()
        eng.dispose()

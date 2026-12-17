"""Encrypted evidence storage and safe Fernet key management."""

import hashlib
import os
from pathlib import Path
import re
import uuid

from cryptography.fernet import Fernet, InvalidToken

DEFAULT_STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage_files"


class EvidenceKeyError(RuntimeError):
    """Raised when the configured or stored Fernet key is missing, invalid, or unsafe to auto-create."""


def _storage_root() -> Path:
    return Path(os.getenv("GRC_STORAGE_DIR", DEFAULT_STORAGE_DIR))


def _has_existing_encrypted_files(root: Path) -> bool:
    if not root.exists():
        return False
    return any(root.rglob("*.enc"))


def _build_fernet(raw_key: bytes, source_label: str) -> Fernet:
    cleaned = raw_key.strip()
    if not cleaned:
        raise EvidenceKeyError(f"{source_label} is empty.")
    try:
        return Fernet(cleaned)
    except Exception as exc:
        raise EvidenceKeyError(f"{source_label} is not a valid Fernet encryption key.") from exc


def _get_fernet() -> Fernet:
    """Resolve Fernet key safely without silently overwriting or regenerating existing keys."""
    root = _storage_root()
    root.mkdir(parents=True, exist_ok=True)
    key_file = root / ".fernet.key"
    env_key = os.getenv("GRC_EVIDENCE_KEY", "").strip()
    environment = os.getenv("ENVIRONMENT", os.getenv("GRC_ENVIRONMENT", "development")).strip().lower()

    if env_key:
        return _build_fernet(env_key.encode("utf-8"), "GRC_EVIDENCE_KEY")

    if key_file.exists():
        return _build_fernet(key_file.read_bytes(), f"local key file '{key_file.name}'")

    if environment == "production":
        raise EvidenceKeyError(
            "GRC_EVIDENCE_KEY is required in production; automatic local key generation is disabled."
        )

    if _has_existing_encrypted_files(root):
        raise EvidenceKeyError(
            "Encrypted evidence files exist on disk, but neither GRC_EVIDENCE_KEY nor '.fernet.key' is present. "
            "Restore your backup key instead of generating a new one."
        )

    # First-time local development initialization only when no encrypted artifacts exist
    generated = Fernet.generate_key()
    key_file.write_bytes(generated)
    return Fernet(generated)


def rotate_evidence_key(old_key: str, new_key: str, storage_root: Path | None = None) -> int:
    """Atomically re-encrypt all .enc artifacts from old_key to new_key with verification and rollback."""
    old_fernet = _build_fernet(old_key.encode("utf-8"), "old_key")
    new_fernet = _build_fernet(new_key.encode("utf-8"), "new_key")
    root = storage_root or _storage_root()
    if not root.exists():
        return 0

    enc_files = sorted(root.rglob("*.enc"))
    originals: dict[Path, bytes] = {}
    staged_tmps: list[tuple[Path, Path, bytes]] = []

    try:
        # Phase 1: Decrypt every file with old_key, encrypt with new_key, stage to .tmp, and verify decrypt
        for path in enc_files:
            ciphertext = path.read_bytes()
            originals[path] = ciphertext
            try:
                plaintext = old_fernet.decrypt(ciphertext)
            except InvalidToken as exc:
                raise EvidenceKeyError(
                    f"Failed to decrypt '{path.name}' with old_key; rotation aborted without modifying files."
                ) from exc

            new_ciphertext = new_fernet.encrypt(plaintext)
            tmp_path = path.with_name(f"{path.name}.rotatetmp")
            tmp_path.write_bytes(new_ciphertext)
            if new_fernet.decrypt(tmp_path.read_bytes()) != plaintext:
                raise EvidenceKeyError(f"Post-encryption verification failed for '{path.name}'.")
            staged_tmps.append((path, tmp_path, plaintext))

        # Phase 2: Commit staged files and .fernet.key with rollback on any error
        key_file = root / ".fernet.key"
        original_key_bytes = key_file.read_bytes() if key_file.exists() else None
        replaced_paths: list[Path] = []
        try:
            for path, tmp_path, _pt in staged_tmps:
                os.replace(tmp_path, path)
                replaced_paths.append(path)

            if key_file.exists():
                key_tmp = root / ".fernet.key.rotatetmp"
                key_tmp.write_bytes(new_key.strip().encode("utf-8"))
                os.replace(key_tmp, key_file)

            # Final verification of every persisted artifact on disk
            for path, _tmp, expected_pt in staged_tmps:
                if new_fernet.decrypt(path.read_bytes()) != expected_pt:
                    raise EvidenceKeyError(f"Final disk verification failed for '{path.name}'.")
        except Exception as exc:
            for r_path in replaced_paths:
                r_path.write_bytes(originals[r_path])
            if original_key_bytes is not None:
                key_file.write_bytes(original_key_bytes)
            if isinstance(exc, EvidenceKeyError):
                raise
            raise EvidenceKeyError(f"Key rotation failed and was rolled back cleanly: {exc}") from exc

        return len(staged_tmps)
    finally:
        for _path, tmp_path, _pt in staged_tmps:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        key_tmp = root / ".fernet.key.rotatetmp"
        if key_tmp.exists():
            key_tmp.unlink(missing_ok=True)


def sanitize_filename(name: str) -> str:
    base = os.path.basename(name or "file.bin")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:180] or "file.bin"


def save_uploaded_bytes(org_id: int, original_filename: str, raw_bytes: bytes, encrypt: bool = False) -> dict:
    org_dir = _storage_root() / f"org_{org_id}"
    org_dir.mkdir(parents=True, exist_ok=True)

    safe_name = sanitize_filename(original_filename)
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    if encrypt:
        stored_name += ".enc"

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    payload = _get_fernet().encrypt(raw_bytes) if encrypt else raw_bytes
    target_path = org_dir / stored_name
    target_path.write_bytes(payload)

    return {
        "original_filename": safe_name,
        "stored_filename": stored_name,
        "file_size": len(raw_bytes),
        "sha256_hash": sha256_hash,
        "is_encrypted": encrypt,
    }


def read_stored_bytes(org_id: int, stored_filename: str, is_encrypted: bool) -> bytes:
    org_root = (_storage_root() / f"org_{org_id}").resolve()
    target_path = (org_root / os.path.basename(stored_filename)).resolve()
    if not str(target_path).startswith(str(org_root)) or not target_path.exists():
        raise FileNotFoundError("Stored file not found.")
    data = target_path.read_bytes()
    if is_encrypted:
        try:
            return _get_fernet().decrypt(data)
        except InvalidToken as exc:
            raise EvidenceKeyError(
                "Configured encryption key cannot decrypt this evidence file. Verify GRC_EVIDENCE_KEY or backup key."
            ) from exc
    return data

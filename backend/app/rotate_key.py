"""Safe Fernet evidence key rotation CLI for ISO27001 GRC."""

from getpass import getpass
import os
from pathlib import Path
import sys

from cryptography.fernet import Fernet

from .storage import EvidenceKeyError, _storage_root, rotate_evidence_key


def main() -> int:
    root = _storage_root()
    key_file = root / ".fernet.key"
    old_key = os.getenv("GRC_OLD_EVIDENCE_KEY", "").strip()
    if not old_key and key_file.exists():
        old_key = key_file.read_text(encoding="utf-8").strip()
    if not old_key:
        old_key = getpass("Current (old) Fernet key: ").strip()

    new_key = os.getenv("GRC_NEW_EVIDENCE_KEY", "").strip()
    if not new_key:
        choice = input("Generate a fresh Fernet key automatically? [y/N]: ").strip().lower()
        if choice == "y":
            new_key = Fernet.generate_key().decode("utf-8")
            print("Generated a new Fernet key (store it securely in GRC_EVIDENCE_KEY or your backup vault).")
        else:
            new_key = getpass("New Fernet key: ").strip()

    try:
        count = rotate_evidence_key(old_key=old_key, new_key=new_key, storage_root=Path(root))
        print(f"Successfully rotated encryption key across {count} encrypted evidence file(s).")
        return 0
    except EvidenceKeyError as exc:
        print(f"Key rotation failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

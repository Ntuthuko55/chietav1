"""Development-only support for hash-verified synthetic fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import get_settings

SYNTHETIC_TEST_MARKER = "[CHIETA_SYNTHETIC_DEVELOPMENT_TEST_ONLY]"


def local_synthetic_fixture_hashes() -> set[str]:
    repository_root = Path(__file__).resolve().parents[5]
    # External test workbooks stay outside the repository. Developers can opt
    # in one exact file by SHA-256 in this ignored, machine-local registry.
    # Never consult it outside development, even if it is accidentally copied.
    if get_settings().environment != "development":
        return set()
    local_registry_path = repository_root / "backend" / ".local_synthetic_fixtures.json"
    try:
        local_registry = json.loads(local_registry_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return set()
    if local_registry.get("data_origin") != "SYNTHETIC_TEST_ONLY":
        return set()
    return {
        str(item["sha256"])
        for item in local_registry.get("files", [])
        if item.get("data_origin") == "SYNTHETIC_TEST_ONLY" and item.get("sha256")
    }


def known_synthetic_fixture_hashes() -> set[str]:
    repository_root = Path(__file__).resolve().parents[5]
    manifest_path = repository_root / "data" / "synthetic" / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        manifest = {}
    hashes = set()
    if manifest.get("data_origin") == "SYNTHETIC":
        hashes = {
            str(item["sha256"])
            for item in manifest.get("files", [])
            if item.get("data_origin") == "SYNTHETIC" and item.get("sha256")
        }

    return hashes | local_synthetic_fixture_hashes()


def is_known_synthetic_fixture(sha256: str) -> bool:
    return sha256 in known_synthetic_fixture_hashes()


def is_local_synthetic_test_submission(sha256: str, conditions: str) -> bool:
    settings = get_settings()
    return bool(
        settings.environment == "development"
        and settings.synthetic_test_submissions_enabled
        and conditions.startswith(SYNTHETIC_TEST_MARKER)
        and sha256 in local_synthetic_fixture_hashes()
    )

import json
from types import SimpleNamespace

from app.modules.catalogue.services.synthetic_test_service import (
    is_known_synthetic_fixture,
    is_local_synthetic_test_submission,
    known_synthetic_fixture_hashes,
)


def test_manifest_lists_the_synthetic_app_q1_fixture() -> None:
    assert is_known_synthetic_fixture(
        "2e36d6d17de9de8006b978aae2b2270ba52bab2be86c60bcad016fd343c10e38"
    )


def test_unknown_or_operational_hash_is_not_a_test_fixture() -> None:
    assert not is_known_synthetic_fixture("0" * 64)


def test_manifest_hashes_are_nonempty_sha256_values() -> None:
    hashes = known_synthetic_fixture_hashes()

    assert hashes
    assert all(len(value) == 64 for value in hashes)


def test_local_fixture_registry_is_development_only(tmp_path, monkeypatch) -> None:
    from app.modules.catalogue.services import synthetic_test_service as service

    root = tmp_path
    backend_dir = root / "backend"
    backend_dir.mkdir()
    (root / "data" / "synthetic").mkdir(parents=True)
    (root / "data" / "synthetic" / "manifest.json").write_text(
        json.dumps({"data_origin": "SYNTHETIC", "files": []}), encoding="utf-8"
    )
    (backend_dir / ".local_synthetic_fixtures.json").write_text(
        json.dumps(
            {
                "data_origin": "SYNTHETIC_TEST_ONLY",
                "files": [{"data_origin": "SYNTHETIC_TEST_ONLY", "sha256": "a" * 64}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        service, "__file__", str(backend_dir / "app/modules/catalogue/services/fake.py")
    )
    monkeypatch.setattr(
        service,
        "get_settings",
        lambda: SimpleNamespace(
            environment="development", synthetic_test_submissions_enabled=True
        ),
    )

    assert "a" * 64 in service.known_synthetic_fixture_hashes()
    assert is_local_synthetic_test_submission("a" * 64, service.SYNTHETIC_TEST_MARKER)

    monkeypatch.setattr(
        service,
        "get_settings",
        lambda: SimpleNamespace(
            environment="production", synthetic_test_submissions_enabled=True
        ),
    )
    assert "a" * 64 not in service.known_synthetic_fixture_hashes()
    assert not is_local_synthetic_test_submission("a" * 64, service.SYNTHETIC_TEST_MARKER)

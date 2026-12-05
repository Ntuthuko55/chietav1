from app.core.config import Settings


def test_environment_settings_parse_csv_cors_and_validate_environment(monkeypatch) -> None:
    monkeypatch.setenv("CHIETA_ENVIRONMENT", "test")
    monkeypatch.setenv(
        "CHIETA_CORS_ORIGINS",
        "http://localhost:5173, http://127.0.0.1:5173",
    )

    settings = Settings(_env_file=None)

    assert settings.environment == "test"
    assert settings.allowed_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

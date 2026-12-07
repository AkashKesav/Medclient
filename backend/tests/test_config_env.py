from app.core import config as config_module


def test_settings_loads_dotenv_without_exposing_values(monkeypatch, tmp_path):
    # Create a temp .env and ensure dotenv loading reads it (without printing secrets).
    env_file = tmp_path / ".env"
    env_file.write_text(
        "APP_NAME=EnvLoadedApp\nOPENROUTER_API_KEY=test-key-not-real\nMEMORY_TOP_K=7\n",
        encoding="utf-8",
    )

    # Simulate loading the env file as the app does via load_dotenv.
    config_module.load_dotenv(env_file, override=True)
    config_module.get_settings.cache_clear()

    settings = config_module.get_settings()
    assert settings.app_name == "EnvLoadedApp"
    assert settings.memory_top_k == 7
    assert settings.openrouter_api_key == "test-key-not-real"

    # cleanup: remove test env vars influence
    for key in ["APP_NAME", "OPENROUTER_API_KEY", "MEMORY_TOP_K"]:
        monkeypatch.delenv(key, raising=False)
    config_module.get_settings.cache_clear()

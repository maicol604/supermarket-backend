import stat

import pytest

import scripts.setup_local_env as setup_local_env


def test_generates_private_local_postgres_configuration(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    monkeypatch.setattr(setup_local_env, "ENV_PATH", env_path)

    setup_local_env.main()

    values = dict(
        line.split("=", 1)
        for line in env_path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )
    assert values["DATABASE_URL"] == (
        f"postgresql://{values['POSTGRES_USER']}:{values['POSTGRES_PASSWORD']}"
        f"@127.0.0.1:{values['POSTGRES_PORT']}/{values['POSTGRES_DB']}"
    )
    assert stat.S_IMODE(env_path.stat().st_mode) == 0o600


def test_does_not_overwrite_existing_credentials(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text("KEEP_ME=true\n", encoding="utf-8")
    monkeypatch.setattr(setup_local_env, "ENV_PATH", env_path)

    with pytest.raises(SystemExit, match="refusing to overwrite credentials"):
        setup_local_env.main()

    assert env_path.read_text(encoding="utf-8") == "KEEP_ME=true\n"

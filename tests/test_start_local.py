from unittest.mock import call

import scripts.start_local as start_local


def test_generates_credentials_before_starting_compose(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    commands = []

    def fake_run(command, *, cwd, check):
        commands.append((command, cwd, check))
        if command[0] == start_local.sys.executable:
            env_path.touch()

    monkeypatch.setattr(start_local, "ENV_PATH", env_path)
    monkeypatch.setattr(start_local.subprocess, "run", fake_run)

    start_local.main()

    assert commands == [
        (
            [
                start_local.sys.executable,
                str(start_local.ROOT / "scripts" / "setup_local_env.py"),
            ],
            start_local.ROOT,
            True,
        ),
        (
            ["docker", "compose", "up", "--build", "-d", "--remove-orphans"],
            start_local.ROOT,
            True,
        ),
    ]


def test_reuses_existing_credentials(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text("existing credentials", encoding="utf-8")
    commands = []

    def fake_run(command, *, cwd, check):
        commands.append(call(command, cwd=cwd, check=check))

    monkeypatch.setattr(start_local, "ENV_PATH", env_path)
    monkeypatch.setattr(start_local.subprocess, "run", fake_run)

    start_local.main()

    assert commands == [
        call(
            ["docker", "compose", "up", "--build", "-d", "--remove-orphans"],
            cwd=start_local.ROOT,
            check=True,
        )
    ]
    assert env_path.read_text(encoding="utf-8") == "existing credentials"

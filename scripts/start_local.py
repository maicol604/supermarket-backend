import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"


def main() -> None:
    if not ENV_PATH.exists():
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "setup_local_env.py")],
            cwd=ROOT,
            check=True,
        )

    subprocess.run(
        ["docker", "compose", "up", "--build", "-d", "--remove-orphans"],
        cwd=ROOT,
        check=True,
    )


if __name__ == "__main__":
    main()

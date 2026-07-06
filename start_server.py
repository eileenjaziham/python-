"""Start the Flask backend from the repository root."""
from pathlib import Path
import os
import subprocess


ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "movie_analysis" / "backend"
PYTHON_EXE = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
APP_SCRIPT = BACKEND_DIR / "app.py"
ENV_FILE = ROOT_DIR / ".env"


def load_env_file(env: dict[str, str]) -> None:
    """Load simple KEY=VALUE pairs without adding another dependency."""
    if not ENV_FILE.exists():
        return

    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in env:
            env[key] = value


def main() -> int:
    env = os.environ.copy()
    load_env_file(env)

    # Keep NumPy/OpenBLAS memory use predictable on small Windows VMs.
    env.setdefault("OPENBLAS_NUM_THREADS", "1")
    env.setdefault("OMP_NUM_THREADS", "1")
    env.setdefault("MKL_NUM_THREADS", "1")
    env.setdefault("NUMEXPR_NUM_THREADS", "1")

    provider = env.get("LLM_PROVIDER", "deepseek").lower()
    if provider == "ollama":
        print(f"LLM provider: ollama ({env.get('OLLAMA_BASE_URL', 'http://localhost:11434/api')})")
    elif f"{provider.upper()}_API_KEY" not in env:
        print(f"Warning: {provider.upper()}_API_KEY is not set; chat requests may fail.")
    else:
        print(f"{provider.upper()}_API_KEY loaded from environment.")

    return subprocess.run([str(PYTHON_EXE), str(APP_SCRIPT)], cwd=str(BACKEND_DIR), env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())

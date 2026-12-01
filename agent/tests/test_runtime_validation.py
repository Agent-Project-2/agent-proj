import subprocess
import sys
from pathlib import Path


def test_runtime_environment_starts_without_api_keys(monkeypatch):
    for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    result = subprocess.run(
        [sys.executable, "-m", "agent.runtime_validation"],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        check=True,
        text=True,
        timeout=20,
    )

    reported_packages = {line.split()[0] for line in result.stdout.splitlines()}
    assert reported_packages == {
        "mcp",
        "pydantic",
        "pydantic-ai-slim",
        "pydantic-ai-harness",
        "google-genai",
        "groq",
        "PyYAML",
    }

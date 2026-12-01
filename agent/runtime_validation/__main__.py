import asyncio
import logging
from argparse import ArgumentParser
from importlib import import_module
from importlib.metadata import version
from os import getenv

from pydantic import ValidationError

from .llm import KEY_VARIABLES, RunSettings, decide
from .llm_providers import PydanticAiProvider
from .scenario import SCENARIOS


def print_installed_packages() -> None:
    packages = (
        ("mcp", "mcp.server"),
        ("pydantic", "pydantic"),
        ("pydantic-ai-slim", "pydantic_ai"),
        ("pydantic-ai-harness", "pydantic_ai_harness.skills"),
        ("google-genai", "google.genai"),
        ("groq", "groq"),
        ("PyYAML", "yaml"),
    )
    for distribution, module in packages:
        import_module(module)
        print(f"{distribution} {version(distribution)}")


def main() -> None:
    parser = ArgumentParser(description="이슈 #4 검증 환경 및 LLM 판단 실행")
    parser.add_argument("command", choices=("check", "decide"), nargs="?", default="check")
    parser.add_argument("--scenario", choices=SCENARIOS, default="trust")
    args = parser.parse_args()
    if args.command == "check":
        print_installed_packages()
        return

    try:
        settings = RunSettings.from_env()
    except ValidationError:
        parser.error("RUNTIME_VALIDATION_* 환경변수 설정을 확인하세요.")

    provider_name = settings.provider
    provider = None if provider_name == "rules" else PydanticAiProvider(provider_name)
    # The CLI reports classified errors without SDK debug logs or provider response bodies.
    logging.disable(logging.CRITICAL)
    key = None if provider_name == "rules" else getenv(KEY_VARIABLES[provider_name])
    result = asyncio.run(decide(settings, SCENARIOS[args.scenario], provider, key))
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

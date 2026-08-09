#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import tomllib
from pathlib import Path


PROFILE_NAME = "benchmark-provider.config.toml"
SCALAR_FIELDS = (
    "name",
    "base_url",
    "wire_api",
    "requires_openai_auth",
    "experimental_bearer_token",
    "supports_websockets",
)


def toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    raise TypeError(f"Unsupported TOML value: {type(value).__name__}")


def inline_table(values: dict[str, object]) -> str:
    entries = ", ".join(
        f"{key} = {toml_value(value)}" for key, value in values.items()
    )
    return f"{{ {entries} }}"


def render_profile(
    source: dict[str, object], provider_name: str, model: str, reasoning: str
) -> str:
    providers = source.get("model_providers")
    if not isinstance(providers, dict) or provider_name not in providers:
        raise ValueError(f"Provider not found in source config: {provider_name}")
    provider = providers[provider_name]
    if not isinstance(provider, dict):
        raise ValueError(f"Provider is not a TOML table: {provider_name}")

    lines = [
        f"model_provider = {toml_value(provider_name)}",
        f"model = {toml_value(model)}",
        f"model_reasoning_effort = {toml_value(reasoning)}",
    ]
    catalog = source.get("model_catalog_json")
    if isinstance(catalog, str):
        lines.append(f"model_catalog_json = {toml_value(catalog)}")

    lines.extend(("", f"[model_providers.{provider_name}]"))
    for field in SCALAR_FIELDS:
        if field in provider:
            lines.append(f"{field} = {toml_value(provider[field])}")
    headers = provider.get("http_headers")
    if isinstance(headers, dict):
        lines.append(f"http_headers = {inline_table(headers)}")

    profile = "\n".join(lines) + "\n"
    tomllib.loads(profile)
    return profile


def sync_home(
    source_config: Path,
    source: dict[str, object],
    profile: str,
    target_home: Path,
    source_auth: Path | None = None,
) -> Path:
    target_home.mkdir(parents=True, exist_ok=True)
    profile_path = target_home / PROFILE_NAME
    profile_path.write_text(profile, encoding="utf-8", newline="\n")

    catalog = source.get("model_catalog_json")
    if isinstance(catalog, str):
        source_catalog = source_config.parent / catalog
        if not source_catalog.is_file():
            raise FileNotFoundError(f"Model catalog not found: {source_catalog}")
        shutil.copy2(source_catalog, target_home / Path(catalog).name)

    if source_auth is not None:
        if not source_auth.is_file():
            raise FileNotFoundError(f"Auth file not found: {source_auth}")
        shutil.copy2(source_auth, target_home / "auth.json")

    return profile_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync the active local provider into isolated benchmark profiles."
    )
    parser.add_argument("source_config", type=Path)
    parser.add_argument("target_homes", nargs="+", type=Path)
    parser.add_argument("--provider")
    parser.add_argument("--model", default="gpt-5.5")
    parser.add_argument("--reasoning", default="medium")
    parser.add_argument(
        "--sync-auth",
        action="store_true",
        help="Copy auth.json beside source_config into each ignored isolated home",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source_config = args.source_config.resolve()
    source = tomllib.loads(source_config.read_text(encoding="utf-8"))
    provider_name = args.provider or source.get("model_provider")
    if not isinstance(provider_name, str):
        raise ValueError("Source config does not define model_provider")

    profile = render_profile(source, provider_name, args.model, args.reasoning)
    source_auth = source_config.parent / "auth.json" if args.sync_auth else None
    for target_home in args.target_homes:
        path = sync_home(
            source_config,
            source,
            profile,
            target_home.resolve(),
            source_auth,
        )
        print(f"Synced {provider_name} profile to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

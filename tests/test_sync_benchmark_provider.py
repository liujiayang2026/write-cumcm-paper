import importlib.util
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "dev" / "sync_benchmark_provider.py"


def load_module():
    spec = importlib.util.spec_from_file_location("sync_benchmark_provider", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SyncBenchmarkProviderTests(unittest.TestCase):
    def test_syncs_provider_profile_and_catalog_without_changing_model(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_home = root / "source"
            target_home = root / "target"
            source_home.mkdir()
            source_config = source_home / "config.toml"
            source_config.write_text(
                """
model_provider = "local_access"
model = "new-model"
model_reasoning_effort = "xhigh"
model_catalog_json = "catalog.json"

[model_providers.local_access]
name = "Local access"
base_url = "http://localhost:56040/v1"
wire_api = "responses"
requires_openai_auth = false
experimental_bearer_token = "fake-token"
supports_websockets = false
http_headers = { x-test-header = "benchmark" }
""".lstrip(),
                encoding="utf-8",
            )
            (source_home / "catalog.json").write_text("{}", encoding="utf-8")
            source = tomllib.loads(source_config.read_text(encoding="utf-8"))
            profile = module.render_profile(
                source, "local_access", "gpt-5.5", "medium"
            )

            path = module.sync_home(source_config, source, profile, target_home)
            parsed = tomllib.loads(path.read_text(encoding="utf-8"))

            self.assertEqual(parsed["model"], "gpt-5.5")
            self.assertEqual(parsed["model_reasoning_effort"], "medium")
            self.assertEqual(parsed["model_provider"], "local_access")
            self.assertEqual(
                parsed["model_providers"]["local_access"]["base_url"],
                "http://localhost:56040/v1",
            )
            self.assertEqual(
                parsed["model_providers"]["local_access"]["http_headers"],
                {"x-test-header": "benchmark"},
            )
            self.assertTrue((target_home / "catalog.json").is_file())

    def test_optionally_syncs_auth_without_rendering_it_into_profile(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_home = root / "source"
            target_home = root / "target"
            source_home.mkdir()
            source_config = source_home / "config.toml"
            source_config.write_text(
                """
model_provider = "local_access"

[model_providers.local_access]
base_url = "http://localhost:56040/v1"
wire_api = "responses"
requires_openai_auth = true
""".lstrip(),
                encoding="utf-8",
            )
            source_auth = source_home / "auth.json"
            source_auth.write_text(
                '{"OPENAI_API_KEY":"fake-secret"}', encoding="utf-8"
            )
            source = tomllib.loads(source_config.read_text(encoding="utf-8"))
            profile = module.render_profile(
                source, "local_access", "gpt-5.5", "medium"
            )

            profile_path = module.sync_home(
                source_config,
                source,
                profile,
                target_home,
                source_auth,
            )

            self.assertEqual(
                (target_home / "auth.json").read_text(encoding="utf-8"),
                source_auth.read_text(encoding="utf-8"),
            )
            self.assertNotIn("fake-secret", profile_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

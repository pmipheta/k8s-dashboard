import unittest

from k8s_dashboard.config import ConfigError, Settings, load_settings


class LoadSettingsTests(unittest.TestCase):
    def test_defaults_when_env_empty(self):
        settings = load_settings({})
        self.assertEqual(
            settings,
            Settings(default_namespace="", auto_refresh_seconds=5),
        )

    def test_reads_custom_values(self):
        settings = load_settings(
            {"DEFAULT_NAMESPACE": "demo-app", "AUTO_REFRESH_SECONDS": "10"}
        )
        self.assertEqual(settings.default_namespace, "demo-app")
        self.assertEqual(settings.auto_refresh_seconds, 10)

    def test_zero_auto_refresh_allowed(self):
        settings = load_settings({"AUTO_REFRESH_SECONDS": "0"})
        self.assertEqual(settings.auto_refresh_seconds, 0)

    def test_invalid_auto_refresh_rejected(self):
        for bad in ["abc", "-1", "1.5", ""]:
            with self.subTest(value=bad):
                with self.assertRaises(ConfigError):
                    load_settings({"AUTO_REFRESH_SECONDS": bad})

    def test_whitespace_namespace_trimmed(self):
        settings = load_settings({"DEFAULT_NAMESPACE": "  demo-app  "})
        self.assertEqual(settings.default_namespace, "demo-app")

    def test_restart_namespace_default_and_override(self):
        self.assertEqual(load_settings({}).restart_namespace, "demo-app")
        settings = load_settings({"RESTART_NAMESPACE": "  demo-app  "})
        self.assertEqual(settings.restart_namespace, "demo-app")


if __name__ == "__main__":
    unittest.main()
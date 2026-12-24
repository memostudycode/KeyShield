"""Coverage evaluation tests for common AI development file types (#25).

Uses only synthetic, clearly fake key-shaped values matching `test_monitor.py`.
Documents current detector (`check_file_for_secrets`) vs directory monitor
(`scan_current_directory` / `_SCAN_EXTENSIONS`) behavior without prematurely
expanding `_SCAN_EXTENSIONS`.
"""

import tempfile
from pathlib import Path
import unittest

from app.monitor import _SCAN_EXTENSIONS, check_file_for_secrets, scan_current_directory

FAKE_OPENAI_BODY = "A1b2C3d4E5f6G7h8I9j0KlMn"  # 24 chars, synthetic


class TestAiFileTypeCoverage(unittest.TestCase):
    def _cases(self) -> list[tuple[str, str, str]]:
        key = f"sk-{FAKE_OPENAI_BODY}"
        return [
            (".env", f"OPENAI_API_KEY={key}\n", "OPENAI_API_KEY=example-placeholder\n"),
            (".sh", f'export OPENAI_API_KEY="{key}"\n', 'export APP_ENV="development"\n'),
            (".tf", f'variable "api_key" {{ default = "{key}" }}\n', 'variable "region" { default = "eu-west-1" }\n'),
            (".properties", f"openai.api.key={key}\n", "app.name=my-service\n"),
            (".sql", f"INSERT INTO cfg(k, v) VALUES ('openai', '{key}');\n", "SELECT id, name FROM users;\n"),
        ]

    def test_detector_matches_synthetic_key_and_ignores_clean_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for ext, dirty_content, clean_content in self._cases():
                with self.subTest(extension=ext):
                    dirty = Path(tmp) / f"sample_dirty{ext}"
                    clean = Path(tmp) / f"sample_clean{ext}"
                    dirty.write_text(dirty_content, encoding="utf-8")
                    clean.write_text(clean_content, encoding="utf-8")

                    findings = check_file_for_secrets(str(dirty))
                    self.assertIsNotNone(findings)
                    self.assertEqual(len(findings), 1)
                    self.assertEqual(findings[0].provider, "openai")
                    self.assertEqual(check_file_for_secrets(str(clean)), [])

    def test_directory_monitor_currently_excludes_unevaluated_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for ext, dirty_content, _ in self._cases():
                with self.subTest(extension=ext):
                    self.assertNotIn(ext, _SCAN_EXTENSIONS)
                    target = Path(tmp) / f"sample{ext}"
                    target.write_text(dirty_content, encoding="utf-8")

            context = scan_current_directory(tmp)
            # Currently None because none of the 5 extensions are in _SCAN_EXTENSIONS yet.
            self.assertIsNone(context)


if __name__ == "__main__":
    unittest.main()

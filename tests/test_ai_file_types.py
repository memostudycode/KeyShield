"""Coverage evaluation tests for common AI development file types (#25).

Uses only synthetic, clearly fake key-shaped values matching `test_monitor.py`.
Directory scans recognize dotenv files by name, independently of file extensions.
"""

import tempfile
from pathlib import Path
import unittest

from app.monitor import check_file_for_secrets, scan_current_directory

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

    def test_directory_scan_detects_dotenv_files(self) -> None:
        for name in (".env", ".env.local"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp).resolve() / name
                target.write_text(f"OPENAI_API_KEY=sk-{FAKE_OPENAI_BODY}\n", encoding="utf-8")

                context = scan_current_directory(tmp)
                self.assertIsNotNone(context)
                self.assertEqual(context.affected_files, {str(target)})
                self.assertEqual([finding.provider for finding in context.secrets_found], ["openai"])

    def test_directory_scan_ignores_unsupported_suffixes(self) -> None:
        # sample.env has an .env suffix but does not match the dotenv naming rule.
        for ext, dirty_content, _ in self._cases():
            name = f"sample{ext}"
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / name).write_text(dirty_content, encoding="utf-8")
                self.assertIsNone(scan_current_directory(tmp))


if __name__ == "__main__":
    unittest.main()

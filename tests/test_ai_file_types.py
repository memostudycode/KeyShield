"""Coverage evaluation tests for common AI development file types (#25).

Uses only synthetic, clearly fake key-shaped values matching `test_monitor.py`.

Documents current detector (`check_file_for_secrets`) vs directory monitor
(`scan_current_directory`) behavior without prematurely expanding supported
extensions.
"""

import tempfile

from pathlib import Path

import unittest

from app.monitor import check_file_for_secrets, scan_current_directory

FAKE_OPENAI_BODY = "A1b2C3d4E5f6G7h8I9j0KlMn"  # 24 chars, synthetic


class TestAiFileTypeCoverage(unittest.TestCase):
    def _cases(self) -> list[tuple[str, str, str]]:
        """Extensions that are NOT specially handled by scan_current_directory."""
        key = f"sk-{FAKE_OPENAI_BODY}"
        return [
            (".sh", f'export OPENAI_API_KEY="{key}"\n', 'export APP_ENV="development"\n'),
            (".tf", f'variable "api_key" {{ default = "{key}" }}\n', 'variable "region" { default = "eu-west-1" }\n'),
            (".properties", f"openai.api.key={key}\n", "app.name=my-service\n"),
            (".sql", f"INSERT INTO cfg(k, v) VALUES ('openai', '{key}');\n", "SELECT id, name FROM users;\n"),
        ]

    def _dotenv_cases(self) -> list[tuple[str, str, str]]:
        """Extensions that ARE specially handled by scan_current_directory (.env and .env.*)."""
        key = f"sk-{FAKE_OPENAI_BODY}"
        return [
            (".env", f"OPENAI_API_KEY={key}\n", "OPENAI_API_KEY=example-placeholder\n"),
            (".env.local", f"OPENAI_API_KEY={key}\n", "OPENAI_API_KEY=example-placeholder\n"),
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

    def test_directory_monitor_excludes_unevaluated_extensions(self) -> None:
        """Test that .sh, .tf, .properties, .sql are NOT scanned by scan_current_directory.

        These extensions are not in the hardcoded list in scan_current_directory,
        so files with these extensions should not be detected.
        """
        with tempfile.TemporaryDirectory() as tmp:
            original_cwd = Path.cwd()
            try:
                # Change to the temp directory so scan_current_directory scans it
                Path.cwd().anchor and Path(tmp).chmod(0o755)  # just to ensure it's accessible
                import os
                os.chdir(tmp)

                for ext, dirty_content, _ in self._cases():
                    with self.subTest(extension=ext):
                        # Use a filename that won't match any scanned extension
                        # e.g. sample.sh won't be matched by rglob("*.py"), rglob("*.js"), etc.
                        target = Path(tmp) / f"sample{ext}"
                        target.write_text(dirty_content, encoding="utf-8")

                        context = scan_current_directory()
                        # These extensions are NOT scanned, so no findings expected
                        self.assertIsNone(context)
            finally:
                os.chdir(original_cwd)

    def test_dotenv_files_are_scanned_by_directory_monitor(self) -> None:
        """Test that .env and .env.local files ARE scanned by scan_current_directory.

        The scan_current_directory function explicitly includes ".env" in its
        hardcoded extension list. Files named ".env" or starting with ".env."
        are scanned.
        """
        with tempfile.TemporaryDirectory() as tmp:
            original_cwd = Path.cwd()
            try:
                import os
                os.chdir(tmp)

                for ext, dirty_content, _ in self._dotenv_cases():
                    with self.subTest(extension=ext):
                        # Use the proper dotenv filenames
                        if ext == ".env":
                            target = Path(tmp) / ".env"
                        else:
                            target = Path(tmp) / ".env.local"
                        target.write_text(dirty_content, encoding="utf-8")

                        context = scan_current_directory()
                        # .env and .env.local SHOULD be scanned and findings should be detected
                        self.assertIsNotNone(context)
                        self.assertGreater(len(context.secrets_found), 0)
            finally:
                os.chdir(original_cwd)


if __name__ == "__main__":
    unittest.main()

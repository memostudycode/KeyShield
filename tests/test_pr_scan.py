"""Tests for scanning changed files in pull requests."""

import io
from pathlib import Path
import subprocess
import traceback
from urllib.error import HTTPError

import pytest

import keyshield.github_api as github_api
import keyshield.pr_scan as pr_scan
from keyshield.github_api import PullRequestFile, PullRequestMetadata
from keyshield.pr_scan import MAX_SCAN_FILE_BYTES, main, scan_changed_files

BODY = "A1b2C3d4E5f6G7h8I9j0KlMn"
KEY_PREFIX = "sk-"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return result.stdout.strip()


def _make_repo(tmp_path: Path, files: dict[str, bytes]) -> tuple[Path, str]:
    repo = tmp_path
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "KeyShield Tests")
    if not files:
        files = {".test-base": b"base\n"}
    for name, content in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "base", "-q")
    return repo, _git(repo, "rev-parse", "HEAD")


def _commit_head(repo: Path) -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "pull request changes", "-q")
    return _git(repo, "rev-parse", "HEAD")


def _write(repo: Path, name: str, content: bytes) -> None:
    target = repo / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _api_inventory(repo: Path, base: str, head: str) -> list[PullRequestFile]:
    result = subprocess.run(
        [
            "git",
            "diff",
            "--name-status",
            "-z",
            "--diff-filter=AMR",
            f"{base}...{head}",
            "--",
        ],
        cwd=repo,
        check=True,
        stdout=subprocess.PIPE,
    )
    fields = result.stdout.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    files = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("ascii")
        index += 1
        path_count = 2 if status.startswith("R") else 1
        filename = fields[index + path_count - 1].decode()
        index += path_count
        files.append(
            PullRequestFile(
                filename=filename,
                status=(
                    "renamed" if status.startswith("R")
                    else "added" if status == "A"
                    else "modified"
                ),
                additions=0,
                deletions=0,
                changes=0,
            )
        )
    return files


def _scan_repo(repo: Path, base: str, head: str):
    return scan_changed_files(repo, base, head, _api_inventory(repo, base, head))


def test_scans_added_file_and_reports_line_and_provider(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "added.py", f"API_KEY = '{KEY_PREFIX}{BODY}'\n".encode())
    head = _commit_head(repo)

    findings = _scan_repo(repo, base, head)

    assert [(item.file_path, item.line_number, item.provider) for item in findings] == [
        ("added.py", 1, "openai")
    ]


def test_changed_file_without_secrets_has_no_findings(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "clean.py", b"print('hello')\n")
    head = _commit_head(repo)

    assert _scan_repo(repo, base, head) == []


def test_keyshield_ignore_suppresses_changed_file_finding(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "ignored.py", f"API_KEY = '{KEY_PREFIX}{BODY}'  # keyshield:ignore\n".encode())
    head = _commit_head(repo)

    assert _scan_repo(repo, base, head) == []


def test_deleted_file_is_not_scanned(tmp_path):
    repo, base = _make_repo(tmp_path, {"deleted.py": f"{KEY_PREFIX}{BODY}\n".encode()})
    (repo / "deleted.py").unlink()
    head = _commit_head(repo)

    assert scan_changed_files(
        repo,
        base,
        head,
        [PullRequestFile("deleted.py", "removed", 0, 1, 1)],
    ) == []


def test_renamed_file_is_scanned_at_its_new_path(tmp_path):
    repo, base = _make_repo(
        tmp_path, {"old.py": f"API_KEY = '{KEY_PREFIX}{BODY}'\n".encode()}
    )
    (repo / "old.py").rename(repo / "new.py")
    head = _commit_head(repo)

    findings = _scan_repo(repo, base, head)

    assert [(item.file_path, item.line_number, item.provider) for item in findings] == [
        ("new.py", 1, "openai")
    ]


def test_heavily_modified_rename_is_scanned_as_a_new_file(tmp_path):
    original = "\n".join(f"original_line_{number}" for number in range(80)).encode()
    repo, base = _make_repo(tmp_path, {"old.py": original})
    (repo / "old.py").rename(repo / "new.py")
    changed = f"API_KEY = '{KEY_PREFIX}{BODY}'\n" + "\n".join(
        f"replacement_line_{number}" for number in range(80)
    )
    (repo / "new.py").write_text(changed, encoding="utf-8")
    head = _commit_head(repo)

    findings = _scan_repo(repo, base, head)

    assert [(item.file_path, item.line_number, item.provider) for item in findings] == [
        ("new.py", 1, "openai")
    ]


def test_missing_changed_file_is_skipped(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "missing.py", f"{KEY_PREFIX}{BODY}\n".encode())
    head = _commit_head(repo)
    (repo / "missing.py").unlink()

    assert scan_changed_files(
        repo,
        base,
        head,
        [PullRequestFile("missing.py", "added", 1, 0, 1)],
    ) == []


def test_unsafe_relative_paths_are_skipped(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    outside = tmp_path.parent / f"{tmp_path.name}-outside.txt"
    outside.write_text(f"{KEY_PREFIX}{BODY}\n", encoding="utf-8")
    _write(repo, "ordinary.txt", b"no secrets\n")
    head = _commit_head(repo)

    try:
        findings = scan_changed_files(
            repo,
            base,
            head,
            [
                PullRequestFile("../outside.txt", "added", 1, 0, 1),
                PullRequestFile(r"..\outside.txt", "added", 1, 0, 1),
            ],
        )
    finally:
        outside.unlink(missing_ok=True)

    assert findings == []


def test_symlink_changed_path_is_skipped(tmp_path, monkeypatch):
    repo, base = _make_repo(tmp_path, {})
    target = repo / "link.txt"
    target.write_text(f"{KEY_PREFIX}{BODY}\n", encoding="utf-8")
    head = _commit_head(repo)
    original_is_symlink = Path.is_symlink

    def marked_symlink(path):
        return path == target or original_is_symlink(path)

    monkeypatch.setattr(Path, "is_symlink", marked_symlink)

    assert scan_changed_files(
        repo,
        base,
        head,
        [PullRequestFile("link.txt", "added", 1, 0, 1)],
    ) == []


def test_rejects_target_checkout_not_at_requested_head(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "pr-change.txt", b"first version\n")
    head = _commit_head(repo)
    _write(repo, "later-change.txt", b"not part of the PR head\n")
    _commit_head(repo)

    with pytest.raises(RuntimeError, match="does not match"):
        scan_changed_files(repo, base, head, [])


def test_binary_file_is_not_scanned(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "binary.dat", b"\x01" + f"{KEY_PREFIX}{BODY}".encode())
    head = _commit_head(repo)

    assert _scan_repo(repo, base, head) == []


def test_file_at_size_limit_is_scanned(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}".encode()
    content = key + b"\n" + b"x" * (MAX_SCAN_FILE_BYTES - len(key) - 1)
    assert len(content) == MAX_SCAN_FILE_BYTES
    _write(repo, "limit.txt", content)
    head = _commit_head(repo)

    findings = _scan_repo(repo, base, head)

    assert [(item.line_number, item.provider) for item in findings] == [(1, "openai")]


def test_file_over_size_limit_is_skipped(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}".encode()
    content = key + b"\n" + b"x" * (MAX_SCAN_FILE_BYTES - len(key))
    assert len(content) == MAX_SCAN_FILE_BYTES + 1
    _write(repo, "oversized.txt", content)
    head = _commit_head(repo)

    assert _scan_repo(repo, base, head) == []


def test_reports_multiple_findings_in_one_file(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    content = f"{KEY_PREFIX}{BODY}\nclean\n{KEY_PREFIX}{BODY}\n".encode()
    _write(repo, "multiple.py", content)
    head = _commit_head(repo)

    findings = _scan_repo(repo, base, head)

    assert [(item.line_number, item.provider) for item in findings] == [
        (1, "openai"),
        (3, "openai"),
    ]


def test_pr_api_failure_keeps_credentials_out_of_cli_output(monkeypatch, capsys):
    token = KEY_PREFIX + BODY
    response_key = KEY_PREFIX + BODY[::-1]

    def reject(request, timeout):
        raise HTTPError(request.full_url, 403, response_key, None, io.BytesIO(response_key.encode()))

    monkeypatch.setenv("GITHUB_TOKEN", token)
    monkeypatch.setattr(github_api, "_open_url", reject)
    with pytest.raises(github_api.GitHubAPIError, match="HTTP 403") as raised:
        main(["--repo-owner", "acme", "--repo-name", "widget", "--pull-number", "17"])

    captured = capsys.readouterr()
    output = captured.out + captured.err + "".join(traceback.format_exception(raised.value))
    assert BODY not in output
    assert BODY[::-1] not in output


def test_api_scan_rejects_pull_request_updated_during_inventory_fetch(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "ordinary.txt", b"no secrets\n")
    head = _commit_head(repo)
    metadata = PullRequestMetadata(
        number=17,
        title="Test PR",
        state="open",
        html_url="https://github.com/acme/widget/pull/17",
        base_sha=base,
        head_sha=head,
    )
    updated_metadata = PullRequestMetadata(
        number=17,
        title="Test PR updated",
        state="open",
        html_url="https://github.com/acme/widget/pull/17",
        base_sha=base,
        head_sha="c" * 40,
    )

    class ChangingClient:
        def __init__(self):
            self.metadata_responses = iter([metadata, updated_metadata])

        def get_pull_request(self, owner, repository, pull_number):
            return next(self.metadata_responses)

        def get_pull_request_files(self, owner, repository, pull_number):
            return [PullRequestFile("ordinary.txt", "modified", 1, 0, 1)]

    with pytest.raises(RuntimeError, match="changed while retrieving"):
        pr_scan.scan_pull_request(repo, "acme", "widget", 17, ChangingClient())


def test_cli_output_and_summary_never_include_raw_key(tmp_path, monkeypatch, capsys):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}"
    _write(repo, "file [safe].py", f"API_KEY = '{key}'\n".encode())
    head = _commit_head(repo)
    summary_path = tmp_path / "summary.md"
    monkeypatch.chdir(repo)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))

    inventory = _api_inventory(repo, base, head)
    metadata = PullRequestMetadata(
        number=17,
        title=f"Fake key test {key}",
        state="open",
        html_url="https://github.com/acme/widget/pull/17",
        base_sha=base,
        head_sha=head,
    )

    class FakeClient:
        def get_pull_request(self, owner, repository, pull_number):
            return metadata

        def get_pull_request_files(self, owner, repository, pull_number):
            return inventory

    monkeypatch.setattr(pr_scan, "GitHubClient", lambda _token: FakeClient())
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    exit_code = main(
        [
            "--repo-owner",
            "acme",
            "--repo-name",
            "widget",
            "--pull-number",
            "17",
        ]
    )

    output = capsys.readouterr().out + summary_path.read_text(encoding="utf-8")
    assert exit_code == 1
    assert key not in output
    assert "file [safe].py" in output
    assert "line: 1" in output
    assert "provider: openai" in output
    assert "**Pull request:** #17" in output
    assert "**State:** open" in output
    assert "Changed files:** 1" in output
    assert f"Fake key test {key}" not in output


def test_legacy_cli_remains_compatible_until_workflow_switches_to_api(
    tmp_path, monkeypatch, capsys
):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}"
    _write(repo, "legacy.txt", f"KEY={key}\n".encode())
    head = _commit_head(repo)
    summary_path = tmp_path / "summary.md"
    monkeypatch.chdir(repo)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    exit_code = main(["--base-sha", base, "--head-sha", head])

    output = capsys.readouterr().out + summary_path.read_text(encoding="utf-8")
    assert exit_code == 1
    assert key not in output
    assert "legacy.txt" in output
    assert "provider: openai" in output


def test_untrusted_pr_detector_cannot_weaken_trusted_scanner(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(
        repo,
        "keyshield/detector.py",
        b"raise RuntimeError('untrusted PR detector was executed')\n",
    )
    _write(
        repo,
        "keyshield/pr_scan.py",
        b"raise RuntimeError('untrusted PR scanner was executed')\n",
    )
    key = f"{KEY_PREFIX}{BODY}"
    _write(repo, "config.txt", f"API_KEY={key}\n".encode())
    head = _commit_head(repo)
    metadata = PullRequestMetadata(
        number=17,
        title="Untrusted scanner test",
        state="open",
        html_url="https://github.com/acme/widget/pull/17",
        base_sha=base,
        head_sha=head,
    )

    class FakeClient:
        def get_pull_request(self, owner, repository, pull_number):
            return metadata

        def get_pull_request_files(self, owner, repository, pull_number):
            return [
                PullRequestFile("keyshield/detector.py", "added", 1, 0, 1),
                PullRequestFile("keyshield/pr_scan.py", "added", 1, 0, 1),
                PullRequestFile("config.txt", "added", 1, 0, 1),
            ]

    report = pr_scan.scan_pull_request(repo, "acme", "widget", 17, FakeClient())
    summary = pr_scan._summary(report, "acme", "widget")

    assert [(item.file_path, item.provider) for item in report.findings] == [
        ("config.txt", "openai")
    ]
    assert report.changed_file_count == 3
    assert "untrusted PR detector was executed" not in summary
    assert "untrusted PR scanner was executed" not in summary
    assert key not in summary

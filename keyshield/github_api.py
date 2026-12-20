"""Read-only GitHub REST API client for pull request metadata and files."""

from __future__ import annotations

from dataclasses import dataclass
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError, URLError
from pathlib import PurePosixPath
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

API_BASE_URL = "https://api.github.com"
API_VERSION = "2022-11-28"
PAGE_SIZE = 100
MAX_PULL_REQUEST_FILES = 3000
# Includes patch data returned by GitHub even though the scanner does not use it.
MAX_API_RESPONSE_BYTES = 10 * 1024 * 1024
API_RESPONSE_READ_CHUNK_BYTES = 64 * 1024
_REPOSITORY_PART = re.compile(r"[A-Za-z0-9_.-]+\Z")
_FILE_STATUSES = {"added", "removed", "modified", "renamed"}


class GitHubAPIError(RuntimeError):
    """A safe, non-response-body error from the GitHub API."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class PullRequestMetadata:
    number: int
    title: str
    state: str
    html_url: str
    base_sha: str
    head_sha: str


@dataclass(frozen=True)
class PullRequestFile:
    filename: str
    status: str
    additions: int
    deletions: int
    changes: int
    previous_filename: str | None = None


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "GitHub API redirects are disabled", headers, fp)


def _open_url(request: Request, timeout: float):
    return build_opener(_RejectRedirects()).open(request, timeout=timeout)


class GitHubClient:
    """Minimal read-only client using an Actions-provided token."""

    def __init__(self, token: str, timeout: float = 20.0) -> None:
        if (
            not token
            or token != token.strip()
            or not token.isascii()
            or any(ord(character) < 33 or ord(character) > 126 for character in token)
        ):
            raise ValueError("A GitHub token is required")
        self._token = token
        self._timeout = timeout

    def get_pull_request(
        self, owner: str, repository: str, pull_number: int
    ) -> PullRequestMetadata:
        path = self._pull_request_path(owner, repository, pull_number)
        payload = self._get_json(path)
        try:
            return PullRequestMetadata(
                number=self._required_int(payload, "number"),
                title=self._required_str(payload, "title"),
                state=self._required_str(payload, "state"),
                html_url=self._required_str(payload, "html_url"),
                base_sha=self._required_nested_str(payload, "base", "sha"),
                head_sha=self._required_nested_str(payload, "head", "sha"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise GitHubAPIError("GitHub returned invalid pull request metadata") from exc

    def get_pull_request_files(
        self, owner: str, repository: str, pull_number: int
    ) -> list[PullRequestFile]:
        path = f"{self._pull_request_path(owner, repository, pull_number)}/files"
        files: list[PullRequestFile] = []
        seen_filenames: set[str] = set()
        page = 1
        while len(files) < MAX_PULL_REQUEST_FILES:
            payload = self._get_json(
                f"{path}?{urlencode({'per_page': PAGE_SIZE, 'page': page})}"
            )
            if not isinstance(payload, list) or len(payload) > PAGE_SIZE:
                raise GitHubAPIError("GitHub returned an invalid pull request file list")
            try:
                page_files = [self._parse_file(item) for item in payload]
            except (KeyError, TypeError, ValueError):
                raise GitHubAPIError("GitHub returned invalid pull request file data") from None
            for file_entry in page_files:
                if file_entry.filename in seen_filenames:
                    raise GitHubAPIError("GitHub returned a duplicate pull request filename")
                seen_filenames.add(file_entry.filename)
            files.extend(page_files[: MAX_PULL_REQUEST_FILES - len(files)])
            if len(files) >= MAX_PULL_REQUEST_FILES:
                raise GitHubAPIError(
                    "GitHub changed-file inventory reached the 3,000-file limit"
                )
            if len(payload) < PAGE_SIZE:
                break
            page += 1
        return files

    def _get_json(self, path: str) -> object:
        request = Request(
            f"{API_BASE_URL}{path}",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self._token}",
                "User-Agent": "KeyShield",
                "X-GitHub-Api-Version": API_VERSION,
            },
            method="GET",
        )
        request_error: GitHubAPIError | None = None
        try:
            with _open_url(request, timeout=self._timeout) as response:
                body = self._read_response(response)
        except HTTPError as exc:
            status_code = exc.code
            close_failed = False
            try:
                exc.close()
            except Exception:
                close_failed = True
            request_error = (
                GitHubAPIError("GitHub API error response could not be closed")
                if close_failed
                else GitHubAPIError(
                    f"GitHub API request failed with HTTP {status_code}",
                    status_code=status_code,
                )
            )
        except (TimeoutError, URLError, OSError, HTTPException, ValueError):
            request_error = GitHubAPIError(
                "GitHub API request failed due to a network or protocol error"
            )
        if request_error is not None:
            raise request_error

        malformed_json = False
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            malformed_json = True
        if malformed_json:
            raise GitHubAPIError("GitHub API returned invalid JSON")
        return payload

    @staticmethod
    def _read_response(response) -> bytes:
        raw_content_length = response.headers.get("Content-Length")
        expected_length = None
        if raw_content_length is not None:
            if (
                not isinstance(raw_content_length, str)
                or not raw_content_length.isascii()
                or not raw_content_length.isdigit()
            ):
                raise GitHubAPIError("GitHub API response had an invalid Content-Length")
            expected_length = int(raw_content_length)
            if expected_length > MAX_API_RESPONSE_BYTES:
                raise GitHubAPIError("GitHub API response exceeded the 10 MiB size limit")

        body = bytearray()
        while True:
            remaining = MAX_API_RESPONSE_BYTES + 1 - len(body)
            read_size = min(API_RESPONSE_READ_CHUNK_BYTES, remaining)
            if expected_length is not None:
                read_size = min(read_size, expected_length - len(body) + 1)
            chunk = response.read(read_size)
            if not chunk:
                if expected_length is not None and len(body) != expected_length:
                    raise GitHubAPIError(
                        "GitHub API response length did not match Content-Length"
                    )
                return bytes(body)
            body.extend(chunk)
            if len(body) > MAX_API_RESPONSE_BYTES:
                raise GitHubAPIError("GitHub API response exceeded the 10 MiB size limit")
            if expected_length is not None and len(body) > expected_length:
                raise GitHubAPIError(
                    "GitHub API response length did not match Content-Length"
                )

    @staticmethod
    def _pull_request_path(owner: str, repository: str, pull_number: int) -> str:
        if (
            owner in {".", ".."}
            or repository in {".", ".."}
            or not _REPOSITORY_PART.fullmatch(owner)
            or not _REPOSITORY_PART.fullmatch(repository)
        ):
            raise ValueError("Repository owner and name must be path components")
        if type(pull_number) is not int or pull_number < 1:
            raise ValueError("Pull request number must be a positive integer")
        return (
            f"/repos/{quote(owner, safe='')}/{quote(repository, safe='')}"
            f"/pulls/{pull_number}"
        )

    @staticmethod
    def _required_str(payload: dict[str, object], key: str) -> str:
        value = payload[key]
        if not isinstance(value, str):
            raise TypeError(key)
        return value

    @classmethod
    def _required_nested_str(
        cls, payload: dict[str, object], parent: str, key: str
    ) -> str:
        nested = payload[parent]
        if not isinstance(nested, dict):
            raise TypeError(parent)
        return cls._required_str(nested, key)

    @staticmethod
    def _required_int(payload: dict[str, object], key: str) -> int:
        value = payload[key]
        if type(value) is not int:
            raise TypeError(key)
        return value

    @classmethod
    def _parse_file(cls, payload: object) -> PullRequestFile:
        if not isinstance(payload, dict):
            raise TypeError("file entry")
        filename = cls._required_str(payload, "filename")
        status = cls._required_str(payload, "status")
        previous_filename = None
        cls._validate_filename(filename)
        if status == "renamed":
            previous_filename = cls._required_str(payload, "previous_filename")
            cls._validate_filename(previous_filename)
            if previous_filename == filename:
                raise ValueError("rename paths")
        elif "previous_filename" in payload:
            raise ValueError("previous filename")
        additions = cls._required_int(payload, "additions")
        deletions = cls._required_int(payload, "deletions")
        changes = cls._required_int(payload, "changes")
        if status not in _FILE_STATUSES:
            raise ValueError("status")
        if min(additions, deletions, changes) < 0 or changes != additions + deletions:
            raise ValueError("file change counts")
        return PullRequestFile(
            filename, status, additions, deletions, changes, previous_filename
        )

    @staticmethod
    def _validate_filename(filename: str) -> None:
        path = PurePosixPath(filename)
        if (
            not filename
            or "\0" in filename
            or "\\" in filename
            or path.is_absolute()
            or not path.parts
            or ".." in path.parts
        ):
            raise ValueError("filename")

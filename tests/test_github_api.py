"""Tests for the read-only GitHub REST API client."""

import io
import json
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

import pytest

import keyshield.github_api as github_api
from keyshield.github_api import GitHubAPIError, GitHubClient


class FakeResponse:
    def __init__(self, payload: object, content_length: int | None = None) -> None:
        self.body = json.dumps(payload).encode()
        if content_length is None:
            content_length = len(self.body)
        self.headers = {"Content-Length": str(content_length)}
        self.offset = 0
        self.read_sizes = []
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()
        return None

    def close(self):
        self.closed = True

    def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        if size < 0:
            size = len(self.body) - self.offset
        chunk = self.body[self.offset : self.offset + size]
        self.offset += len(chunk)
        return chunk


def _pr_payload() -> dict[str, object]:
    return {
        "number": 17,
        "title": "A test pull request",
        "state": "open",
        "html_url": "https://github.com/acme/widget/pull/17",
        "base": {"sha": "a" * 40},
        "head": {"sha": "b" * 40},
    }


def _file_payload(
    filename: str,
    status: str = "modified",
    previous_filename: str | None = None,
) -> dict[str, object]:
    additions = 0 if status == "removed" else 2
    deletions = 0 if status == "added" else 1
    payload = {
        "filename": filename,
        "status": status,
        "additions": additions,
        "deletions": deletions,
        "changes": additions + deletions,
    }
    if previous_filename is not None:
        payload["previous_filename"] = previous_filename
    return payload


def test_get_pull_request_returns_metadata_and_sends_bearer_auth(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append((request, timeout))
        return FakeResponse(_pr_payload())

    monkeypatch.setattr(github_api, "_open_url", fake_urlopen)

    metadata = GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    request, timeout = seen[0]
    assert metadata.number == 17
    assert metadata.title == "A test pull request"
    assert metadata.base_sha == "a" * 40
    assert metadata.head_sha == "b" * 40
    assert request.full_url == "https://api.github.com/repos/acme/widget/pulls/17"
    assert request.get_header("Authorization") == "Bearer test-token"
    assert request.get_header("Accept") == "application/vnd.github+json"
    assert request.get_header("X-github-api-version") == github_api.API_VERSION
    assert timeout == 20.0
    assert request.get_method() == "GET"


def test_fork_pull_request_is_queried_through_base_repository(monkeypatch):
    payload = _pr_payload()
    payload["base"]["repo"] = {"full_name": "acme/widget"}
    payload["head"]["repo"] = {"full_name": "contributor/widget-fork"}
    requests = []

    def fake_open(request, timeout):
        requests.append(request)
        return FakeResponse(payload)

    monkeypatch.setattr(github_api, "_open_url", fake_open)

    metadata = GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    assert metadata.head_sha == "b" * 40
    assert requests[0].full_url == "https://api.github.com/repos/acme/widget/pulls/17"


def test_get_pull_request_files_fetches_all_pages(monkeypatch):
    seen_urls = []
    responses = [
        [_file_payload(f"src/file-{index}.py") for index in range(github_api.PAGE_SIZE)],
        [_file_payload("src/final.py", "renamed", "src/original.py")],
    ]

    def fake_urlopen(request, timeout):
        seen_urls.append(request.full_url)
        return FakeResponse(responses.pop(0))

    monkeypatch.setattr(github_api, "_open_url", fake_urlopen)

    files = GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)

    assert len(files) == 101
    assert files[-1].filename == "src/final.py"
    assert files[-1].status == "renamed"
    assert files[-1].previous_filename == "src/original.py"
    assert parse_qs(urlparse(seen_urls[0]).query) == {"per_page": ["100"], "page": ["1"]}
    assert parse_qs(urlparse(seen_urls[1]).query) == {"per_page": ["100"], "page": ["2"]}


def test_all_documented_file_statuses_are_accepted(monkeypatch):
    payload = [
        _file_payload("added.txt", "added"),
        _file_payload("removed.txt", "removed"),
        _file_payload("modified.txt", "modified"),
        _file_payload("new-name.txt", "renamed", "old-name.txt"),
    ]
    monkeypatch.setattr(
        github_api,
        "_open_url",
        lambda _request, timeout: FakeResponse(payload),
    )

    files = GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)

    assert [entry.status for entry in files] == [
        "added",
        "removed",
        "modified",
        "renamed",
    ]


def test_redirect_is_rejected_without_following_or_forwarding_token(monkeypatch):
    response = FakeResponse(_pr_payload())
    opened_requests = []

    class RedirectingOpener:
        def __init__(self, handler):
            self.handler = handler

        def open(self, request, timeout):
            opened_requests.append(request)
            return self.handler.redirect_request(
                request,
                response,
                302,
                "Found",
                {},
                "https://attacker.invalid/collect",
            )

    def fake_build_opener(handler):
        assert isinstance(handler, github_api._RejectRedirects)
        return RedirectingOpener(handler)

    monkeypatch.setattr(github_api, "build_opener", fake_build_opener)

    with pytest.raises(GitHubAPIError, match="HTTP 302") as raised:
        GitHubClient("synthetic-auth-token").get_pull_request("acme", "widget", 17)

    assert len(opened_requests) == 1
    assert opened_requests[0].full_url.startswith("https://api.github.com/")
    assert response.closed
    assert "synthetic-auth-token" not in str(raised.value)
    assert raised.value.__context__ is None


def test_get_pull_request_files_fails_closed_at_api_limit(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        page = int(parse_qs(urlparse(request.full_url).query)["page"][0])
        payload = [
            _file_payload(f"file-{page}-{index}.txt")
            for index in range(github_api.PAGE_SIZE)
        ]
        return FakeResponse(payload)

    monkeypatch.setattr(github_api, "_open_url", fake_urlopen)

    with pytest.raises(GitHubAPIError, match="reached the 3,000-file limit"):
        GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)

    assert len(calls) == github_api.MAX_PULL_REQUEST_FILES // github_api.PAGE_SIZE


def test_pagination_http_error_fails_closed_without_response_body_or_token(monkeypatch):
    calls = []
    private_body = b"response must not escape"
    response_body = io.BytesIO(private_body)

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        page = int(parse_qs(urlparse(request.full_url).query)["page"][0])
        if page == 1:
            return FakeResponse(
                [_file_payload(f"file-{index}.txt") for index in range(github_api.PAGE_SIZE)]
            )
        raise HTTPError(
            request.full_url,
            403,
            "request failed",
            hdrs=None,
            fp=response_body,
        )

    monkeypatch.setattr(github_api, "_open_url", fake_urlopen)

    with pytest.raises(GitHubAPIError, match="HTTP 403") as raised:
        GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)

    assert len(calls) == 2
    assert "test-token" not in str(raised.value)
    assert private_body.decode() not in str(raised.value)
    assert raised.value.__context__ is None
    assert response_body.closed


def test_response_at_size_limit_is_read_incrementally(monkeypatch):
    payload = _pr_payload()
    response = FakeResponse(payload)
    body_length = len(response.body)
    monkeypatch.setattr(github_api, "MAX_API_RESPONSE_BYTES", body_length)
    monkeypatch.setattr(github_api, "API_RESPONSE_READ_CHUNK_BYTES", 7)
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    metadata = GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    assert metadata.number == 17
    assert len(response.read_sizes) > 1
    assert all(0 < size <= 7 for size in response.read_sizes)
    assert response.offset == body_length


def test_response_without_content_length_uses_json_validation(monkeypatch):
    response = FakeResponse(_pr_payload())
    response.headers = {}
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    metadata = GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    assert metadata.number == 17


def test_truncated_content_length_response_fails_closed(monkeypatch):
    response = FakeResponse(_pr_payload(), content_length=len(FakeResponse(_pr_payload()).body) + 1)
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    with pytest.raises(GitHubAPIError, match="did not match Content-Length") as raised:
        GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    assert response.offset == len(response.body)
    assert raised.value.__context__ is None


def test_response_larger_than_content_length_fails_closed(monkeypatch):
    response = FakeResponse(_pr_payload())
    response.headers["Content-Length"] = str(len(response.body) - 1)
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    with pytest.raises(GitHubAPIError, match="did not match Content-Length"):
        GitHubClient("test-token").get_pull_request("acme", "widget", 17)


def test_oversized_file_list_response_fails_instead_of_looking_empty(monkeypatch):
    response = FakeResponse([])
    monkeypatch.setattr(github_api, "MAX_API_RESPONSE_BYTES", len(response.body) - 1)
    monkeypatch.setattr(github_api, "API_RESPONSE_READ_CHUNK_BYTES", 1)
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    with pytest.raises(GitHubAPIError, match="size limit") as raised:
        GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)

    assert response.offset == 0
    assert "test-token" not in str(raised.value)
    assert response.body.decode() not in str(raised.value)


@pytest.mark.parametrize("status_code", [403, 404, 429, 500])
def test_http_errors_are_reported_without_response_body_or_token(monkeypatch, status_code):
    body = b"private response content"
    response_body = io.BytesIO(body)

    def fake_urlopen(_request, timeout):
        raise HTTPError(
            "https://api.github.com/repos/acme/widget/pulls/17",
            status_code,
            "request failed",
            hdrs=None,
            fp=response_body,
        )

    monkeypatch.setattr(github_api, "_open_url", fake_urlopen)

    with pytest.raises(GitHubAPIError) as raised:
        GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    assert raised.value.status_code == status_code
    assert "test-token" not in str(raised.value)
    assert body.decode() not in str(raised.value)
    assert raised.value.__context__ is None
    assert response_body.closed


def test_http_error_response_close_failure_is_sanitized(monkeypatch):
    class BrokenCloseResponse:
        def close(self):
            raise ValueError("synthetic response body")

    response_body = BrokenCloseResponse()

    def fake_open(_request, timeout):
        raise HTTPError(
            "https://api.github.com/repos/acme/widget/pulls/17",
            503,
            "request failed",
            hdrs=None,
            fp=response_body,
        )

    monkeypatch.setattr(github_api, "_open_url", fake_open)

    with pytest.raises(GitHubAPIError, match="could not be closed") as raised:
        GitHubClient("synthetic-auth-token").get_pull_request("acme", "widget", 17)

    assert "synthetic-auth-token" not in str(raised.value)
    assert "synthetic response body" not in str(raised.value)
    assert raised.value.__context__ is None


def test_network_errors_have_safe_messages(monkeypatch):
    def fake_urlopen(_request, timeout):
        raise URLError("private network detail")

    monkeypatch.setattr(github_api, "_open_url", fake_urlopen)

    with pytest.raises(GitHubAPIError, match="network or protocol error") as raised:
        GitHubClient("test-token").get_pull_request("acme", "widget", 17)

    assert "private network detail" not in str(raised.value)
    assert raised.value.__context__ is None


@pytest.mark.parametrize(
    "read_error",
    [
        ValueError("invalid chunk size: synthetic-response-body"),
        IncompleteRead(b"synthetic-response-body", 12),
    ],
)
def test_protocol_read_errors_are_sanitized_without_exception_context(
    monkeypatch, read_error
):
    token = "synthetic-auth-token"

    class BrokenResponse:
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _size):
            raise read_error

    monkeypatch.setattr(
        github_api,
        "_open_url",
        lambda _request, timeout: BrokenResponse(),
    )

    with pytest.raises(GitHubAPIError, match="network or protocol error") as raised:
        GitHubClient(token).get_pull_request("acme", "widget", 17)

    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None
    assert token not in str(raised.value)
    assert "synthetic-response-body" not in str(raised.value)


def test_malformed_json_is_sanitized_without_exception_context(monkeypatch):
    response = FakeResponse({})
    response.body = b'{"value": "synthetic-response-body"'
    response.headers["Content-Length"] = str(len(response.body))
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    with pytest.raises(GitHubAPIError, match="invalid JSON") as raised:
        GitHubClient("synthetic-auth-token").get_pull_request("acme", "widget", 17)

    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None
    assert "synthetic-auth-token" not in str(raised.value)
    assert "synthetic-response-body" not in str(raised.value)


def test_malformed_metadata_and_files_are_rejected(monkeypatch):
    responses = [
        {"number": "17"},
        [{"filename": "file.txt", "status": "modified"}],
    ]
    monkeypatch.setattr(
        github_api,
        "_open_url",
        lambda _request, timeout: FakeResponse(responses.pop(0)),
    )
    client = GitHubClient("test-token")

    with pytest.raises(GitHubAPIError, match="invalid pull request metadata"):
        client.get_pull_request("acme", "widget", 17)
    with pytest.raises(GitHubAPIError, match="invalid pull request file data"):
        client.get_pull_request_files("acme", "widget", 17)


@pytest.mark.parametrize(
    ("filename", "status"),
    [
        ("", "added"),
        ("../outside.txt", "added"),
        ("/absolute.txt", "added"),
        (r"..\outside.txt", "added"),
        ("file.txt", "copied"),
        ("file.txt", "unknown"),
    ],
)
def test_invalid_filenames_and_statuses_fail_inventory(
    monkeypatch, filename, status
):
    monkeypatch.setattr(
        github_api,
        "_open_url",
        lambda _request, timeout: FakeResponse([_file_payload(filename, status)]),
    )

    with pytest.raises(GitHubAPIError, match="invalid pull request file data"):
        GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)


def test_duplicate_filename_across_pages_fails_inventory(monkeypatch):
    responses = [
        [_file_payload(f"src/file-{index}.py") for index in range(github_api.PAGE_SIZE)],
        [_file_payload("src/file-0.py", "renamed", "src/old-file-0.py")],
    ]

    monkeypatch.setattr(
        github_api,
        "_open_url",
        lambda _request, timeout: FakeResponse(responses.pop(0)),
    )

    with pytest.raises(GitHubAPIError, match="duplicate pull request filename"):
        GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)


def test_renamed_file_requires_and_validates_both_paths(monkeypatch):
    response = FakeResponse(
        [_file_payload("new/file.txt", "renamed", "old/file.txt")]
    )
    monkeypatch.setattr(github_api, "_open_url", lambda _request, timeout: response)

    files = GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)

    assert files[0].filename == "new/file.txt"
    assert files[0].previous_filename == "old/file.txt"


@pytest.mark.parametrize(
    "previous_filename",
    [None, "", "../outside.txt", "/absolute.txt", r"..\outside.txt", "new/file.txt"],
)
def test_renamed_file_with_invalid_old_path_fails_inventory(
    monkeypatch, previous_filename
):
    payload = _file_payload("new/file.txt", "renamed", previous_filename)
    if previous_filename is None:
        payload.pop("previous_filename", None)
    monkeypatch.setattr(
        github_api,
        "_open_url",
        lambda _request, timeout: FakeResponse([payload]),
    )

    with pytest.raises(GitHubAPIError, match="invalid pull request file data"):
        GitHubClient("test-token").get_pull_request_files("acme", "widget", 17)


@pytest.mark.parametrize(
    ("owner", "repository", "pull_number"),
    [
        ("bad/owner", "widget", 17),
        ("acme", "../widget", 17),
        ("acme", "widget", 0),
        ("acme", "widget", True),
    ],
)
def test_invalid_repository_and_pull_request_arguments_are_rejected(
    owner, repository, pull_number
):
    client = GitHubClient("test-token")

    with pytest.raises(ValueError):
        client.get_pull_request(owner, repository, pull_number)


def test_empty_token_is_rejected():
    with pytest.raises(ValueError, match="token is required"):
        GitHubClient(" ")

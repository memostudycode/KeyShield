"""KeyShield FastAPI service: a tiny web UI and a JSON masking endpoint."""

from __future__ import annotations

import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from keyshield.detector import get_supported_providers, scan
from keyshield.git_index import GitIndexError
from app.monitor import check_git_staged_files, scan_current_directory

# Large enough for pasted logs/configs, small enough to stop abuse of a demo box.
MAX_INPUT_CHARS = 100_000

STATIC_DIR = Path(__file__).parent / "static"
SCAN_ROOT = Path(
    os.environ.get("KEYSHIELD_SCAN_ROOT", Path(__file__).resolve().parent.parent)
).resolve()

app = FastAPI(title="KeyShield", version="0.1.0")


def web_main() -> None:
    """Default to KeyShield while preserving Uvicorn's CLI options and explicit APP."""
    import uvicorn

    uvicorn.main(default_map={"app": "app.main:app"})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request,
    _exc: RequestValidationError,
) -> JSONResponse:
    """Return a generic validation error without reflecting submitted input."""
    return JSONResponse(status_code=422, content={"detail": "Invalid request."})


class MaskRequest(BaseModel):
    text: str = Field(..., max_length=MAX_INPUT_CHARS)


class FindingOut(BaseModel):
    type: str
    start: int
    end: int
    masked: str


class MaskResponse(BaseModel):
    masked_text: str
    count: int
    findings: list[FindingOut]


class ProviderInfo(BaseModel):
    provider: str
    prefix: str
    example: str


class SecretFindingOut(BaseModel):
    file_path: str
    provider: str
    masked_value: str
    line_number: int | None = None


class WarningContextOut(BaseModel):
    operation: str
    secrets_found: list[SecretFindingOut]
    affected_files: list[str]
    skipped_files: list[str] = Field(default_factory=list)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/mask", response_model=MaskResponse)
def mask(req: MaskRequest) -> MaskResponse:
    # The input is never logged or stored: it may contain live secrets.
    try:
        masked_text, findings = scan(req.text)
        return MaskResponse(
            masked_text=masked_text,
            count=len(findings),
            findings=[FindingOut(**asdict(f)) for f in findings],
        )
    except Exception:
        # Detector and model validation errors may include the submitted text.
        raise HTTPException(status_code=500, detail="Could not mask input.") from None


@app.get("/api/providers", response_model=list[ProviderInfo])
def list_providers() -> list[ProviderInfo]:
    """List all supported API key providers and their patterns."""
    providers = get_supported_providers()
    return [ProviderInfo(**p) for p in providers]


@app.get("/api/monitor/git", response_model=WarningContextOut | dict)
def check_git() -> dict:
    """Check staged Git blobs for secrets before commit."""
    try:
        context = check_git_staged_files(SCAN_ROOT)
    except GitIndexError as exc:
        raise HTTPException(status_code=503, detail="Could not read the Git index.") from exc
    if context:
        return WarningContextOut(
            operation=context.operation,
            secrets_found=[SecretFindingOut(**asdict(s)) for s in context.secrets_found],
            affected_files=sorted(context.affected_files),
            skipped_files=sorted(context.skipped_files),
        )
    return {"status": "safe", "message": "No secrets found in staged files"}


@app.get("/api/monitor/scan", response_model=WarningContextOut | dict)
def scan_directory() -> dict:
    """Scan current directory for secrets."""
    context = scan_current_directory(SCAN_ROOT)
    if context:
        return WarningContextOut(
            operation=context.operation,
            secrets_found=[SecretFindingOut(**asdict(s)) for s in context.secrets_found],
            affected_files=sorted(context.affected_files),
            skipped_files=sorted(context.skipped_files),
        )
    return {"status": "safe", "message": "No secrets found in directory"}

"""Secret detection and masking for KeyShield.

Detects API keys from multiple LLM providers and replaces the secret body with
``****`` while keeping the prefix, so users can still see *what kind* of key
was redacted.
"""

from __future__ import annotations

from collections import Counter
import math
import re
from dataclasses import dataclass

MASK = "****"

# General token bodies are alphanumeric, long, and high-entropy. Provider-specific
# formats below add stricter length and character constraints where known.
_MIN_BODY_LEN = 20
_MIN_BODY_ENTROPY = 3.5
_BODY = rf"[A-Za-z0-9]{{{_MIN_BODY_LEN},}}"

# Provider patterns. Format: (prefix_pattern, provider_name, display_prefix)
# IMPORTANT: Longer prefixes must come before shorter ones (e.g., sk-ant- before sk-)
_PROVIDER_PATTERNS = [
    # Anthropic Claude (validated format; handled by its dedicated pattern)
    (r"sk-ant-api03-", "anthropic", "sk-ant-api03-"),
    # OpenRouter (must come before sk-)
    (r"sk-or-v1-", "openrouter", "sk-or-v1-"),
    # OpenAI project keys (must come before sk-)
    (r"sk-proj-", "openai", "sk-proj-"),
    # OpenAI
    (r"sk-", "openai", "sk-"),
    # Groq
    (r"gsk_", "groq", "gsk_"),
    # xAI
    (r"xai-", "xai", "xai-"),
    # Fireworks AI
    (r"fw_", "fireworks", "fw_"),
    # Tavily
    (r"tvly-", "tavily", "tvly-"),
    # Google AI / Gemini
    (r"AIza", "google", "AIza"),
    # Cohere tokens are unprefixed and require an API-key context.
    (r"CO_API_KEY=", "cohere", ""),
    # Hugging Face
    (r"hf_", "huggingface", "hf_"),
    # Mistral AI
    (r"md-", "mistral", "md-"),
    # Together AI
    (r"together_", "together", "together_"),
    # Perplexity
    (r"pplx-", "perplexity", "pplx-"),
    # Replicate
    (r"r8_", "replicate", "r8_"),
]

# Build combined regex pattern from all providers
_PREFIX_CHOICES = "|".join(
    prefix
    for prefix, _, _ in _PROVIDER_PATTERNS
    if prefix not in {r"AIza", r"sk-ant-api03-", r"CO_API_KEY="}
)
_KEY_PATTERN = re.compile(
    rf"(?<![A-Za-z0-9_-])(?P<prefix>{_PREFIX_CHOICES})(?P<body>{_BODY})(?![A-Za-z0-9_-])"
)
_ANTHROPIC_KEY_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_-])(?P<prefix>sk-ant-api03-)"
    r"(?P<body>[A-Za-z0-9_-]{93}AA)(?![A-Za-z0-9_-])"
)
_GOOGLE_KEY_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_-])(?P<prefix>AIza)(?P<body>[A-Za-z0-9_-]{35})(?![A-Za-z0-9_-])"
)
_COHERE_KEY_PATTERN = re.compile(
    r'''(?i)[\w.-]{0,50}?(?:cohere|CO_API_KEY)(?:[ \t\w.-]{0,20})'''
    r'''[\s'"]{0,3}(?:=|>|:{1,3}=|\|\||:|=>|\?=|,)[\x60'"\s=]{0,5}'''
    r'''(?P<body>[A-Za-z0-9]{40})(?![A-Za-z0-9])'''
)
_EXACT_BODY_LENGTHS = {"hf_": 34, "r8_": 37}
_FILE_IGNORE_MARKER = re.compile(r"keyshield:ignore", re.IGNORECASE)

# Map prefixes to provider names for output
_KEY_TYPES = {prefix: provider for prefix, provider, _ in _PROVIDER_PATTERNS}
# Map prefixes to display prefixes for masking
_DISPLAY_PREFIXES = {prefix: display for prefix, _, display in _PROVIDER_PATTERNS}


@dataclass(frozen=True)
class Finding:
    """One detected key. Never contains the raw secret."""

    type: str  # Provider identifier
    start: int  # offset in the ORIGINAL text
    end: int  # exclusive offset in the ORIGINAL text
    masked: str  # e.g. "sk-****"


def _has_key_entropy(body: str) -> bool:
    entropy = 0.0
    for count in Counter(body).values():
        frequency = count / len(body)
        entropy -= frequency * math.log2(frequency)
    return entropy >= _MIN_BODY_ENTROPY


def scan(text: str) -> tuple[str, list[Finding]]:
    """Return ``(masked_text, findings)`` for ``text``.

    Offsets in each finding refer to the original input text.
    """
    if not text:
        return "", []

    findings: list[Finding] = []

    google_matches = [
        match
        for match in _GOOGLE_KEY_PATTERN.finditer(text)
        if _has_key_entropy(match.group("body"))
    ]
    candidate_specs = [
        (match, _KEY_TYPES[match.group("prefix")], _DISPLAY_PREFIXES[match.group("prefix")], False)
        for match in _KEY_PATTERN.finditer(text)
        if len(match.group("body")) == _EXACT_BODY_LENGTHS.get(
            match.group("prefix"), len(match.group("body"))
        )
        and _has_key_entropy(match.group("body"))
    ]
    candidate_specs.extend(
        (match, "anthropic", "sk-ant-api03-", False)
        for match in _ANTHROPIC_KEY_PATTERN.finditer(text)
    )
    candidate_specs.extend(
        (match, "google", "AIza", False) for match in google_matches
    )
    candidate_specs.extend(
        (match, "cohere", "", True)
        for match in _COHERE_KEY_PATTERN.finditer(text)
        if _has_key_entropy(match.group("body"))
    )
    candidate_specs.sort(
        key=lambda item: item[0].start("body") if item[3] else item[0].start("prefix")
    )

    output: list[str] = []
    cursor = 0
    for match, provider, display_prefix, contextual in candidate_specs:
        start = match.start("body") if contextual else match.start("prefix")
        end = match.end("body")
        masked = f"{display_prefix}{MASK}"
        output.append(text[cursor:start])
        output.append(masked)
        findings.append(Finding(type=provider, start=start, end=end, masked=masked))
        cursor = end
    output.append(text[cursor:])
    masked_text = "".join(output)
    return masked_text, findings


def scan_file(text: str) -> tuple[str, list[Finding]]:
    """Scan file text, honoring an explicit per-line suppression comment."""
    masked_text, findings = scan(text)
    if not findings:
        return masked_text, findings

    ignored_lines = {
        line_number
        for line_number, line in enumerate(text.splitlines(keepends=True))
        if _FILE_IGNORE_MARKER.search(line)
    }
    if not ignored_lines:
        return masked_text, findings

    kept = [finding for finding in findings if text.count("\n", 0, finding.start) not in ignored_lines]
    if len(kept) == len(findings):
        return masked_text, findings
    # Restore ignored matches in the output while retaining the original offsets.
    output: list[str] = []
    cursor = 0
    for finding in findings:
        output.append(text[cursor:finding.start])
        line_number = text.count("\n", 0, finding.start)
        output.append(
            text[finding.start:finding.end]
            if line_number in ignored_lines
            else finding.masked
        )
        cursor = finding.end
    output.append(text[cursor:])
    return "".join(output), kept


def get_supported_providers() -> list[dict[str, str]]:
    """Return list of supported API key providers with their patterns.

    Returns a list of dicts with keys: provider, prefix, example.
    """
    return [
        {"provider": provider, "prefix": prefix, "example": f"{prefix}<example>"}
        for prefix, provider, _ in _PROVIDER_PATTERNS
    ]

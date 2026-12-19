"""Compatibility exports for the original application import path."""

from keyshield.detector import (
    MASK,
    Finding,
    get_supported_providers,
    scan,
    scan_file,
)

__all__ = ["MASK", "Finding", "get_supported_providers", "scan", "scan_file"]

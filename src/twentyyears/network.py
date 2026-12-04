from __future__ import annotations

import os


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def enable_system_cert_store() -> bool:
    """Use the operating system trust store unless explicitly disabled.

    Call this at application startup, before importing requests/urllib3.
    """
    enabled = os.getenv("TWENTY_YEARS_USE_SYSTEM_CERT_STORE", "true").strip().lower()
    if enabled in {"0", "false", "no", "off"}:
        return False

    import truststore

    truststore.inject_into_ssl()
    return True


def source_timeout() -> tuple[int, int]:
    """Return (connect timeout, read timeout) for metadata API calls."""
    return (
        _positive_int("SOURCE_CONNECT_TIMEOUT_SECONDS", 10),
        _positive_int("SOURCE_READ_TIMEOUT_SECONDS", 30),
    )


def image_timeout() -> tuple[int, int]:
    """Return (connect timeout, read timeout) for image downloads."""
    return (
        _positive_int("SOURCE_CONNECT_TIMEOUT_SECONDS", 10),
        _positive_int("SOURCE_IMAGE_READ_TIMEOUT_SECONDS", 60),
    )

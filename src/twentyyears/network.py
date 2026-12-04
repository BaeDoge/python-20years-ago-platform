from __future__ import annotations

import os
import warnings


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def ssl_verify() -> bool:
    """Return whether external source TLS certificate verification is enabled."""
    raw = os.getenv("SOURCE_SSL_VERIFY", "true").strip().lower()
    if raw in {"0", "false", "no", "off"}:
        # The application emits one explicit warning; suppress urllib3's repeated
        # per-request warning to keep parallel collection logs readable.
        try:
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        except ImportError:
            pass
        warnings.warn(
            "SOURCE_SSL_VERIFY=false: TLS server certificates and hostnames are NOT verified. "
            "Use only on a trusted network; HTTPS traffic may be intercepted.",
            RuntimeWarning,
            stacklevel=2,
        )
        return False
    if raw in {"1", "true", "yes", "on", ""}:
        return True

    warnings.warn(
        f"Invalid SOURCE_SSL_VERIFY={raw!r}; certificate verification remains enabled.",
        RuntimeWarning,
        stacklevel=2,
    )
    return True


def enable_system_cert_store() -> bool:
    """Use the operating system trust store unless explicitly disabled."""
    enabled = os.getenv("TWENTY_YEARS_USE_SYSTEM_CERT_STORE", "true").strip().lower()
    if enabled in {"0", "false", "no", "off"}:
        return False
    import truststore
    truststore.inject_into_ssl()
    return True


def internet_archive_enabled() -> bool:
    """Allow company networks to disable the provider when its domain is blocked."""
    raw = os.getenv("ENABLE_INTERNET_ARCHIVE", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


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

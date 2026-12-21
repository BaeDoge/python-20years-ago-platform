"""20years-ago content research and card rendering application."""

from pathlib import Path

from dotenv import load_dotenv

# Load the project .env before configuring TLS so the opt-out setting is available.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from .network import enable_system_cert_store

# Run before any source module imports requests/urllib3.
SYSTEM_CERT_STORE_ENABLED = enable_system_cert_store()

__version__ = "0.4.0"

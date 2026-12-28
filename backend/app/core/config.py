"""Load local settings without overriding process environment variables."""

from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]


def load_environment() -> None:
    load_dotenv(BACKEND_DIR / ".env")

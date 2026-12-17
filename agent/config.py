import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)


def _get_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def project_root():
    return PROJECT_ROOT


def data_root():
    custom = os.getenv("AGENT_DATA_DIR", "").strip()
    root = Path(custom) if custom else PROJECT_ROOT / "data"
    root.mkdir(parents=True, exist_ok=True)
    return root


def line_channel_secret():
    return os.getenv("LINE_CHANNEL_SECRET", "").strip()


def line_channel_access_token():
    return os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()


def line_notify_user_id():
    return os.getenv("LINE_NOTIFY_USER_ID", "").strip()


def public_base_url():
    state_file = cloudflared_url_file()
    if state_file.exists():
        try:
            url = state_file.read_text(encoding="utf-8").strip().rstrip("/")
        except OSError:
            url = ""
        if url:
            return url
    value = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if value and value.lower() != "auto":
        return value
    return ""


def auto_reload_enabled():
    return _get_bool("AUTO_RELOAD", False)


def port():
    return _get_int("PORT", 5000)


def tunnel_data_root():
    root = data_root() / "cloudflared"
    root.mkdir(parents=True, exist_ok=True)
    return root


def cloudflared_url_file():
    return tunnel_data_root() / "current_url"


def cloudflared_log_file():
    return tunnel_data_root() / "cloudflared.log"


def tunnel_watchdog_state_file():
    return tunnel_data_root() / "watchdog_state.json"

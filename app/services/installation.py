"""Non-secret installation preferences shared by web and scheduler processes."""
import json
from pathlib import Path
from uuid import uuid4

from app.core.config import settings


def preferences():
    path = Path(settings.contract_dir) / "installation.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_preferences(data):
    root = Path(settings.contract_dir)
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / (uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(root / "installation.json")


def mailbox():
    return preferences().get("inbox") or settings.imap_username


def sender_address():
    return preferences().get("sender") or settings.email_from_address or settings.email_smtp_username


def relay_ready():
    return bool(settings.messaging_relay_url.startswith("https://") and
                settings.messaging_relay_token.get_secret_value())

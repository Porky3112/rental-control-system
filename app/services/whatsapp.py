"""Single-process Baileys bridge. No public HTTP listener or external gateway."""
import asyncio
import json
import os
from pathlib import Path
import shutil

from app.core.config import settings

SCRIPT = Path(__file__).resolve().parents[2] / "whatsapp" / "server.mjs"
_lock = asyncio.Lock()
_child = None


def installed():
    return bool(shutil.which("node") and (SCRIPT.parent / "node_modules/baileys").is_dir())


def stop():
    global _child
    if _child and _child.returncode is None:
        _child.kill()
    _child = None


async def request_bridge(action, sender, **fields):
    global _child
    if action != "ping" and os.getenv("PATCH009_TEST_MODE") == "1":
        return {"state": "paused"}
    if not installed():
        return {"state": "missing"}
    async with _lock:
        try:
            async with asyncio.timeout(25):
                if not _child or _child.returncode is not None:
                    _child = await asyncio.create_subprocess_exec(
                        "node", str(SCRIPT), str(Path(settings.contract_dir).resolve() / ".whatsapp"),
                        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.DEVNULL,
                        env={k: v for k, v in os.environ.items() if k.upper() in
                             {"PATH", "HOME", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE"}},
                    )
                payload = {"action": action, "from": sender, **fields}
                _child.stdin.write(json.dumps(payload).encode() + b"\n")
                await _child.stdin.drain()
                while line := await _child.stdout.readline():
                    if line.startswith(b"REPLY "):
                        return json.loads(line[6:])
        except (TimeoutError, OSError, ValueError):
            stop()
        return {"state": "failed"}

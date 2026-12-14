from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"


def _ids_referenced(script: str) -> set[str]:
    return set(re.findall(r"\$[c]?\(['\"]([^'\"]+)['\"]\)", script))


def test_user_module_handlers_are_defined_and_registered():
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    for name in (
        "refreshUsers", "renderUsers", "openUserEditor", "closeUserEditor",
        "saveUser", "changeUserStatus",
    ):
        assert re.search(rf"function\s+{name}\s*\(", script), name
    assert "$('user-form').addEventListener('submit', saveUser)" in script
    assert "request(`/users?${params.toString()}`)" in script
    assert "identity_number_masked" in script
    assert "identity_number: identityNumber" in script


def test_frontend_static_dom_references_exist_in_index():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r"\bid=[\"']([^\"']+)[\"']", html))
    for name in ("app.js", "contracts.js"):
        script = (STATIC / name).read_text(encoding="utf-8")
        missing = _ids_referenced(script) - ids
        assert not missing, f"{name} references missing DOM IDs: {sorted(missing)}"


def test_contract_module_resets_on_session_end():
    script = (STATIC / "contracts.js").read_text(encoding="utf-8")
    assert "ca:session-ready" in script
    assert "ca:session-ended" in script
    assert "state.initializedToken = null" in script

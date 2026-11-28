"""Guard — Vega registry RB contract (run by hand; there is NO CI).

Checks: parameter_id unique, required fields present, every prerequisite
exists, every child has a carrier/rank/total suffix, roots known, folders
non-empty.  Exit 0 + `VERDICT=PASS`, otherwise exit 1 + every violation.
It never skips: a missing or unreadable registry file is a FAIL.

Usage: python3 -I scripts/guards/G_registry_rb.py [registry.json]
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("registry_rb", ROOT / "app/kpi/registry_rb.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)  # type: ignore[union-attr]

path = Path(sys.argv[1]) if len(sys.argv) > 1 else mod.REGISTRY_PATH
try:
    reg = json.loads(path.read_text(encoding="utf-8"))
except Exception as exc:  # noqa: BLE001 — any read failure is a FAIL, never a skip
    print(f"G_registry_rb file={path} error={exc!r}\nVERDICT=FAIL")
    sys.exit(1)
errs = mod.validate_registry(reg)
n = len(reg.get("parameters") or [])
print(f"G_registry_rb file={path} version={reg.get('meta', {}).get('version')} entries={n} violations={len(errs)}")
for e in errs:
    print("  -", e)
print("VERDICT=" + ("PASS" if not errs else "FAIL"))
sys.exit(0 if not errs else 1)

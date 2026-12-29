#!/usr/bin/env python3
"""Fail if any compose service breaks the healthcheck standard in AGENTS.md.

Usage: python3 scripts/check_healthchecks.py [files...]
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKIP = ("hwaccel",)  # `extends` overlays, not runnable services
KEY_ORDER = ["test", "interval", "timeout", "retries", "start_period"]
BAD_HOSTS = ("localhost", "http://mcphub", "http://mcp-dockhand")
# No service is allowed to skip a healthcheck.
ALLOWED_MISSING: set[tuple[str, str]] = set()


def check(path: Path) -> list[str]:
    if any(s in path.name for s in SKIP):
        return []
    errors = []
    services = yaml.safe_load(path.read_text()).get("services") or {}
    for name, svc in services.items():
        hc = (svc or {}).get("healthcheck")
        if not hc:
            if (str(path.relative_to(ROOT)), name) not in ALLOWED_MISSING:
                errors.append(f"{name}: missing healthcheck")
            continue
        test = hc.get("test")
        if not isinstance(test, list) or not test or test[0] not in ("CMD", "CMD-SHELL"):
            errors.append(f"{name}: test must be a non-empty CMD/CMD-SHELL list")
        else:
            joined = " ".join(map(str, test[1:]))
            if "|| exit" in joined:
                errors.append(f"{name}: redundant '|| exit' in test")
            if any(h in joined for h in BAD_HOSTS):
                errors.append(f"{name}: test must target 127.0.0.1")
        for key in KEY_ORDER:
            if key not in hc:
                errors.append(f"{name}: missing '{key}'")
        if list(hc.keys()) != KEY_ORDER:
            errors.append(f"{name}: keys must be {KEY_ORDER}, got {list(hc.keys())}")
    return errors


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or sorted(ROOT.glob("*/*.yml"))
    failed = False
    for path in files:
        for err in check(path):
            failed = True
            print(f"{path.relative_to(ROOT)}: {err}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Fail if compose files break the naming/style conventions in AGENTS.md.

Usage: python3 scripts/check_conventions.py
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SNAKE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
ENV_REF = re.compile(r"\$\{([A-Z][A-Z0-9_]*)")
ENV_KEY = re.compile(r"^([A-Z][A-Z0-9_]*)=", re.MULTILINE)
SHARED_PROXY_NETWORKS = ("proxy_earth_network", "proxy_mars_network")


def compose_files() -> list[Path]:
    return sorted(
        p for folder in ("earth", "mars")
        for p in (ROOT / folder).glob("*.yml")
        if "hwaccel" not in p.name
    )


def collect_strings(node, out: list[str]) -> None:
    if isinstance(node, str):
        out.append(node)
    elif isinstance(node, dict):
        for value in node.values():
            collect_strings(value, out)
    elif isinstance(node, list):
        for item in node:
            collect_strings(item, out)


def volume_sources(volumes) -> list[str]:
    sources = []
    for entry in volumes or []:
        if isinstance(entry, str):
            parts = entry.split(":")
            if len(parts) >= 2:
                src = parts[0]
                if src and not src.startswith(("${", "/", "./", "../", "~")):
                    sources.append(src)
        elif isinstance(entry, dict) and entry.get("type") == "volume" and entry.get("source"):
            sources.append(entry["source"])
    return sources


def main() -> int:
    errors: list[str] = []
    used_env: set[str] = set()
    container_owners: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

    for path in compose_files():
        rel = str(path.relative_to(ROOT))
        group = path.parent.name
        data = yaml.safe_load(path.read_text()) or {}
        services = data.get("services") or {}
        networks = data.get("networks") or {}
        volumes = data.get("volumes") or {}
        used_networks: set[str] = set()
        used_volumes: set[str] = set()

        collect_strings(data, strings := [])
        for s in strings:
            used_env.update(ENV_REF.findall(s))

        for name, svc in services.items():
            svc = svc or {}
            if not KEBAB.match(name):
                errors.append(f"{rel}: service '{name}' must be kebab-case")

            cname = svc.get("container_name")
            if cname is not None:
                if not KEBAB.match(str(cname)):
                    errors.append(f"{rel}: container_name '{cname}' must be kebab-case")
                if cname != name:
                    errors.append(f"{rel}: container_name '{cname}' should match service name '{name}'")
                container_owners[group][str(cname)].append(rel)

            env = svc.get("environment")
            if env is not None:
                if not isinstance(env, dict):
                    errors.append(f"{rel}: service '{name}' environment must be a map, not a list")
                else:
                    for k, v in env.items():
                        if not isinstance(v, str):
                            errors.append(f"{rel}: {name} environment '{k}' value must be a quoted string")

            svc_networks = svc.get("networks")
            if isinstance(svc_networks, dict):
                svc_networks = list(svc_networks.keys())
            for n in svc_networks or []:
                used_networks.add(n)
                if n not in networks:
                    errors.append(f"{rel}: service '{name}' uses undeclared network '{n}'")

            for v in volume_sources(svc.get("volumes")):
                used_volumes.add(v)
                if v not in volumes:
                    errors.append(f"{rel}: service '{name}' uses undeclared volume '{v}'")

        for n, cfg in networks.items():
            if not SNAKE.match(n):
                errors.append(f"{rel}: network '{n}' must be snake_case")
            if n in SHARED_PROXY_NETWORKS and not (cfg or {}).get("external"):
                errors.append(f"{rel}: shared network '{n}' must be external: true")
            if n not in used_networks:
                errors.append(f"{rel}: network '{n}' is declared but unused")

        for v, cfg in volumes.items():
            if not KEBAB.match(v):
                errors.append(f"{rel}: volume '{v}' must be kebab-case")
            if isinstance(cfg, dict) and cfg.get("name"):
                errors.append(f"{rel}: volume '{v}' must not set an explicit name override")
            if v not in used_volumes:
                errors.append(f"{rel}: volume '{v}' is declared but unused")

    for group, by_name in container_owners.items():
        for cname, owners in sorted(by_name.items()):
            if len(owners) > 1:
                errors.append(f"{group}/: duplicate container_name '{cname}' in {', '.join(owners)}")

    sample_path = ROOT / ".env.sample"
    sample_env = set(ENV_KEY.findall(sample_path.read_text()))
    for var in sorted(used_env - sample_env):
        errors.append(f".env.sample: missing variable '{var}' referenced by compose files")
    for var in sorted(sample_env - used_env):
        errors.append(f".env.sample: variable '{var}' is not referenced by any compose file")

    for err in errors:
        print(err)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

## homelab compose layout

YAML compose files only; nothing is generated or compiled. The `name:` field at the top of each file sets the docker-compose project name when running it in isolation.

- `earth/` — core infrastructure (networking, proxy, media, monitoring, security). Primarily Docker-based (uses `/var/run/docker.sock`).
- `mars/` — AI/automation stack (Caddy reverse proxy, chat agents, web search, crawler, n8n). Uses rootless Podman conventions (`/run/user/${PUID}/podman/podman.sock`, `userns_mode: keep-id`).

Each YAML file is self-contained except for the optional `.env` and one or more of these overlay files:

- `earth/hwaccel.ml.yml`, `earth/hwaccel.transcoding.yml` — GPU acceleration overlays on top of immich/media stacks (`extends`, not standalone stacks; skip them in standalone `docker compose config` checks).

### Naming and style conventions

- **Compose project `name:`**: keep the existing per-file value. Duplicate `name:` values across `earth/` and `mars/` are intentional and allowed (e.g. `network`, `monitoring`, `proxy`); do not add group prefixes to "fix" them.
- **Services**: `kebab-case` (`immich-server`, `searxng-valkey`). When renaming a service, update every `depends_on`, in-network URL and `Caddyfile` upstream in the same commit.
- **Containers (`container_name`)**: `kebab-case` and equal to the service key. Unique within `earth/` and within `mars/` (cross-group duplicates such as `beszel-agent` or `scanopy-daemon` are fine because they target different runtimes/hosts).
- **Networks**: `snake_case`. Internal databases/caches use `<stack>_internal` with `internal: true`. Shared proxy networks are external and their names must never change (`proxy_earth_network`, `proxy_mars_network`).
- **Volumes**: named volume keys in `kebab-case`, with no explicit `name:` override, so Compose namespaces them by project. Do not rename container mount targets to match. Remember that changing a volume key changes the physical volume name — copy/back up data before recreating containers.
- **Environment (`environment`)**: always map syntax with quoted string values (`KEY: "value"`, `KEY: "${VAR}"`), never `KEY=VALUE` lists, so YAML scalars like `on`/`true` are never coerced to booleans.
- **Env vars (`.env`)**: `UPPER_SNAKE_CASE`, prefixed by app/stack when app-specific (`BESZEL_TOKEN`, `MCPHUB_DB_PASSWORD`), not generic `TOKEN`/`PASSWORD`. Required variables use `${VAR:?message}`; optional ones use `${VAR:-default}` (or `${VAR:-}` for optional empty strings). Keep `.env.sample` and `README.md` in sync.
- **Image tags**: floating tags (`latest`, `stable`, `main`, `release`) are intentional in this repo. Do not pin versions unless explicitly asked.

### Networks

Networks matter more than in a standard docker-compose stack. Supporting services (databases, redis) live on their own internal-only network. Front-facing services attach to shared external networks:

- `proxy_earth_network` — external bridge shared by earth services and `earth/proxy.yml` (NPM)
- `proxy_mars_network` — external bridge shared by mars services and `mars/proxy.yml` (Caddy)

Both networks must exist before starting the stacks (`docker network create proxy_earth_network` / `proxy_mars_network`, or the Podman equivalent). Remove network declarations that no service uses.

### Running services

There is no monolithic compose file. Run individual files, passing `.env` explicitly (relative `env_file:` paths inside a service resolve against the compose file's folder):

```
docker compose -f earth/dns.yml --env-file .env up -d
docker compose -f mars/proxy.yml --env-file .env up -d
```

Validate all runnable stacks without a real `.env` using `docker compose -f <file> config --quiet --no-interpolate`, or with `.env.sample` via `--env-file .env.sample`.

### Healthchecks

Every service declares its own `healthcheck`, with all timing keys set explicitly (no reliance on compose defaults) and in this order: `test`, `interval`, `timeout`, `retries`, `start_period`.

- `test` is always a YAML list. Use `"CMD"` (exec form) unless the check needs a pipe or `$$VAR` expansion, then `"CMD-SHELL"`. Never a bare string, never a trailing `|| exit 1`.
- HTTP checks target loopback (`http://127.0.0.1:<port>/…`), never `localhost` or the service name, and hit the lightest unauthenticated endpoint (`/ping`, `/health`, `/healthz`).
- Use `curl -fsS -o /dev/null <url>` on Debian/Ubuntu/linuxserver images and `wget -q --spider --tries=1 <url>` on Alpine/busybox images. If the image ships neither, do the HTTP check over bash: `["CMD", "bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/<port>; printf 'GET /health HTTP/1.0\\r\\n\\r\\n' >&3; head -n1 <&3 | grep -q ' 200'"]`; for a port with no HTTP endpoint use `["CMD", "timeout", "<n>", "bash", "-c", "</dev/tcp/127.0.0.1/<port>"]`.
- Timing profiles:

  | Profile | `interval` | `timeout` | `retries` | `start_period` | Use for |
  | --- | --- | --- | --- | --- | --- |
  | `data` | `10s` | `5s` | `5` | `10s` (`30s` for MariaDB) | databases and caches, anything another service waits on with `condition: service_healthy` |
  | `web` | `30s` | `5s` | `3` | `30s` | HTTP services |
  | `slow` | `30s` | `10s` | `3` | `60s` | services with long boot (Home Assistant, Romm, VPN gateways) |
  | `agent` | `120s` | `5s` | `3` | `10s` | lightweight agents (Beszel) |

- `depends_on` with `condition: service_healthy` only for real startup dependencies; the dependency must use the `data` or `slow` profile.
- Run `python3 scripts/check_healthchecks.py` (needs PyYAML) before committing; it fails on any service that breaks these rules.
- Run `python3 scripts/check_conventions.py` (needs PyYAML) to enforce naming, volume/network usage and `.env.sample` parity.

### .env setup

`.env` is in `.gitignore`. Copy from `.env.sample` before first use and replace every `change-me-*` placeholder:

```
cp .env.sample .env
```

Required env vars vary by compose file — see `README.md` "How to use" section for the full list per file.

# Homelab

Set of docker compose files for my personal homelab applications.

The compose files are organized into two groups, each living in its own folder:

* `earth/` — core homelab services (network, proxy, media, photos, monitoring, home automation, security, etc.). Primarily Docker-based.
* `mars/` — AI / automation services (LLM UI, search, web crawler, agents, automation proxy). Uses rootless Podman conventions (`keep-id`, Podman socket mounts).

Because `earth/` and `mars/` run independently (and against different runtimes/hosts), files with the same Compose `name:` (such as `network`, `monitoring`, `proxy`) are intentional. Each file is run on its own.

## Naming and style conventions

| Element | Convention | Example |
| --- | --- | --- |
| Compose project (`name:`) | Short lowercase name of the stack; repeats across `earth/` and `mars/` are fine | `immich`, `monitoring` |
| Services | `kebab-case` (also used as DNS names on compose networks) | `immich-server`, `searxng-valkey` |
| `container_name` | `kebab-case`, matching the service key; unique within each group | `immich-database` |
| Named volume keys | `kebab-case`, no explicit `name:` override | `beszel-agent-data`, `caddy-data` |
| Networks | `snake_case`; internal networks use `<stack>_internal` with `internal: true` | `proxy_mars_network`, `immich_internal` |
| Env vars (`.env`) | `UPPER_SNAKE_CASE`, prefixed with app/stack when app-specific | `BESZEL_TOKEN`, `MCPHUB_DB_PASSWORD` |
| `environment` blocks | YAML map syntax with quoted string values | `TZ: "${TIMEZONE}"` |

Additional conventions:

* Required variables use `${VAR:?message}` so Compose fails fast on missing values; optional variables use defaults like `${VAR:-}`.
* Image tags intentionally stay on floating channels (`latest`, `stable`, `main`, `release`) and are updated by pulling and recreating stacks.
* Container mount targets (right side of `volumes:` entries) are dictated by the application image and are never renamed for style.

## How to use

Copy `.env.sample` to `.env` and replace the `change-me-*` placeholders:

```
cp .env.sample .env
```

Pass the `.env` path explicitly with `--env-file` so it is always read from the repository root (service-level `env_file:` paths resolve relative to the compose file's folder, not the repo root):

```
docker compose -f earth/media.yml --env-file .env up -d
docker compose -f mars/proxy.yml --env-file .env up -d
```

### Shared external networks

Front-facing services and the reverse proxies communicate over external networks. Create them once per runtime before starting the stacks:

```
docker network create proxy_earth_network
docker network create proxy_mars_network
# For rootless Podman stacks on mars/, use the equivalent podman network create command.
```

* `proxy_earth_network` — shared by `earth/` front-facing services and `earth/proxy.yml`.
* `proxy_mars_network` — shared by `mars/` front-facing services and `mars/proxy.yml` (Caddy).

Databases and caches live on stack-local `*_internal` networks declared `internal: true`.

### General `.env` variables

* `PUID`: container user id (usually `1000`);
* `PGID`: container group id (usually `1000`);
* `TIMEZONE`: timezone (eg: `America/New_York`, `UTC`);
* `VOLUMES_BASEDIR`: folder to store application config/cache/bind data;
* `VOLUMES_ASSETS`: folder to store application assets (pictures, audio, videos, games, books, etc).

Variables prefixed with `change-me-` in `.env.sample` are required placeholders and must be replaced before use. Changing a named volume key in a compose file changes its physical volume name: back up and copy data from old volumes before recreating containers.

### `earth/dns.yml`

DNS services (Unbound, Pi-hole). Unbound resolves on port `5335` and Pi-hole uses it as upstream.

* `PIHOLE_PASSWD`: password for the Pi-hole web interface.

### `earth/vpn.yml`

Gluetun VPN gateway (NordVPN WireGuard) plus containers routed through its network namespace (`qbittorrent`, `prowlarr`, `trawl`) and Gluetun WebUI.

* `WIREGUARD_PK`: WireGuard private key;
* `WIREGUARD_ADDRESSES`: WireGuard IP address with CIDR suffix (eg: `10.0.0.2/32`);
* `TUN_COUNTRIES`: comma-separated server countries.

### `earth/network.yml`

Scanopy network discovery stack (daemon on host network, PostgreSQL, server). PostgreSQL lives on `scanopy_internal`.

* `SCANOPY_POSTGRES_PASSWORD`: PostgreSQL password (keep URL-safe, it is also used inside `SCANOPY_DATABASE_URL`);
* `SCANOPY_PUBLIC_URL`: optional public URL for Scanopy;
* `SCANOPY_USE_SECURE_SESSION_COOKIES`: optional, defaults to `false`;
* `SCANOPY_PORT`: optional host/server port (defaults to `60072`);
* `SCANOPY_LOG_LEVEL`: optional log level (defaults to `info`).

### `earth/proxy.yml` and `mars/proxy.yml`

Reverse proxies: Nginx Proxy Manager + Dockhand on `earth/` (attached to `proxy_earth_network`) and Caddy on `mars/` (attached to `proxy_mars_network`).

* `DOMAIN`: base domain used by the Caddy routes in `mars/Caddyfile` (`mars/proxy.yml`).

### `earth/emu.yml`

Romm (game library) and its MariaDB database.

* `ROMM_ROOT_PASSWD`: root password for Romm database;
* `ROMM_DB_PASSWD`: password for `romm-user` on the Romm database;
* `ROMM_SECRET_KEY`: key for authentication on Romm server;
* `IGDB_CLIENT_ID`: IGDB generated client ID;
* `IGDB_CLIENT_SECRET`: IGDB generated client secret.

### `earth/immich.yml`

Immich photo stack (server, machine learning, Valkey cache, PostgreSQL). Supports hardware acceleration overlays via `extends` (`earth/hwaccel.ml.yml` and `earth/hwaccel.transcoding.yml`).

* `IMMICH_VERSION`: Immich image tag (defaults to `release`);
* `IMMICH_DB_NAME`: Immich database name;
* `IMMICH_DB_USERNAME`: Immich database user;
* `IMMICH_DB_PASSWORD`: Immich database password.

### `earth/home.yml`

Homepage dashboard and Home Assistant.

* `HOMEPAGE_ALLOWED_HOSTS`: comma-separated allowed hosts for Homepage.

### `earth/security.yml`

Vaultwarden password manager.

* `VAULTWARDEN_TOKEN`: Vaultwarden admin token;
* `VAULTWARDEN_DOMAIN`: public Vaultwarden URL.

### `earth/monitoring.yml` and `mars/monitoring.yml`

Beszel monitoring hub + agent on `earth/`, and a second Beszel agent on `mars/`.

* `BESZEL_HUB_URL`: URL of the Beszel hub;
* `BESZEL_TOKEN` and `BESZEL_KEY`: agent authentication token and public key from the Beszel hub.

### Other `earth/` stacks

* `earth/media.yml` — Jellyfin, Sonarr, Radarr, Bazarr and Seerr.
* `earth/ebook.yml` — Kavita ebook server.
* `earth/notification.yml` — Apprise notification API.

These stacks only need the general `.env` variables above.

### `mars/auto.yml`

n8n automation service.

* `N8N_HOST`: public hostname for n8n (required);
* `N8N_PROTOCOL`: public protocol for n8n URLs (optional, defaults to `https`).

### `mars/chat.yml`

Open WebUI (`WEBUI_AUTH=False` by default — restrict access at the proxy/network level) on `proxy_mars_network`.

* `WEBUI_SECRET_KEY`: Open WebUI session secret.

### `mars/search.yml`

SearXNG meta search engine and its Valkey cache.

* `SEARXNG_SECRET`: SearXNG secret key;
* `SEARXNG_HOSTNAME`: public hostname for SearXNG (used to build `SEARXNG_BASE_URL`);
* `SEARXNG_UWSGI_WORKERS`: optional, uWSGI workers count (defaults to `2`);
* `SEARXNG_UWSGI_THREADS`: optional, uWSGI threads count (defaults to `2`).

### `mars/crawler.yml`

fastCRW web crawler with a LightPanda headless browser on an isolated `fastcrw_internal` network.

* `CRW_AUTH__API_KEYS`: optional API key restriction (leave empty to allow unauthenticated access).

### `mars/gateway.yml`

OmniRoute LLM gateway with its own Valkey instance on `omniroute_internal`.

* `OMNIROUTE_INITIAL_PASSWORD`: initial admin password;
* `FIRECRAWL_BASE_URL`: optional crawler URL used by OmniRoute.

### `mars/hermes.yml`

Hermes agent and CamoFox browser API on `proxy_mars_network`.

* `HERMES_API_SERVER_KEY`: Hermes HTTP API server key;
* `CAMOFOX_API_KEY`: CamoFox API key.

### `mars/mcp.yml`

MCPHub with pgvector (database) and a llama.cpp embedding server on `hub_internal`, plus an MCP Dockhand connector on `proxy_mars_network`.

* `MCPHUB_ADMIN_PASSWORD`: MCPHub admin password;
* `MCPHUB_DB_PASSWORD`: pgvector password (used in `DB_URL` too, keep it URL-safe; default in sample is `mcphub_password` for compatibility with existing volumes);
* `EMBEDDING_PROVIDER`, `OPENAI_API_BASE_URL`, `OPENAI_API_KEY`, `EMBEDDING_MODEL`: optional model/embedding provider settings;
* `DOCKHAND_URL`, `DOCKHAND_USERNAME`, `DOCKHAND_PASSWORD`: Dockhand connection used by `mcp-dockhand`.

### `mars/network.yml`

Scanopy daemon (rootless Podman socket mount, host network mode) connecting to a Scanopy server.

* `SCANOPY_SERVER_URL`: URL of the Scanopy server;
* `SCANOPY_DAEMON_API_KEY`: daemon API key;
* `SCANOPY_NAME`: optional daemon name (defaults to `scanopy-daemon`);
* `SCANOPY_LOG_LEVEL`: optional log level (defaults to `info`).

## Hardware acceleration

Optional `extends` snippets in `earth/` (not runnable standalone stacks):

* `earth/hwaccel.ml.yml` — hardware acceleration for machine learning workloads (Mali / RKNN / CUDA / ROCm / OpenVINO).
* `earth/hwaccel.transcoding.yml` — hardware acceleration for media transcoding (QuickSync, VAAPI, NVENC, RK MPP, etc). Referenced by `earth/immich.yml` through `extends`.

## Validation

Run before committing:

```
python3 scripts/check_healthchecks.py
python3 scripts/check_conventions.py
```

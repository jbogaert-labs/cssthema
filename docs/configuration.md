# Configuration

Settings are environment variables: in `.env` next to `compose.yaml` (Docker) or in
`/etc/cssthema/cssthema.env` (Debian). Restart after a change: `docker compose up -d` or
`systemctl restart cssthema-api cssthema-worker`. Many settings can also be changed in the
dashboard under **Admin**; an environment variable always wins over the dashboard.

| Variable | Default | Meaning |
| --- | --- | --- |
| `PUBLIC_BASE_URL` | `http://localhost:8080` | Address your apps load the CSS from (https, no trailing slash). |
| `DASHBOARD_HOST` | `localhost` | Host name(s) of the dashboard. Other host names only get CSS and scripts. The dashboard is always reachable on the IP of the host. |
| `TRUSTED_PROXIES` | `172.16.0.0/12` (Docker networks); the one-line installer writes `172.16.0.0/12,10.0.0.0/8,192.168.0.0/16` | Addresses and networks that may use the dashboard and the API: your reverse proxy and/or the network of your PC. Requests from anywhere else get 403, also with a valid API key. Narrow it down to what you need. |
| `REAL_IP_PROXIES` | empty | IP address of your reverse proxy: only from there LookForge takes the address of the client (`X-Forwarded-For`), for the sign-in limit and the audit log. Never a network with ordinary devices. Empty = the single addresses, not the networks, in `TRUSTED_PROXIES`. |
| `EXCLUDED_HOSTS` | empty | Hosts that never get a theme, such as your identity provider. |
| `OUTBOUND_ALLOW` | empty | Limits the outgoing requests of LookForge (page import, NPM import) to these host names (`apps.example.com`, or `.example.com` for a domain and its subdomains) and networks (`192.0.2.0/24`). Empty = any address that is not blocked anyway (the server itself, loopback, link-local). |
| `AGENT_MAX_NEW_HOSTS_PER_DAY` | `25` | New hosts that one API key with `snapshots:push` may create per day. Hosts that already exist always keep working. `0` = no limit. |
| `THEME_VERSIONS_KEEP` | `0` | Versions kept per theme; older ones are removed at night. `0` = all. The live version and versions that a kept rollback goes back to always stay. The fixed address of a removed version (`/<theme>@3.css`) gives 404. |
| `TRASH_RETENTION_DAYS` | `0`; new installs `90` | Deleted themes, services and palettes are removed for good after this many days. `0` = never. |
| `AGENT_SNAPSHOT_RETENTION_DAYS` | `0`; new installs `90` | Pages from ClusterForge that it has not checked for this many days are removed at night, as with **Clean up** on **Services**. `0` = only with the button. |
| `AUDIT_RETENTION_DAYS` | `730` | Audit log entries older than this are removed at night. `0` = keep everything. |
| `AI_MAX_PER_HOUR`, `AI_MAX_PER_DAY` | `10`, `50` | AI proposals per user per hour and for the whole installation per day (each one is billed by Anthropic). `0` = no limit. |
| `API_DOCS` | empty | `true` serves the API docs pages (`/api/docs`, `/api/redoc`). Empty = only when `ENVIRONMENT` is not `production`. Leave it off on a real installation. |
| `AUTH_MODE` | `lokaal` | `lokaal` = accounts with password + MFA (Authentik can be added on top). `geen` = no login, for testing only: every request acts as the administrator. |
| `DEFAULT_LANGUAGE` | `en` | Language for new users and the login screen (`en`, `nl`). |
| `SECRET_KEY` | generated | Signs sessions. Keep it secret; changing it logs everyone out. The API refuses to start with an empty or example value; use at least 32 random characters (`openssl rand -hex 32`). |
| `ENCRYPTION_KEY` | empty | Encrypts secrets stored in the database (MFA secrets, Authentik client secret, notification token). Empty = derived from `SECRET_KEY`. Keep it with your backups: with another key, accounts need a new MFA setup. |
| `REDIS_PASSWORD` | generated | Docker only: password of the Redis container. The installers add one on update. Empty = Redis without a password. |
| `POSTGRES_HOST` | `localhost` | Database server (`POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` go with it, or set one `DATABASE_URL`). A cluster without a virtual address: list every node (`db1.example.com,db2.example.com:5433`); LookForge connects to the one that accepts writes. |
| `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW` | `10`, `10` | Database connections of the api: always kept, and extra when busy. On top come 5 for the public CSS and 5 for the worker (`DATABASE_PUBLIC_POOL_SIZE`, `DATABASE_WORKER_POOL_SIZE`), so at most 30 per node. Keep the total of all nodes below `max_connections` of PostgreSQL (100 by default). |
| `DATABASE_STATEMENT_TIMEOUT`, `DATABASE_LOCK_TIMEOUT`, `DATABASE_IDLE_TRANSACTION_TIMEOUT` | `60`, `30`, `120` | Seconds before the database stops a statement, a wait for a lock and an idle transaction. `0` = no limit. |
| `MIGRATION_DATABASE_URL` | empty | Database URL of the owner role for migrations; the app then uses its own role from `DATABASE_URL` and cannot change the audit log. See [Security](security.md#separate-database-role-for-the-app-optional). |
| `BACKUP_AGE_RECIPIENT` | empty | Debian only: age public key (`age1…`); each backup then stores the configuration only encrypted. See [Backup](backup.md#encrypt-the-configuration-in-backups). |
| `HTTP_PORT` | `8080` | Docker only: port on the host. |
| `UPDATE_REPO` | this repository | `owner/name` on GitHub for the release check. |
| `DOCS_URL`, `SPONSOR_URL`, `COFFEE_URL` | empty | Links on **About & updates**. Empty: the project defaults (GitHub Sponsors and Buy me a coffee). Switch the *About & updates* plugin off to hide them. |
| `NTFY_URL`, `NTFY_TOPIC`, `NTFY_TOKEN` | empty | Notifications via ntfy (plugin). Empty = off. |
| `ANTHROPIC_API_KEY` | empty | Optional AI suggestions in the editor. Empty = off. |
| `BUNDLED_THEMES` | `true` | On startup, publish every theme (`alg-*`, `alg-var-*`, house style) and script (`algemeen.js`, `eff-*.js`) of the standard set that does not exist yet, so they can be picked on **Hosts** right away. Each name only once: a deleted theme does not come back. `false` = off. See [Themes](themes.md#ready-made-themes-colors-and-effects). |

The full list with comments is in
[`deploy/docker/env.example`](https://github.com/jbogaert-labs/lookforge/blob/main/deploy/docker/env.example).

## Authentik (optional)

Authentik is an extra way to log in, never a replacement: the local login always keeps working,
and an account is only linked when the user does so in **My account**. Set it up under
**Admin › Authentik**.

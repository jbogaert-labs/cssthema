# Security

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use GitHub's private
vulnerability reporting: open the **Security** tab of the repository and choose
**Report a vulnerability**. Include the version (Admin › About & updates), how to reproduce it
and what an attacker could do. Only the latest release receives security fixes.

Every LookForge host also answers `/.well-known/security.txt` (RFC 9116). Set your own contact
with `SECURITY_CONTACT` (comma-separated `mailto:` or `https:` addresses) and an optional
`SECURITY_POLICY_URL`.

## What LookForge does itself

- **Sign-in** with email address, password and MFA (TOTP) for every account. Authentik (OIDC)
  can be added as an extra way to sign in; it never replaces the local login and never creates
  or links accounts by itself.
- **Roles**: Admin, Editor and Viewer. API keys can never do more than the role of the person
  who made them, and each scope only opens its own endpoints: `themes:read` reads themes,
  palettes, scripts and hosts; `themes:write` changes theme drafts and palettes;
  `themes:publish` is also needed for whatever goes live or disappears (publish, roll back,
  import with publishing, delete, restore or rename a theme with versions); deleting
  permanently needs a signed-in session; `services:read`/`services:write` read and change
  services and pages; `snapshots:push` only delivers pages; `audit:read` reads the audit log and
  system information (Admin keys only). Users, sign-ins, API keys, settings, plugins, updates, scripts, host
  bindings and the shared theme set are only available from a signed-in dashboard session,
  never with an API key. An endpoint without a listed scope refuses every key. Sign-ins (with
  their IP address) are also written to the audit log, so an Admin key with `audit:read` can
  read them there; give that scope only to keys that need it.
- **API keys follow their owner, not the sign-in lock**: a key stops working when its owner is
  disabled, removed or can no longer sign in (for example an Authentik account while Authentik
  is off). The temporary lock after too many wrong passwords or codes only blocks signing in;
  the keys of that account keep working. Revoke a key or disable the account to stop it.
- **The dashboard is not public**: it only answers on the host names in `DASHBOARD_HOST` and on
  the IP addresses of the machine. The API only accepts requests from `TRUSTED_PROXIES`;
  the address of the client is only taken from the proxy in `REAL_IP_PROXIES`, and
  `HTTP_ALLOW_FROM` limits who may reach port 80 at all. A browser from another address gets
  a page with the address LookForge saw and the command to add it; an API key used from such an
  address is refused, even a valid one.
- **Requests from other sites are refused**: a browser request that changes something must
  carry a matching `Origin` and `Sec-Fetch-Site: same-origin` (or `none`), and the session
  cookie is `SameSite=Strict`. Scripts and tools such as curl send neither header; they need a
  session or an API key and only get in through `TRUSTED_PROXIES`.
- **Rate limits** on sign-in, the API and the public CSS; AI proposals have a limit per user
  per hour and per installation per day, and an agent key may only create a limited number of
  new hosts per day.
- **Signing out holds**: the signed-out cookie is kept in Redis (on disk in Docker). If Redis
  can not store it, every session of that account is signed out instead.
- **No version for strangers**: the version number is only shown after signing in, and
  `/healthz` only includes it for requests from the machine itself.
- **Common passwords are refused**: a new password may not be one of about 10,000 leaked
  passwords, also with digits or punctuation around it.
- **Content-Security-Policy without `'unsafe-inline'`** for scripts and style blocks: nginx
  sets a fresh nonce per request, and only scripts with that nonce (and what they load) run,
  not every script on the dashboard's own address. Only `style` attributes stay allowed,
  because the code editor (Monaco) draws its lines with them. The dashboard may not be framed
  by other sites. The end-to-end tests run the dashboard under this policy.
- **Imported pages are stored without code**: HTML from a page upload, a browser clone, the
  agent or a capture archive is rebuilt from a parser, without scripts, event handlers,
  script links or embedded documents. SVG files from those pages are only shown as images.
- **No API docs pages in production**: Swagger UI and ReDoc load scripts from a public CDN, so
  `/api/docs`, `/api/redoc` and `/api/v1/openapi.json` are only served when `API_DOCS=true`, or
  when `API_DOCS` is empty and `ENVIRONMENT` is not `production`. The API logs a warning at start
  when either is the case. The schema is in the repository (`backend/openapi.json`). API
  responses without a policy of their own get `Content-Security-Policy: default-src 'none';
  frame-ancestors 'none'` and, unless they set their own, `Cache-Control: no-store`.
- **Other headers**: `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`,
  `Permissions-Policy` and `Cross-Origin-Opener-Policy`.
- **Secrets** (MFA secrets, Authentik client secret, notification token) are stored encrypted
  with `ENCRYPTION_KEY` (or `SECRET_KEY` when it is empty). Keep that key with your backups:
  after a restore with another key, accounts need a new MFA setup (`cssthema-account reset`).
- **The audit log is append-only**: rows can only be added. Old rows are removed by a database
  function that never touches the last 7 days. For the strongest guarantee, let the app use its
  own database role (see below), so that even someone with the app's database password cannot
  change the log.
- **No telemetry.** LookForge only contacts GitHub to check for new releases, and you can turn
  that off.

## Separate database role for the app (optional)

By default the app and its migrations use one database role, which owns the tables. With a
second role, the app can only add and read audit rows, while the migrations keep the owner.
Create the role once as the PostgreSQL superuser (on Debian: `sudo -u postgres psql`):

```sql
CREATE ROLE lookforge_app LOGIN PASSWORD 'a-long-random-password';
GRANT CONNECT ON DATABASE cssthema TO lookforge_app;
```

Then give the app that role and the migrations the owner, in the env file
(`/etc/cssthema/cssthema.env` on Debian):

```bash
DATABASE_URL=postgresql+asyncpg://lookforge_app:a-long-random-password@localhost:5432/cssthema
MIGRATION_DATABASE_URL=postgresql+asyncpg://cssthema:the-owner-password@localhost:5432/cssthema
```

Replace both passwords with your own; the owner is the role that is in use now. After every
migration LookForge gives the app role exactly the rights it needs.

## What belongs to your reverse proxy

TLS, HSTS, open ports and the firewall are the same for all your apps, so they are set up once
at the reverse proxy or on the host, not in each app. LookForge does not send HSTS itself: turn
on *HSTS* for the host in Nginx Proxy Manager (SSL tab), or in the proxy you use.

## Themes and scripts

Themes and scripts that an admin publishes run inside your apps on purpose. Only give the
Admin and Editor roles to people you trust, and do not load scripts into sensitive apps such as
a password manager.

Because a script runs in the session of whoever opens a themed app, only an **Admin signed in to
the dashboard** can upload, replace or delete scripts, add or remove scripts on a host binding
(including `*` and the bulk, import and house-style actions), turn on or rename a binding that
carries scripts, remove or rename a binding whose host would then get the scripts of `*`, or
change `extra_js` in the shared theme set. Editors manage themes, palettes and the CSS of hosts.
API keys can never change scripts.

With sign-in on, the dashboard asks for your password and MFA code (or a new sign-in with SSO)
before such a change. That confirmation counts for 10 minutes in the same browser. With
notifications (ntfy) on, every change to a script or to the scripts of a host sends one.

The fixed block per host (*Hosts › NPM config*, or `regel.py --per-app`) pins each script with
`integrity="sha384-…"`: a browser only runs the exact file you copied the block for. Copy the
block again after you replace a script; until then that script does not load. The rule with
`$ct_host` follows the *Hosts* page without a new block, so it cannot pin the content.

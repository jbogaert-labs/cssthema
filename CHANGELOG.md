# Changelog

All notable changes to LookForge (images and commands: `cssthema`). Versions follow [Semantic Versioning](https://semver.org/):
a database migration you cannot roll back without a backup, or a changed reverse-proxy rule, is
a new major version. Release notes of each version are the section below with its number.

## [Unreleased]

## [0.15.1] - 2026-12-25

LookForge has new addresses for its repository and documentation. Nothing else changes: there are
no database migrations, and existing installations keep their settings, themes and folders.

**Upgrade notes**

- Images, commands, folders, services and settings keep the name `cssthema`, so there is nothing
  to change on an existing installation. GitHub forwards the old repository address, so the update
  check and updates on Debian keep working.
- Docker: run the install command with the new documentation address once, with the same options
  as before (such as `CSSTHEMA_DIR`): `curl -fsSL https://docs.jbogaert.be/lookforge/install.sh | bash`,
  or on Windows `irm https://docs.jbogaert.be/lookforge/install.ps1 | iex`. Version 0.15.0 and
  older still show the command with the old address.
- Coming from 0.14 or older? Read the upgrade notes of 0.15.0 below first.

### Changed

- **New addresses**: the repository is now
  [jbogaert-labs/lookforge](https://github.com/jbogaert-labs/lookforge) and the documentation is at
  [docs.jbogaert.be/lookforge](https://docs.jbogaert.be/lookforge/). The install scripts, the update
  check, the update command under **Admin › About & updates** and all links use them.

## [0.15.0] - 2026-12-23

A maintenance release: no new screens, but safer updates on clusters, verified backups for Debian
and Docker, a database that copes with failovers and busy moments, encrypted two-factor secrets,
and a long list of fixes from a bug audit. It brings five database migrations: make a backup
first, and read the upgrade notes before updating.

**Upgrade notes**

- Five new database migrations. `0011` makes room for encrypted two-factor secrets; `0012`
  changes how old audit entries are pruned; `0013` adds and removes indexes and empties a table
  nothing used; `0014` and `0015` add a hash to every theme and version. They run automatically
  when the api starts, and themes stay available meanwhile; make a backup before updating, as
  always.
- Updating a cluster node by node: once the first node has migrated the database, a node that
  still runs 0.14 keeps working but cannot start again (`Can't locate revision`). Do not restart
  such a node; update it. From this release on, a node can also restart before its own update.
- Existing two-factor secrets are encrypted by the worker in the first night after the update
  (at 04:15, server time), not by the migration, so nodes that still run 0.14 keep accepting
  codes during a node-by-node update. Update all nodes on the same day, with the same
  `ENCRYPTION_KEY` (or `SECRET_KEY`) everywhere.
- Docker: new installs get a `REDIS_PASSWORD`, and the installer adds one to an existing `.env`
  that has none. Without it Redis keeps working as before.
- Without a language in the request (no `Accept-Language`, no user setting), the API now
  answers in the installation's default language (`DEFAULT_LANGUAGE`, English when unset)
  instead of Dutch. Regional codes such as `nl-BE` count as their language (`nl`).

**After updating, check**

- *Admin › About & updates* shows version 0.15.0, and `/readyz` answers 200.
- Docker: `/opt/cssthema/.env` now has a `REDIS_PASSWORD` line and `docker compose ps` shows
  every service as healthy.
- Make a backup and test-restore it once: `./cssthema-backup.sh create` and then
  `./cssthema-backup.sh verify` in `/opt/cssthema` (Docker), or check that the nightly backup and
  its test restore succeeded (Debian). Backups can take up to twice the space (see `BACKUP_KEEP`
  under *Changed*).
- The day after the update: sign in with a two-factor code once, to confirm the encrypted
  secrets work. On a cluster every node must use the same `ENCRYPTION_KEY` (or `SECRET_KEY`).
- *Hosts*: a theme script with a syntax error is now reported in the stack check and left out
  of `/host/<host>.js`; fix the script it names.
- Scripts that call the API without `Accept-Language` now get English messages; send
  `Accept-Language: nl` if they read Dutch texts.
- Optional: set `THEME_VERSIONS_KEEP`, `TRASH_RETENTION_DAYS` and
  `AGENT_SNAPSHOT_RETENTION_DAYS` if you want existing installs to clean up old data.

### Added

- A database cluster without a virtual address: list the nodes in `POSTGRES_HOST` (or
  `DATABASE_URL`) and LookForge connects to the one that accepts writes.
- **Read-only API keys**: *Admin › API keys* offers a *Read only* preset and only shows the
  scopes your role may grant. Existing keys keep their scopes.
- Debian backups can encrypt the configuration file to an [age](https://age-encryption.org/)
  key: set `BACKUP_AGE_RECIPIENT` and the backup writes `cssthema.env.age` instead of the
  plain file. Restore and verify handle both.
- Optional separate database role for the app (`MIGRATION_DATABASE_URL`): migrations run as the
  owner, the app runs with only the rights it needs.
- Host health reports a theme script with a syntax error (`script_syntax`, with its line).
- Docker: `cssthema-backup.sh` makes, lists, test-restores and restores backups, and the install
  script makes a backup before every update (`SKIP_BACKUP=1` skips it). See *Backup and restore*.
- Nightly clean-up. Slug redirects that no longer work and stored files that nothing refers to
  are always removed. Optional: `THEME_VERSIONS_KEEP` (versions per theme),
  `TRASH_RETENTION_DAYS` (deleted themes, services and palettes) and
  `AGENT_SNAPSHOT_RETENTION_DAYS` (pages from ClusterForge). Existing installs keep everything
  until you set them; new installs start with 90 days for the last two.

### Changed

- The theme list, dashboard, services and host health read much less from the database.
- Page imports by URL, AI proposals and other slow outgoing requests no longer keep a database
  connection while they wait. The public CSS and `/readyz` have a connection pool of their own.
- Many pages pushed at once no longer slow down the dashboard: they are analysed two at a time,
  outside the storage lock. When more than 100 wait, the answer is 429 with `Retry-After`.
- Two changes saved at the same moment no longer overwrite each other: this covers the settings,
  the plugin switches, host bindings and palettes. Someone who saves a host or palette that was
  changed in the meantime gets a message (409) instead. The API checks this when the request
  contains `if_updated_at`; scripts without it keep working as before.
- Database migrations no longer make requests queue: a migration that cannot get a table within
  five seconds steps back and tries again. An api that starts on a database that a newer release
  already migrated logs a warning and starts, so a node can restart during a cluster update (from
  this release on; 0.14 itself cannot do that yet).
- With a separate database role, its rights are only written when something is missing.
- Debian backups follow `DATABASE_URL`, `POSTGRES_HOST`, `CSS_FILES_DIR` and `STORAGE_DIR`, and
  stop with an error when a folder is missing. The database and the stored files in a backup
  belong to the same moment.
- A restore replaces the database in one step, so a restore that fails leaves everything as it
  was. The nightly test restore compares every table and the stored files.
- After restoring a backup of another version, the hint for updating again leads to the newest
  release instead of the development branch.
- `BACKUP_KEEP` counts nightly backups and other backups apart, so a day with many updates no
  longer removes the nightly ones. This can take up to twice the space; lower the number if needed.
- A palette can no longer be deleted while a theme starts using it, and the limit on API keys
  also holds for simultaneous requests.
- Page selectors are no longer stored in the database (nothing used them), which makes it and
  its backups smaller.
- `/readyz` answers 503 when the database is read-only (a standby), and connections move to the
  new primary after a failover.
- The database stops statements, lock waits and idle transactions that take too long, and dead
  connections are noticed within seconds. A request that waited too long gets 503 with
  `Retry-After` instead of an internal error
  ([configuration](https://docs.jbogaert.be/lookforge/configuration/)).
- While the api restarts, or when a limit is reached, nginx answers `/api/` with a readable
  message in Dutch or English and `Retry-After` instead of an HTML page.
- The editor and other large dashboard files are compressed once, during the build. A file that
  is briefly missing during an update is no longer remembered by browsers and proxies.
- A host that gets its first own binding shows it within a minute.
- The shared theme set (`/ct/`) keeps working when the dashboard uses all its database
  connections.
- Viewers no longer see buttons for actions they cannot take (new, import, edit, delete,
  publish, host and palette changes), also on *Theme set*, *Import*, *Versions*, the page preview
  and *API keys*; the editor opens read-only for them.
- Without a connection the dashboard says so at once: pages no longer load forever, an action
  fails right away instead of being carried out much later, and opening another page no longer
  replaces the app with the error page of the browser.
- The editor no longer reports a conflict when its own save arrived but the answer got lost. It
  tries again by itself after a timeout, a limit or signing in again.
- *Sign out* saves open editor changes first, and says so when the server did not answer.
- The editor frees its memory when you leave it, and on a phone the preview has room for the page.
- Easier to use with a keyboard (wide tables can be scrolled) and on a phone (larger links in
  the dashboard tiles).
- The code editor and the version comparison are light when the dashboard is (*Light*, or
  *Automatic* on a light system).
- `/host/<host>.js` leaves out a script with a syntax error and logs which one in the browser
  console, so one broken script no longer stops the others.
- The API description (OpenAPI) is in English.
- Background jobs are exchanged as JSON instead of pickle.
- Base images are pinned by digest, and Dependabot keeps them up to date.
- Theme scripts for `/host/<host>.js` are checked with a real JavaScript parser
  (tree-sitter), so valid scripts with regular expressions or template literals are no longer
  refused.
- *House style on all hosts* asks you to publish your own draft theme first instead of reporting it as missing.
- Docker installs show the installer command to update instead of a bare `docker compose`
  command, so `compose.yaml` is updated as well. A stale update request is freed after ten
  minutes.
- Host checks give up after fifteen minutes, keep the results of the hosts they finished, and
  only release their own lock.
- Errors from the proxy in front of the API (such as 413 Request Entity Too Large) are shown
  as a translated message.
- The name LookForge replaces cssthema where it was still visible: the installers, *About and
  updates* (*LookForge version*), the documentation, the screenshots and the name in the
  authenticator app (existing two-factor codes keep working). The repository, images, paths,
  services, environment variables, commands and API keep the name `cssthema`.
- New documentation section *Docker Compose by hand*: the complete steps for an install without
  the install script, including the theme scripts, the secrets and the first account.
- *Services* links to the script that captures pages, and the texts on *Hosts*, *Services* and
  *Notifications* no longer assume other apps.
- The standard set no longer contains two themes for one specific app (`alg-vaultx`,
  `hs-vaultx`). Installs that already have them keep them.

### Fixed

- The settings of the theme set are read-only for Editors, because only an Admin can save them.
- The role on *Users* is readable on a phone.
- The install script no longer asks to choose a password again after an update.
- *House style on all hosts* always plans the `*` binding first, also when no host has one yet.
- A palette without colors no longer keeps its theme marked as changed after publishing.
- A one-time ntfy report that could not be sent is closed after a day.
- An invalid `DEFAULT_LANGUAGE` is logged and falls back to English.

### Security

- Two-factor secrets are stored encrypted in the database.
- Uploaded and imported pages are cleaned with an HTML parser instead of patterns.
- The dashboard only runs scripts that carry the nonce of the page.
- The app can no longer change or delete audit entries; pruning keeps at least seven days.
- Redis can require a password (Docker installs).
- The Debian services run in a systemd sandbox.
- Redis in Docker drops root privileges, as its image intends.

## [0.14.0] - 2026-12-23

The LookForge release: the new name, a color panel in the editor, the Cloud variant with the Snow
plugin, your own accent color, background and logo for the dashboard, and a large round of fixes
and hardening. Read *Changed* and *Security* before updating.

**Upgrade notes**

- One new database migration, `0010`. It adds an empty table for the dashboard appearance and
  changes no existing data. Migrations run automatically when the api starts; make a backup
  before updating, as always.
- Copy the fixed NPM blocks of your hosts again after updating (*Hosts* › *NPM config*, or
  `scripts/npm/regel.py --per-app`): script links now carry a version and an integrity value.
- If `TRUSTED_PROXIES` only lists networks, set `REAL_IP_PROXIES` to the address of your reverse
  proxy (see *Changed*).

### Added

- Color variant **Cloud** (`alg-var-wolk`, and `eigen-var-wolk` for the own themes): a glowing
  cloud above a network globe, with its moving layer `eff-wolk`.
- Effect `eff-winter`: snow that falls behind the page and settles on cards, buttons and the
  cloud; the mouse brushes it off. Its amount follows `--eff-winter-dichtheid`.
- Plugin **Snow** (experimental, *Settings › Snow*): switch snow on per theme, with a period that
  comes back every year and an amount. Off for every theme by default; with the plugin off the
  winter effect loads on no host. No new publication is needed for a change.
- Editor **color panel** (replaces *Colors in this theme*): every color as a swatch with hex and
  RGB fields and the variables that hold it, applied live to the editor and the preview, with
  *Back to original* and *Save as variant* (a new draft theme with the new colors). Works on any
  theme, also without a palette.
- **LookForge appearance** (*Settings*): an accent color (`#rrggbb`), a background photo and a
  logo for the dashboard and the sign-in screen. Button text and link colors are derived to
  stay readable (at least 4.5:1 per mode). Uploads accept PNG, JPEG and WebP only, checked on
  their content (logo up to 1 MB, background up to 5 MB). Stored in the database; adds the
  migration `0010` with a new, empty table, so existing installs look exactly as before.
- *Make CSS template* follows the palette of the theme: the roles in `:root` point to its
  `--ct-*` tokens, with the color of the page as the fallback.
- *Users*: admins can add a local account (*New user*), give another local account a one-time
  password (*Change password*, MFA stays) and reset its MFA (*Reset MFA*, the password stays).
  These actions are refused for every other role and for API keys. The page also shows the
  server command `docker compose exec api cssthema-account new <email> --role viewer`.
- A visit from an address outside `TRUSTED_PROXIES` gets a full-screen page with the address
  LookForge saw, the file to change and the command to add it, and explains that API keys only
  work from such an address.
- `GET /api/v1/themes/index`: every theme in a light form, without a page limit, for pick lists
  and counts.
- The app is now called **LookForge** ("LookForge: one look for all your self-hosted apps") in
  the dashboard, the README and the documentation. The repository, images, paths, environment
  variables, API and commands keep the name `cssthema`.
- A warning on the dashboard and on *Hosts* while `PUBLIC_BASE_URL` still points at localhost,
  with the file and the command to change it. The installer shows the CSS address at the end and
  explains the next step.
- A *First steps* card on the dashboard of a new install.
- Documentation: uninstalling, restoring a Docker backup into a fresh install, and an example
  of a nightly backup.

### Changed

- *Hosts* and *Services* show the list first once there is something in it; the explanation is
  folded away below the list and the rule for NPM opens with a button.
- On screens narrower than 640 px, form fields use 16 px text (no zoom on iOS), buttons are at
  least 40 px, and the main menu is a single row that scrolls sideways.
- Pick lists, tag counts and the dashboard use the full list of themes instead of the first 200.
- Documentation: a short connect timeout for the proxy host of the CSS domain, so apps do not
  wait up to a minute for their stylesheet while LookForge is stopped.
- Internal notes and personal names were removed from code comments, tests and themes;
  `BACKLOG.md` moved to `.github/`.
- A new install publishes a standard set of themes: themes whose header says they are not tested
  and the themes listed in `themes/not-bundled.txt` are left out. Existing installs keep every
  theme they have.
- *House style on all hosts* only works on the hosts of the install itself;
  `themes/hosts-modules.conf` is an example and only supplies the default stack of `*`.
- Texts about ClusterForge only appear when the install is managed by ClusterForge or receives
  pages from it.
- Requirements: about 300 MB RAM in use; minimum 512 MB, recommended 1 GB, also for Debian
  without Docker. The AI library is only loaded when an AI proposal is requested, which saves
  about 40 MB per process.
- The installer asks "Install Docker now?" with yes as the default (`[Y/n]`).
- Release images are tagged with and without the `v` (`v1.2.3` and `1.2.3`, `v1.2` and `1.2`).
- CI: a draft pull request runs only the quick checks; closing or a new push stops the previous
  run; every job has a time limit; the documentation deploy retries once.
- New setting `REAL_IP_PROXIES`: the IP address of your reverse proxy, from which cssthema takes
  the address of the client. `TRUSTED_PROXIES` now only decides who may reach the dashboard and
  the API. If `TRUSTED_PROXIES` lists your proxy by its own address, nothing changes; if it only
  lists networks, set `REAL_IP_PROXIES`, otherwise everyone behind the proxy shares one sign-in
  limit and the audit log shows the address of the proxy.
- A new or changed palette appears in the shared theme set (`/ct/`) after *Publish to theme set*
  on the Palettes page. Existing palettes stay as they are. API keys need `themes:publish` for it.
  A palette is at most 32 KB, all published palettes together 256 KB.
- Installing and updating uses a fixed release instead of the branch `main` or the image tag
  `latest`. The Docker installer writes that release to `CSSTHEMA_VERSION` in `.env` and moves it
  along when you run it again, unless you chose a version there yourself. The Debian one-line
  install checks out the newest release tag; `CSSTHEMA_BRANCH=main` still follows the branch. An
  update stops when a release tag changed after it was published or is not part of `main`.

### Fixed

- Debian: `cssthema-backup verify` and `restore` work again with an external PostgreSQL 16 or
  older. The PostgreSQL 17 tools of Debian 13 set `transaction_timeout`, which those servers
  refuse. Existing backups are fine and need nothing.
- Host check: a host that cannot be read for one round keeps its earlier verdict, so a broken
  theme is no longer reported as fixed and then as new again. Accepting a change waits for a
  running check and clears the ntfy report at once. The check lock outlasts the slowest round,
  and the webhook's answer code is logged.
- A theme bundle with more than 200 versions exports the newest 200 (always with the live
  version), so every export can be imported again.
- Plugins: switching off *Importer* no longer hides the whole Import page; with *Local CSS files*
  off its tab is gone; with *Palettes* off the editor preview still uses the theme's palette; an
  agent push no longer starts the host check when that plugin is off.
- Viewers can use the CSS check (lint) in the editor.
- Bundled themes and *House style on all hosts* never overwrite a theme of your own with the
  same name, also not an unpublished draft; a bundled theme that failed is offered again.
- ntfy: a report that could not be sent is sent on the next round (also "resolved"); an address,
  topic, token or link that is not valid gives an error instead of a server error; texts no
  longer promise backup reports or name units that only exist under ClusterForge.
- URL import: a host name with an empty or too long part is refused instead of failing.
- Removing a service unlinks its themes, so a new import of the same host finds them again.
- Theme set: saving several hosts at the same time no longer loses changes; `index.json` has
  English labels and descriptions next to the Dutch ones.
- Self-update: a running update counts as busy for as long as the update service may run; the
  release check limits repeated checks after an error too.
- The limit on agent pushes sets its counter and expiry together.
- Backup: a file that changes while it is archived is a warning instead of a failed backup. The
  Debian installer's header describes updating a release checkout.
- Uploads just over the limit get the API's clear message instead of a bare 413 from nginx.
- `DEFAULT_LANGUAGE` is case-insensitive, an invalid value no longer blocks the setting in the
  dashboard, and API answers without `Accept-Language` follow the language chosen for the
  installation.
- Docker: the worker also mounts `css-files` (read-only), so the scheduled host check builds a
  host's CSS the same way as the API.

- Editing a palette now makes every theme that uses it publishable again, and publishing puts the
  new colours live. Before, publishing was refused as "no changes" and the old colours stayed.
- Self-update no longer stops with "no folder returned" when the backup prints a note about its
  folder (for example a `BACKUP_DIR` on the root disk).
- The Docker installer creates the first admin account whenever there is no local account yet,
  also when a first attempt failed after writing `.env`.
- Docker installs no longer warn on the dashboard about a missing backup: the warning only
  appears where a backup has run or a backup timer is expected.
- The theme editor preview of an app that builds its pages with JavaScript only showed the app's
  start screen (a logo and a spinner), because pages are fetched without running scripts. The
  preview now says so and offers *Clone with your browser* right there; a clone saved from the
  bookmark opens in the editor straight away. The same notice appears for an app frame whose
  content only comes after JavaScript, and for a snapshot that is only the sign-in page.
- The editor preview of a snapshot can leave out what the host already gets (*Only this theme*),
  so the colours of the live theme on that host no longer hide a new draft.
- *Clone with your browser* first asks whether the texts and images of the page come along, or
  are replaced with examples (recommended): text becomes placeholder text, images and canvases
  in the page become grey blocks of the same size, and the page title and path are left out.
  Sessions, cookies, tokens, passwords and typed input never came along and still do not.
- The first start no longer logs a cache refresh error for every bundled theme: nginx is
  refreshed once after all of them are published.
- Creating or duplicating themes with the same name at the same moment answers 409 for all but
  one, also when the database reports a deadlock or another conflict, instead of an occasional 500.
- The Dutch hint for an expired one-time password named a command that does not exist; it is
  `cssthema-account reset`.
- The one-line Docker installer (`curl … | bash`) stopped after creating the first account and
  never printed the address: the account command read the rest of the script from the pipe.
- Links to internal documents that are not in this repository now point to the documentation
  site.

### Security

- SVG files that come with an imported page (upload, browser clone or agent) are only shown as
  images. A link inside the page can no longer open such a file as its own document.
- The sign-in and account endpoints (`/api/v1/auth`) accept a dashboard session only, not an API
  key.
- A wrong MFA code together with the right password is always in the audit log and sends a
  notification when notifications are on.
- API keys need the scope `themes:publish` for every action that publishes a theme or removes a
  published one; deleting permanently needs a dashboard session.
- Removing or renaming a host binding needs the Admin role when the host would then get the
  scripts of the default binding (`*`).
- The dashboard asks for your password and MFA code (or a new SSO sign-in) before a change to
  scripts or to the scripts of a host. The confirmation counts for 10 minutes.
- Script links in the fixed block of a host (*NPM config*, `regel.py --per-app`) now carry a
  version and an integrity value. Copy those blocks again after updating, and after each change
  to a script; the check on *Hosts* reports blocks that are out of date.
- With notifications on, every change to a script or to the scripts of a host sends one.
- The linter checks paths in a theme the way the browser and nginx read them. A relative path to
  another theme (`@import "name.css"`) never worked on the *Hosts* page and is now an error: write
  `/name.css`. *Last loaded* on *Hosts* only counts pages, not links inside a stylesheet.
- Outgoing requests (page import by URL, NPM import) try every checked address of a host in
  turn, IPv4 first, over a pinned connection. The NPM import now uses the same address check.
  New setting `OUTBOUND_ALLOW` limits outgoing requests to the host names and networks you list.
- Path patterns in the nginx configuration match the whole path, so a trailing newline no
  longer passes.
- API responses that set no caching of their own get `Cache-Control: no-store`.
- *NPM import* shows a block that still uses `$host` instead of `$ct_host` as *outdated rule*,
  with the advice to copy the rule again.
- The API docs pages have their own switch, `API_DOCS`; the API logs a warning at start when
  they are on or when `ENVIRONMENT` is not `production`.
- The host name the NPM rule uses for an invalid `Host` header (`invalid.invalid`) never gets a
  theme or script.
- A `data:` URL in a palette token is only accepted inside `url()`.
- The version number is only shown after signing in; `/healthz` only includes it for requests
  from the machine itself.
- AI proposals are limited per user per hour (`AI_MAX_PER_HOUR`, default 10) and per
  installation per day (`AI_MAX_PER_DAY`, default 50).
- An API key with `snapshots:push` may create at most `AGENT_MAX_NEW_HOSTS_PER_DAY` (default 25)
  new hosts per day; hosts that already exist are not limited.
- Signing out holds when Redis is unavailable: every session of the account is then signed out.
  In Docker, Redis now keeps its data on disk (new volume), so a restart does not bring
  signed-out sessions back. The PostgreSQL and Redis containers run with only the capabilities
  they need.
- New passwords are checked against a list of about 10,000 common leaked passwords.
- The leak scan in CI verifies the checksum of the gitleaks download.
- Documentation: API keys of an account that is temporarily locked after failed sign-ins keep
  working; sign-ins are part of the audit log that an Admin key with `audit:read` can read; the
  `Origin` and `Sec-Fetch-Site` check applies to requests from a browser.

## [0.13.0] - 2026-12-21

Security release: fixes for all findings of a separate AI-assisted security review that need no new
feature, plus stricter defaults. Read *Changed* before updating: some defaults and permissions
are stricter now.

### Changed

- `AUTH_MODE` now defaults to `lokaal` (sign-in required). An installation that should stay open
  must set `AUTH_MODE=geen` explicitly. The API refuses to start with a missing or placeholder
  `SECRET_KEY`; keys shorter than 32 characters only log a warning.
- API keys are now limited to the endpoints of their scopes, and administration (users, API keys,
  settings, plugins) needs a dashboard session. Check that each key has the scopes it uses, for
  example `snapshots:push` for agents.
- Only an Admin signed in to the dashboard can change scripts and the scripts of a host; Editors
  and API keys get `403 forbidden_role`.
- The generated Nginx Proxy Manager blocks changed (host name check, stricter `/alg-thema/`
  location). Copy the blocks again from *Hosts*, or run `scripts/npm/regel.py`, after updating.
- Saving the Authentik settings with an issuer on another host, or the ntfy settings with another
  server, now clears the stored client secret or token: enter it again.
- Development moved to this repository. Every pull request now runs the full test suite (backend,
  frontend, end-to-end, Docker and Debian installs), a dependency audit, and a leak scan that
  rejects secrets, private network addresses and private host names.
- The contributor guides for plugins and translations are English (`docs/ops/plugins.md`,
  `docs/ops/languages.md`), with the Dutch versions as `.nl.md`.
- Unit tests run on Vitest 5.

### Fixed

- Removing empty rules in the editor no longer hangs on large stylesheets and keeps declarations
  between comments.
- Viewers can change their own dashboard language.
- The sign-in page follows the browser language and offers a language switch.
- The user list shows the name and the "you" label separately.
- The Docker backup instructions include the `storage` volume; the security page describes the
  actual cross-site request protection.

### Security

- API-key scopes are enforced per endpoint, deny by default; keys can no longer manage users,
  keys or settings.
- API keys of an account that is disabled, locked or still has to finish its first sign-in are
  refused.
- Scripts that run in themed apps can only be changed by an Admin in a dashboard session.
- Palette tokens and the compiled palette CSS pass the same URL rules as themes.
- Theme URLs that point at `/host/` or `/api/` on the CSS host are refused by the linter.
- Sign-in is rate limited per connection address in nginx; during a lockout only the password
  together with a valid MFA code gets in, and failed attempts no longer extend the lock.
- A wrong current password on *Change password* counts towards the account lock.
- Server-side fetches (URL import, host checks) connect only to the address that passed the
  private-network check, closing a DNS-rebinding window.
- Public bundles are cached under their canonical path only, and error responses are never
  cached.
- The OpenAPI pages are off in production; API responses carry a strict Content-Security-Policy
  and the usual security headers.
- The OIDC issuer must use https (loopback excepted), and discovered endpoints must use https or
  the issuer's origin. Stored SSO and ntfy secrets no longer follow a changed server.
- nginx takes `X-Forwarded-Proto` only from trusted proxies and does not follow symbolic links in
  the css-files directory owned by someone else.
- Agent pushes are capped at 50 MB unpacked, and the per-key push limit keeps working when Redis
  is unavailable.
- Signing out invalidates the session cookie on the server, not only in the browser.
- Uploaded pages lose script tags with loose end tags as well.
- Frontend dependencies updated to close 9 known vulnerabilities reported by `pnpm audit`, two of
  them critical (`vite` and `cross-spawn`). Only build and test tooling was affected; the served
  dashboard did not change.

## [0.12.0] - 2026-12-19

Clone any page with your own browser: signed in, after JavaScript, with its own CSS, images and
fonts, so the editor preview looks like the real app.

### Added

- **Clone with your browser** (*Services*): drag the bookmark to your bookmarks bar, open a page
  of an app (with the menu or dialog open that you want to style) and click it. A panel shows
  what was captured; *Save to cssthema* opens a small window of the dashboard that stores the page
  as a snapshot with your own session, so the bookmark holds no password or API key. When the
  app does not allow that window or pop-ups are blocked, *Download* gives a `.cssthema.json` file
  for *Upload a web page*. The same script can be pasted into the browser console. Works for apps
  behind Authentik and for apps that build everything with JavaScript (shadow DOM, CSS-in-JS,
  lazy-loaded stylesheets, canvas).
- nginx serves the bookmark's files under `/kloon/` with their own headers (no
  Cross-Origin-Opener-Policy, a strict CSP of their own); see `docker/nginx/snippets/kloon-headers.conf`.
- Pages fetched without JavaScript (URL import, ClusterForge, a saved HTML file) that come out
  empty get the status **empty page**, with a hint to use the browser clone.
- **Crash log** (*Admin › About & updates*): the errors of the api and the worker are kept on the
  server (`STORAGE_DIR/crashlog/`, secrets masked, nothing sent anywhere). Turn it on or off,
  export it as a file, clear it, and open a bug report on GitHub with your version filled in.
- *About & updates* shows the update log live while an update runs, and every installation (not
  only one detected as ClusterForge) says how to update when you use ClusterForge, so the nodes
  stay in step.

### Changed

- `vastleggen.py` uses the same capture script as the bookmark (`frontend/public/kloon/pagina.js`;
  `scripts/capture/sync.py` keeps the copy in step). Stylesheets now come from the app's own source
  instead of the browser's rules, which lost declarations such as `border: 1px solid var(--x)`;
  images and fonts the page really uses are embedded, so the preview shows them; a canvas keeps
  its transparency. `--zonder-bestanden` leaves images and fonts out.
- The editor preview keeps the order of the app's stylesheets and `<style>` blocks and honours
  their `media` attribute, so a print stylesheet no longer colours the screen.


## [0.11.0] - 2026-12-18

More colours and effects, own themes built by a script, and every bundled theme ready to pick
right after installing or updating.

### Added

- **All bundled themes selectable out of the box.** On startup the api publishes every theme
  from `themes/` that is not on the server yet (`alg-*`, `alg-var-*`, `eigen-*`, `eigen-var-*`,
  house style) and puts the scripts (`algemeen.js`, `eigen-gloed.js`, `eff-*.js`) next to the
  hand-made CSS, so they show up on *Hosts* without importing anything. Existing themes are left
  alone, and each name is offered once: a theme you delete does not come back. Turn it off with
  `BUNDLED_THEMES=false`.
- **Own themes built by a script**: `scripts/themes/eigen.py` builds every `eigen-<app>.css` from
  one shared style (`scripts/themes/eigen/stijlen/glas/`: tokens, base and building blocks per
  kind of element) and one file per app with that app's own selectors
  (`scripts/themes/eigen/projecten/`). After a GUI change in an app you edit its project file;
  for a new design you add a style and run `--stijl <name>`, and every own theme gets it at once.
  The output is the same as the hand-written themes of 0.10.1.
- **Two more own themes**: `eigen-aiverslag` (AI-verslag GUI V2) and `eigen-cssthema` (the
  cssthema dashboard itself). Both map the app's own variables to the `--eigen-*` tokens, so every
  `eigen-var-*` colour variant works there too.
- `make themes` and `make themes-check` (also part of `make lint`), and the release workflow
  checks that all generated themes match their scripts.
- **14 more colour variants** (46 dark variants in all): Night Owl, Palenight, Horizon, Cobalt2,
  Zenburn, Oxocarbon, Poimandres and Flexoki, plus six of my own: Midnight (gold on night blue),
  Coral, Ruby, Lime, Circuit board and Halloween. Each as `alg-var-*` for the general theme and
  as `eigen-var-*` for the own themes, generated by `scripts/themes/varianten.py` with the 4.5:1
  contrast check, and listed in the **Colour** column on *Hosts*.
- **8 more JS effects** in `themes/effecten/` (22 in all): fireworks that aim at the mouse
  (`eff-vuurwerk`), a school of fish that flees from the cursor and comes to eat where you click
  (`eff-vissen`), a sea with waves (`eff-golven`), circuit-board traces with light pulses
  (`eff-circuit`), a radar screen (`eff-radar`), particles that follow a flow and leave silky
  trails (`eff-stroming`), drifting fog that opens around the mouse (`eff-mist`) and a field of
  compass needles that point at the mouse (`eff-kompas`). Built on the same shared core as the
  other effects: they take the accent of the colour variant, respect `prefers-reduced-motion`
  and can be tuned or switched off in CSS (`--eff-*`).

### Fixed

- `make lint typecheck test` is green again: import order and two simplifications flagged by
  ruff, two README tables formatted by prettier, and a backend test that read an install guide
  that is not part of the public repository.
- Frontend upload tests on Node 24.20 and later: the tests now use Node's own `Blob`, `File` and
  `FormData`, because Node's `fetch` dropped the contents of a jsdom file.

## [0.10.1] - 2026-12-17

The dashboard and the server now speak English or Dutch all the way through, not only in the
screens.

### Fixed

- **Server messages in your language.** About 100 texts from the server still reached the
  dashboard in Dutch when you had picked English: errors from *Import page by URL*, page and
  capture-zip uploads and script uploads, the reasons on *Hosts* (bulk changes, house style,
  NPM config, import of bindings), the reasons for skipped files and drafts, the pitfalls in the
  page analysis, the result of the ntfy test, the status and step of a self-update, and the
  version message of a rollback or a bulk publish. They now follow the language of the
  dashboard, like the other error messages.
- The **AI proposal** writes its CSS comments and its explanation in your language instead of
  always in Dutch.
- The **theme-check webhook** (`HOST_CHECK_WEBHOOK_URL`) uses the default language of the
  installation, like the ntfy notifications.
- "Server cannot be reached" is shown in your language on every screen, instead of the
  browser's "Failed to fetch".
- A stack with two base themes on *Hosts* now names them as `a + b` (no Dutch "en" in the English
  message).

### Changed

- **Server commands print English**, like `install.sh` and `cssthema-account` already did:
  `cssthema-backup`, `cssthema-ontdek`, `cssthema-melding`, `cssthema-update` and the container
  start-up. The Dutch command names and options keep working; new English options are
  `cssthema-ontdek --list/--insecure` and `cssthema-update --request`, and `cssthema-backup
  restore` accepts `yes` as well as `ja`.
- A test now checks every server text that ends up in an answer (also through helper functions
  and reason fields), so a new text without an English translation fails the build.

## [0.10.0] - 2026-12-16

### Added

- **Own themes for four more of my apps** in `themes/eigen/`: `eigen-media` (media platform),
  `eigen-lokale-ai`, `eigen-modlab` and `eigen-pentest`, in the same aiverslag style as
  `eigen-vaultx` and `eigen-clusterforge`. The pentest theme leaves the light client report
  untouched.
- **27 new colour variants**: Tokyo Night, Solarized, One Dark, Monokai, Rosé Pine, Everforest,
  Kanagawa, Ayu Mirage, GitHub Dark, Material Ocean, Synthwave, Cyberpunk, Matrix, Amber, Forest,
  Sunset, Sakura, Volcano, Amethyst, Ice, OLED black, Cosmos, Northern lights, Christmas, Desert,
  Storm and Coffee (32 dark variants in all), each as `alg-var-*` for the general theme and as
  `eigen-var-*` for the own themes, plus `eigen-var-licht`. All generated by
  `scripts/themes/varianten.py` with the 4.5:1 contrast check.
- **14 JS effects that follow the mouse** in `themes/effecten/`, one script each, separate from
  the colours: snow, stars with constellations around the mouse, matrix rain, fireflies,
  bubbles, sakura blossom, northern lights, a synthwave grid, hexagons, sparks, rain with an
  umbrella above the cursor, a spotlight, a cursor trail and tilting cards. They react to clicks
  too, take the accent of the colour variant, respect `prefers-reduced-motion`, pause in a
  hidden tab and can be tuned or switched off in CSS (`--eff-*`). Generated from one shared core
  by `scripts/themes/effecten.py`; `pnpm e2e:themes` tests every effect.
- The **Colour** column on *Hosts* lists the new variants and picks `eigen-var-*` for a host with
  an own theme. *Theme updates from the repo* now also covers `themes/eigen/`, and the house
  style button also publishes scripts from `themes/eigen/` and `themes/effecten/`.
- `algemeen.js` can draw the network in a colour with `--alg-netwerk-kleur` (r, g, b); the
  variants leave it grey.
- **Bilingual theme library**: `themes/README.md`, `themes/eigen/README.md`,
  `themes/huisstijl/README.md` and `themes/effecten/README.md` in English, with Dutch
  `README.nl.md` next to them; the theme package on *Hosts* has an English `README.txt` next to
  `LEESMIJ.txt`; `docs/ops/languages.md` explains the languages in English.

### Changed

- The own themes use tokens for every colour (new: `--eigen-vlak`, `--eigen-accent`,
  `--eigen-focus`, `--eigen-knop-tekst` …), so a variant recolours all of them; ClusterForge's
  Tailwind slate scale is now mixed from the tokens.
- The network of `algemeen.js` no longer gives way to the effects of cssthema: it stays next
  to them (it still makes way for an app that draws its own network).
- The CSS template made from a page in the editor and the starter template of a new theme follow
  the language of the dashboard (English comments and variable names for English users); the
  "session expired" message is translated as well.
- The theme docs mention the ready-made themes, colour variants and effects (English and Dutch).

## [0.9.2] - 2026-12-15

### Fixed

- Signing in (and every other change) over plain `http://<ip>:<port>`, without a reverse proxy
  in front, no longer fails with "Changes are only possible from the dashboard itself". The
  built-in nginx now passes the `Host` header with its port to the API, so the `Origin` of the
  browser matches. Requests from another site or another port are still refused.

## [0.9.1] - 2026-12-14

A small release that makes the **shared theme set** easy to try: one set of `--ct-*` colour
tokens and six built-in themes that you inject into your own apps with a single reverse-proxy
block, so the user picks a theme once and every app follows. The plugin is marked
*Experimental*: names and tokens may still change before 1.0.

![Shared theme set](https://raw.githubusercontent.com/jbogaert-labs/lookforge/v0.9.1/docs/assets/screenshots/theme-set.png)

### Added

- **Demo page** at `/ct/demo.html`: a sample app built only on the `--ct-*` tokens and the
  optional `.ct-*` classes, with a theme picker. Open it from **Shared theme set › Try the demo
  page**, or proxy it into any host to see the set at work before you touch your own CSS.
- **Documentation**: a new [Shared theme set](https://docs.jbogaert.be/lookforge/theme-set/) page
  (English and Dutch): what is in the set, how to inject it with Nginx Proxy Manager or plain
  nginx `sub_filter`, the precedence rules and how to bundle the set in your own app.

### Changed

- The NPM block on the Shared theme set page now has its comments in the language of the
  dashboard (English or Dutch).
- Missing files under `/ct/` answer with an English comment.

### Upgrading

No database migration and no configuration change. Turn on the plugin under
**Admin › Plugins › Shared theme set** if it is off.

## [0.9.0] - 2026-12-14

First public release: one self-hosted place to design, version and distribute CSS themes for
every web app behind your reverse proxy. It is feature complete and runs daily on a three-node
homelab cluster; 0.9 leaves room to settle the public API and the configuration names based on
your feedback before 1.0.

![Demo](https://raw.githubusercontent.com/jbogaert-labs/lookforge/v0.9.0/docs/assets/screenshots/demo.gif)

### Highlights

- **Live editor** with a preview on a snapshot of the real app page, drafts and published
  versions, diff and rollback.
- **One reverse-proxy rule for all hosts** (Nginx Proxy Manager or plain nginx `sub_filter`);
  per host you pick the theme stack in the dashboard.
- **House style** for all apps at once, light/dark following the device, plus a theme per app.
- **Shared theme set** (`--ct-*` tokens, six built-in themes) that your own apps can use too.
- **Drift check**: a notification when an app update breaks a theme.
- **Accounts with password and MFA**; Authentik (OIDC) as an optional extra login, never a
  replacement. Roles admin, editor and viewer, API keys with scopes, audit log.
- **Plugins** you switch on or off: NPM integration, importer, palettes, contrast check, version
  detection, AI proposals, ntfy notifications, About & updates. Plugins marked *Experimental*
  may still change.
- **About & updates**: version, new releases with notes, and a one-click self-update with
  backup, health check and automatic rollback (Debian installs).
- **English and Dutch**, per user with a default per installation; a new language is one folder
  of translation files.
- **No telemetry.** The only outgoing call you did not configure yourself is the release check
  to GitHub when an admin opens About & updates.

### Install

Linux (installs Docker if needed; run again to update):

```bash
curl -fsSL https://docs.jbogaert.be/lookforge/install.sh | bash
```

Windows (PowerShell, with Docker Desktop):

```powershell
irm https://docs.jbogaert.be/lookforge/install.ps1 | iex
```

Requirements, Debian without Docker and Docker Compose by hand: see the
[installation guide](https://docs.jbogaert.be/lookforge/install/). Images:
`ghcr.io/jbogaert-labs/cssthema-web`, `-api` and `-worker`, tag `v0.9.0` (amd64 and arm64).
Want to look around first? Run `docker compose exec api cssthema-demo` for made-up themes and
hosts.

### Good to know

- The dashboard is meant for your LAN or behind your identity provider; the public CSS domain
  only serves CSS and scripts.
- Database migrations run automatically when the api starts. Make a backup before updating.
- Messages from the server (logs, CLI output) are still in Dutch; the dashboard, API errors and
  the documentation are in English and Dutch.
- Licensed under the GNU AGPL-3.0.

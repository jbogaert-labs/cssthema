<p align="center">
  <img src="docs/assets/logo.svg" alt="LookForge" width="96">
</p>

<h1 align="center">LookForge</h1>

<p align="center">
  <b>LookForge: one look for all your self-hosted apps</b><br>
  Manage themes and colour palettes in one place and apply them to every service behind your reverse proxy.<br>
  <sub>The images and commands are called <code>cssthema</code>.</sub><br>
  English · <a href="README.nl.md">Nederlands</a>
</p>

<p align="center">
  <a href="https://github.com/jbogaert-labs/lookforge/releases"><img src="https://img.shields.io/github/v/release/jbogaert-labs/lookforge?include_prereleases" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/jbogaert-labs/lookforge" alt="License"></a>
  <!-- Activated after the security test round:
  <a href="https://scorecard.dev/viewer/?uri=github.com/jbogaert-labs/lookforge"><img src="https://api.scorecard.dev/projects/github.com/jbogaert-labs/lookforge/badge" alt="OpenSSF Scorecard"></a>
  <a href="https://github.com/jbogaert-labs/lookforge/actions/workflows/codeql.yml"><img src="https://github.com/jbogaert-labs/lookforge/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a>
  <a href="https://www.bestpractices.dev/projects/PROJECT_ID"><img src="https://www.bestpractices.dev/projects/PROJECT_ID/badge" alt="OpenSSF Best Practices"></a>
  -->
</p>

<p align="center">
  <a href="https://docs.jbogaert.be/lookforge/"><b>📖 Documentation</b></a> ·
  <a href="https://github.com/orgs/jbogaert-labs/discussions">💬 Questions &amp; ideas</a> ·
  <a href="https://github.com/sponsors/Jonasz1996">💖 Sponsor</a> ·
  <a href="https://buymeacoffee.com/jbogaertlabs">☕ Buy me a coffee</a>
</p>

<p align="center">
  <img src="docs/assets/screenshots/dashboard.png" alt="LookForge dashboard" width="900">
</p>

<details>
<summary>More screenshots</summary>

| | |
|---|---|
| ![Themes](docs/assets/screenshots/themes.png) | ![Palettes](docs/assets/screenshots/palettes.png) |
| ![Hosts](docs/assets/screenshots/hosts.png) | ![Services](docs/assets/screenshots/services.png) |

</details>

> [!WARNING]
> **Early stage.** LookForge styles my own homelab every day, but themes for third-party apps can break when those apps update. Expect breaking changes before v1.0.

## Key features

- **Themes and palettes**: build a theme once, switch colours for all your apps at the same time.
- **Per host or service**: choose which apps get which theme, and keep exceptions.
- **Works with your reverse proxy**: the theme is injected via Nginx Proxy Manager (bulk script included), no changes to the apps themselves.
- **Import** existing themes and CSS.
- **Users and roles**, local login with MFA, SSO (OIDC) as an optional extra.
- **Lightweight**: about 300 MB RAM in use, including the database.
- English and Dutch interface, built-in **About &amp; updates**.

## Quick start

**Linux** (Debian, Ubuntu, Proxmox LXC, … with or without Docker installed):
```bash
curl -fsSL https://docs.jbogaert.be/lookforge/install.sh | bash
```
On a minimal Debian: apt install curl first; as root, leave out sudo.

**Windows** (PowerShell, Docker Desktop):
```powershell
irm https://docs.jbogaert.be/lookforge/install.ps1 | iex
```

The script checks your system, offers to install Docker, creates a `.env` with random secrets and starts LookForge.
Running the same command again updates it; your `.env` is never overwritten.
Then open the URL it prints and sign in with the first admin account it shows (one-time password); you then choose your own password and set up MFA.
Last step: put a host for your CSS domain in your reverse proxy and set that address as `PUBLIC_BASE_URL` in `/opt/cssthema/.env` (see [After the install](https://docs.jbogaert.be/lookforge/install/#after-the-install)).

## Requirements

| | Minimum | Recommended |
|---|---|---|
| CPU | 1 core (amd64 or arm64) | 1 core |
| RAM | 512 MB (about 300 MB in use) | 1 GB |
| Disk | 3 GB (2 GB on Debian without Docker) | 5 GB |
| Software | Docker with Compose 2.20+ | a reverse proxy, e.g. Nginx Proxy Manager |
| Container | Proxmox LXC: unprivileged, with nesting and keyctl enabled. | |

Without optional parts. With all plugins and real use, and on Windows (Docker Desktop needs 4 GB RAM), see [Installation](https://docs.jbogaert.be/lookforge/install/).

## Other ways to install

- **Docker Compose by hand**: download [`compose.yaml`](compose.yaml) and [`deploy/docker/env.example`](deploy/docker/env.example) (save it as `.env`), fill in the secrets, start it and create your account. The exact commands: [Docker Compose by hand](https://docs.jbogaert.be/lookforge/install/#docker-compose-by-hand).
- **High availability with ClusterForge**: install LookForge as an app on a 3-node ClusterForge cluster. See [ClusterForge](https://github.com/jbogaert-labs/clusterforge).

## Documentation

[Installation](https://docs.jbogaert.be/lookforge/install/) ·
[Reverse proxy](https://docs.jbogaert.be/lookforge/reverse-proxy/) ·
[Themes](https://docs.jbogaert.be/lookforge/themes/) ·
[Updating](https://docs.jbogaert.be/lookforge/updating/) ·
[Security](https://docs.jbogaert.be/lookforge/security/)

## Security

Found a vulnerability? Please **do not** open a public issue. Report it privately as described in [SECURITY.md](SECURITY.md).

## Support the project

LookForge is free. If it helps you, you can [💖 sponsor me on GitHub](https://github.com/sponsors/Jonasz1996) or [☕ buy me a coffee](https://buymeacoffee.com/jbogaertlabs). It keeps the updates coming.

## About this project

Built by a sysadmin as a homelab hobby, developed with the help of AI (Claude) and tested daily on a multi-node Proxmox cluster.
The code is largely "vibe-coded" with Claude: I design, test and run it, the AI writes most of the code. Review it like you would any young project before trusting it with important data.

## License

[GNU AGPL-3.0](LICENSE). You may use, change and share it; if you offer a modified version as a service, you must share your changes too. This covers everything in this repository, including the scripts, extensions and clients.

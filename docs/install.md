# Install

LookForge: one look for all your self-hosted apps. LookForge (the repository and the commands
are still called `cssthema`) runs in Docker on a small Linux host or on a Windows PC. Pick one
way.

## Requirements

Measured on fresh test installs: LookForge uses about 290 MB RAM right after the install and up
to 370 MB while you work with it, and 1.0–1.4 GB disk. With 256 MB the api is stopped for lack
of memory.

### Without optional parts

Themes, editor, publishing and the Hosts page; plugins off, no demo data.

|  | Minimum | Recommended |
|---|---|---|
| CPU | 1 core, 64-bit (amd64 or arm64) | 1 core |
| RAM, Linux (Docker or Debian without Docker) | 512 MB | 1 GB |
| RAM, Windows with Docker Desktop | 4 GB | 8 GB |
| Disk (free), Debian without Docker | 2 GB | 5 GB |
| Disk (free), Linux with Docker | 3 GB | 5 GB |
| Disk (free), Windows with Docker Desktop | 10 GB | 20 GB |
| Software | Linux with Docker Engine and Docker Compose 2.20, Debian 12/13 without Docker, or Windows 10/11 (64-bit) with Docker Desktop | Current Docker release on Debian 12/13 or Ubuntu 24.04 LTS |
| Container | Proxmox LXC: unprivileged, with nesting and keyctl enabled. | |

### With everything

All plugins on (NPM integration, importer, palettes, AI proposals, theme set, ntfy
notifications, About & updates), demo data, and real use: dozens of apps with snapshots,
screenshots, versions and backups.

|  | Minimum | Recommended |
|---|---|---|
| CPU | 1 core | 2 cores |
| RAM, Linux (Docker or Debian without Docker) | 1 GB | 2 GB |
| RAM, Windows with Docker Desktop | 4 GB | 8 GB |
| Disk (free), Debian without Docker | 5 GB | 10 GB |
| Disk (free), Linux with Docker | 5 GB | 10 GB |
| Disk (free), Windows with Docker Desktop | 10 GB | 20 GB |

Notes:

- **Windows**: Docker Desktop runs a Linux VM (WSL 2) and has its own minimum of 4 GB RAM,
  whatever LookForge needs.
- **First install and updates on Debian without Docker** build the dashboard on the host:
  that needs about 2 GB free RAM (RAM plus swap) for a few minutes. The Docker installs download
  ready-made images and build nothing.
- **Capture tooling** (`vastleggen.py` with Playwright and Chromium) runs on your own PC, not on
  the server: about 1 GB disk and 0.5 GB RAM while capturing.
- **Local AI** for the AI proposals is not included: the model decides the RAM/VRAM (for example
  qwen3:0.6b about 0.5 GB, 8B models about 5–6 GB).

The install scripts check the values of *Without optional parts* before they change anything.
Below the minimum the Docker script stops (set `SKIP_CHECKS=1` to continue anyway); between
minimum and recommended it warns and goes on. The Debian script without Docker only warns.

## Linux with Docker (one line)

```bash
curl -fsSL https://docs.jbogaert.be/lookforge/install.sh | bash
```

On a minimal Debian: apt install curl first; as root, leave out sudo.

The script:

- checks the CPU (amd64 or arm64), RAM and free disk space;
- offers to install Docker with the official script from get.docker.com when it is missing
  (the question defaults to yes, `[Y/n]`; `NONINTERACTIVE=1` in front of `bash` answers yes
  without asking), and checks Compose v2;
- downloads `compose.yaml` of the newest release into `/opt/cssthema` and writes a `.env` with random secrets
  (`chmod 600`);
- runs `docker compose pull` and `docker compose up -d`;
- prints the dashboard address, the CSS address, a first admin account `admin@cssthema` with a
  temporary password and the link to this documentation.

**Update**: run the same command again. It installs the newest release;
your data and the settings in `.env` stay, only `CSSTHEMA_VERSION` moves along.

Want to read the script first? Download it, read it, then run `bash install.sh`. Settings for
the first run go in front of `bash`, for example
`HTTP_PORT=8081 DEFAULT_LANGUAGE=nl bash install.sh`. All options are listed at the top of
[install.sh](install.sh).

## Docker Compose by hand

The same as the script, step by step. Replace `v1.2.3` with the
[newest release](https://github.com/jbogaert-labs/lookforge/releases):

```bash
sudo mkdir -p /opt/cssthema/css-files && cd /opt/cssthema
sudo curl -fsSLO https://raw.githubusercontent.com/jbogaert-labs/lookforge/v1.2.3/compose.yaml
sudo curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/lookforge/v1.2.3/deploy/docker/env.example -o .env
sudo chown 10001 css-files && sudo chmod 600 .env
for key in POSTGRES_PASSWORD SECRET_KEY ENCRYPTION_KEY REDIS_PASSWORD; do
    sudo sed -i "s/^$key=.*/$key=$(openssl rand -hex 32)/" .env
done
sudo sed -i 's/^CSSTHEMA_VERSION=.*/CSSTHEMA_VERSION=v1.2.3/' .env
sudo docker compose up -d --wait
sudo docker compose exec api cssthema-account new you@example.com --role admin
```

The last command prints a one-time password for your first sign-in. LookForge runs as user 10001
and stores the scripts of the themes in `css-files`; if that user cannot write there, those
scripts are missing until you fix the owner and restart.

In `.env`, add the network of your PC to `TRUSTED_PROXIES`, for example
`TRUSTED_PROXIES=172.16.0.0/12,192.168.0.0/16`, and run `sudo docker compose up -d` again.
Otherwise the dashboard only shows which address is not allowed yet.

## Windows (one line)

In PowerShell:

```powershell
irm https://docs.jbogaert.be/lookforge/install.ps1 | iex
```

The script checks RAM and free disk space, offers to install Docker Desktop with
`winget install -e --id Docker.DockerDesktop` when it is missing (then start Docker Desktop and run
the command again), and tells you clearly when Docker Desktop is not running. It installs in
`%USERPROFILE%\cssthema`, writes a `.env` with secrets from the Windows random number generator,
starts LookForge and opens the dashboard in your browser. Run it again to update. Options are
listed at the top of [install.ps1](install.ps1).

## Debian 13 without Docker

Everything directly on the host (nginx, PostgreSQL, Redis, no containers), as root in an empty
container (LXC) or VM. This is a different script from the Docker one-liner above: it installs
git, downloads LookForge into `/opt/cssthema` (the newest release) and sets everything up. Run the same
line again to update. `CSSTHEMA_VERSION=v1.2.3` in front of `bash` picks a release;
`CSSTHEMA_BRANCH=main` follows the development branch.

```bash
curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/lookforge/main/deploy/debian/install.sh | TRUSTED_PROXIES=192.0.2.0/24 PUBLIC_BASE_URL=https://css.example.com bash
```

On a minimal Debian: apt install curl first; as root, leave out sudo.

Replace `192.0.2.0/24` with the network of your PC and `https://css.example.com` with your public
CSS domain. The dashboard is on `http://<IP of the container>/` (LAN only); `DASHBOARD_HOST` is
only needed when you also open it through a name in your reverse proxy.
The script installs nginx, PostgreSQL, Redis and the app, a nightly backup and the self-update,
and prints the dashboard address and a first admin account. The same requirements apply.

## ClusterForge

ClusterForge users pick the LookForge template (three nodes, high availability). ClusterForge
then manages updates and backups; the self-update in LookForge is switched off.

## After the install

1. Open `http://<IP of the host>:8080/` (Windows: `http://localhost:8080/`; Debian without
   Docker: port 80) and log in with the account the script printed. Choose your own password
   and scan the MFA QR code.
2. In your reverse proxy, create a host for your public CSS domain (for example
   `https://css.example.com`) that forwards to LookForge, without sign-in.
3. Set that address as `PUBLIC_BASE_URL`: in `/opt/cssthema/.env` (Docker; then
   `cd /opt/cssthema && sudo docker compose up -d`) or `/etc/cssthema/cssthema.env` (Debian
   without Docker; then `sudo systemctl restart cssthema-api cssthema-worker`). Until you do,
   the rule for your proxy points at `http://localhost:8080` and does nothing; the dashboard
   and the **Hosts** page warn about it.
4. Open **Hosts** in the dashboard and copy the rule for your proxy hosts. The **First steps**
   card on the dashboard shows what is still left.

### More users

An admin adds accounts on **Users › New user**; the dashboard shows a one-time password once.
On the server you can do the same, for example when nobody can sign in any more:

```bash
docker compose exec api cssthema-account new <email> --role viewer
```

Run it in `/opt/cssthema`. Roles are `viewer`, `editor` and `admin`. On Debian without Docker:
`sudo cssthema-account new <email> --role viewer`. At the first sign-in the user chooses their
own password and sets up MFA.

## Uninstall

!!! warning
    This removes LookForge with all its data: themes, versions, palettes, accounts and the
    database. Make a backup first if you may want any of it back.

Docker:

```bash
cd /opt/cssthema && sudo docker compose down -v --rmi all
sudo rm -rf /opt/cssthema
```

`down -v` also removes the volumes (database and stored files), `--rmi all` the images. Then
remove the rule from your proxy hosts.

Windows: in PowerShell, `cd $env:USERPROFILE\cssthema; docker compose down -v --rmi all`, then
delete the folder `%USERPROFILE%\cssthema`.

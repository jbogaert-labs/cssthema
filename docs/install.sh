#!/usr/bin/env bash
# LookForge (cssthema): install or update with Docker in one line (Linux, amd64 or arm64).
# LookForge: one look for all your self-hosted apps.
#
#   curl -fsSL https://docs.jbogaert.be/lookforge/install.sh | bash
#
# What it does:
#   1. checks the CPU architecture, RAM and free disk space against the minimum requirements;
#   2. offers to install Docker (get.docker.com) when it is missing, and checks Compose v2;
#   3. makes a backup when LookForge is already installed, and downloads compose.yaml from github.com/jbogaert-labs/lookforge (the release being installed) into /opt/cssthema;
#   4. writes /opt/cssthema/.env with random secrets (chmod 600), only the first time (later
#      runs only add what is missing, such as REDIS_PASSWORD);
#   5. runs `docker compose pull` and `docker compose up -d`, creates a first admin account on
#      a new install, and prints the address and the documentation link.
# Running the same command again updates LookForge to the newest release. An existing .env keeps
# your settings; only CSSTHEMA_VERSION moves along, unless you chose a version there yourself.
#
# Optional environment variables (put them in front of `bash`):
#   NONINTERACTIVE=1   no questions: install Docker without asking when it is missing
#   CSSTHEMA_DIR       install folder (default /opt/cssthema)
#   HTTP_PORT          port on this host (default 8080; first install only)
#   PUBLIC_BASE_URL    https address your apps load the CSS from (first install only)
#   TRUSTED_PROXIES    networks that may use the dashboard (first install only)
#   REAL_IP_PROXIES    IP address of your reverse proxy (first install only)
#   DEFAULT_LANGUAGE   en or nl (default en; first install only)
#   ADMIN_EMAIL        first admin account (default admin@cssthema)
#   CSSTHEMA_VERSION   release to install, e.g. v1.2.3 (default the newest release)
#   SKIP_BACKUP=1      update without making a backup first
#   SKIP_CHECKS=1      continue even when the host is below the minimum requirements
#   CSSTHEMA_LOCAL_COMPOSE=<file>, CSSTHEMA_PULL=0   for tests and offline installs
#
# Nothing is sent anywhere except the downloads from GitHub, GHCR and Docker.
set -euo pipefail

# Requirements for "Linux with Docker", "Without optional parts" (measured: about 290 MB in use
# right after the install, up to 370 MB while working); the same values are in the README and on
# the Install page. Below the minimum the script stops, between
# minimum and recommended it warns.
MIN_RAM_MB=512
REC_RAM_MB=1024      # 1 GB
MIN_DISK_GB=3
REC_DISK_GB=5
MIN_COMPOSE="2.20.0"

REPO="jbogaert-labs/lookforge"
DOCS_URL="https://docs.jbogaert.be/lookforge/"
DIR="${CSSTHEMA_DIR:-/opt/cssthema}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@cssthema}"
HTTP_PORT="${HTTP_PORT:-8080}"

say() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }
fail() {
    printf '\033[1;31mLookForge install:\033[0m %s\n' "$*" >&2
    exit 1
}

# Root or sudo: /opt and Docker need it.
SUDO=()
if [ "$(id -u)" -ne 0 ]; then
    command -v sudo >/dev/null 2>&1 || fail "run this as root, or install sudo."
    SUDO=(sudo)
fi
as_root() { ${SUDO[@]+"${SUDO[@]}"} "$@"; }

ask_yes() {
    # ask_yes "question": yes with NONINTERACTIVE=1, otherwise asks on the terminal.
    if [ "${NONINTERACTIVE:-0}" = 1 ]; then
        return 0
    fi
    if ! { exec 3</dev/tty; } 2>/dev/null; then
        fail "no terminal to ask: run again with NONINTERACTIVE=1 in front of bash to answer yes."
    fi
    # Enter means yes: [Y/n].
    local answer=""
    printf '%s [Y/n] ' "$1" >/dev/tty
    read -r answer <&3 || true
    exec 3<&-
    case "$answer" in
        n | N | no | NO | nee | NEE) return 1 ;;
        *) return 0 ;;
    esac
}

# version_ge 2.24.1 2.20.0 -> true
version_ge() {
    [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n 1)" = "$2" ]
}

free_gb() {
    # Free space in GB on the filesystem that holds $1 (or its nearest existing parent).
    local path="$1"
    while [ ! -e "$path" ] && [ "$path" != / ]; do
        path="$(dirname "$path")"
    done
    df -Pk "$path" | awk 'NR == 2 { printf "%d", $4 / 1048576 }'
}

below_minimum() {
    if [ "${SKIP_CHECKS:-0}" = 1 ]; then
        warn "$* (continuing because SKIP_CHECKS=1)"
    else
        fail "$* Set SKIP_CHECKS=1 to continue anyway."
    fi
}

# --- 1. Host checks --------------------------------------------------------------------------
[ "$(uname -s)" = Linux ] || fail "this script is for Linux; on Windows use install.ps1 ($DOCS_URL)."
command -v curl >/dev/null 2>&1 || fail "curl is not installed."

case "$(uname -m)" in
    x86_64 | amd64) arch=amd64 ;;
    aarch64 | arm64) arch=arm64 ;;
    *) fail "CPU architecture $(uname -m) is not supported; LookForge needs amd64 or arm64." ;;
esac
cpus="$(nproc 2>/dev/null || echo 1)"
say "CPU: $arch, $cpus core(s)"

ram_mb="$(awk '/^MemTotal:/ { printf "%d", $2 / 1024 }' /proc/meminfo)"
say "RAM: ${ram_mb} MB"
# A machine with 512 MB reports a little less as MemTotal (kernel, firmware): allow 10%.
if [ "$ram_mb" -lt $((MIN_RAM_MB * 9 / 10)) ]; then
    below_minimum "LookForge with Docker needs at least ${MIN_RAM_MB} MB RAM, this host has ${ram_mb} MB."
elif [ "$ram_mb" -lt $((REC_RAM_MB * 9 / 10)) ]; then
    warn "$((REC_RAM_MB / 1024)) GB RAM is recommended; with all plugins and real data 2 GB."
fi

# --- 2. Docker and Compose v2 ----------------------------------------------------------------
if ! command -v docker >/dev/null 2>&1; then
    say "Docker is not installed."
    if ask_yes "Install Docker now with the official script from get.docker.com?"; then
        tmp_docker="$(mktemp)"
        curl -fsSL https://get.docker.com -o "$tmp_docker" || fail "could not download get.docker.com."
        as_root sh "$tmp_docker"
        rm -f "$tmp_docker"
        as_root systemctl enable --now docker >/dev/null 2>&1 || true
    else
        fail "Docker is needed. Install it (https://docs.docker.com/engine/install/) and run this command again."
    fi
fi
as_root docker info >/dev/null 2>&1 ||
    fail "Docker is installed but not running. Start it (systemctl start docker) and run this command again."

compose_version="$(as_root docker compose version --short 2>/dev/null || true)"
compose_version="${compose_version#v}"
[ -n "$compose_version" ] ||
    fail "Docker Compose v2 is missing (the 'docker compose' plugin). Install docker-compose-plugin, or Docker from get.docker.com."
version_ge "$compose_version" "$MIN_COMPOSE" ||
    fail "Docker Compose $compose_version is too old; LookForge needs $MIN_COMPOSE or newer."
say "Docker Compose $compose_version"

# Disk: the images and the database live in Docker's data folder.
docker_root="$(as_root docker info --format '{{.DockerRootDir}}' 2>/dev/null || echo /var/lib/docker)"
disk_gb="$(free_gb "$docker_root")"
say "Free disk space for Docker ($docker_root): ${disk_gb} GB"
if [ "$disk_gb" -lt "$MIN_DISK_GB" ]; then
    below_minimum "LookForge needs at least $MIN_DISK_GB GB free disk space, $docker_root has ${disk_gb} GB."
elif [ "$disk_gb" -lt "$REC_DISK_GB" ]; then
    warn "$REC_DISK_GB GB free disk space is recommended; with all plugins and real data 10 GB (snapshots, screenshots, backups)."
fi

# --- 3. Release and compose.yaml -------------------------------------------------------------
# A fixed release (compose.yaml and images), never the branch main or the tag `latest`: those can
# change at any moment. $DIR/.release holds the version this script chose; a different value of
# CSSTHEMA_VERSION in .env is your own choice and stays.
is_release() { [[ "$1" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]; }

env_version=""
if as_root test -e "$DIR/.env"; then
    env_version="$(as_root sed -n 's/^CSSTHEMA_VERSION=//p' "$DIR/.env" | tail -n 1)"
fi
chosen="$(as_root cat "$DIR/.release" 2>/dev/null || true)"
version="${CSSTHEMA_VERSION:-}"
manage_version=yes
if [ -n "${CSSTHEMA_LOCAL_COMPOSE:-}" ]; then
    version="${version:-latest}"
    manage_version=no
elif [ -z "$version" ] && [ -n "$env_version" ] && [ "$env_version" != latest ] &&
    [ "$env_version" != "$chosen" ]; then
    version="$env_version"
    manage_version=no
    say "Staying on version $version, set in $DIR/.env"
fi
case "$version" in [0-9]*) version="v$version" ;; esac
compose_ref="$version"
if [ -z "${CSSTHEMA_LOCAL_COMPOSE:-}" ] && ! is_release "$version"; then
    # Empty, `latest` or a series such as v1.2: compose.yaml comes from the newest release.
    latest_url="$(curl -fsSL -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest")" ||
        fail "could not look up the newest release on github.com."
    compose_ref="${latest_url##*/}"
    is_release "$compose_ref" || fail "could not look up the newest release on github.com (got: $compose_ref)."
    version="${version:-$compose_ref}"
fi
COMPOSE_URL="https://raw.githubusercontent.com/$REPO/$compose_ref/compose.yaml"

say "Installing LookForge $version in $DIR"
as_root mkdir -p "$DIR/css-files"
tmp_compose="$(mktemp)"
trap 'rm -f "$tmp_compose"' EXIT
if [ -n "${CSSTHEMA_LOCAL_COMPOSE:-}" ]; then
    cp "$CSSTHEMA_LOCAL_COMPOSE" "$tmp_compose"
else
    curl -fsSL "$COMPOSE_URL" -o "$tmp_compose" || fail "could not download $COMPOSE_URL"
fi

# The backup script of the same release, and a backup before an existing install is updated. It
# runs with the old compose.yaml and .env, on the database that is running now.
tmp_backup="$(mktemp)"
trap 'rm -f "$tmp_compose" "$tmp_backup"' EXIT
if [ -n "${CSSTHEMA_LOCAL_COMPOSE:-}" ]; then
    cp "$(dirname "$CSSTHEMA_LOCAL_COMPOSE")/deploy/docker/cssthema-backup.sh" "$tmp_backup" 2>/dev/null || true
else
    curl -fsSL "https://raw.githubusercontent.com/$REPO/$compose_ref/deploy/docker/cssthema-backup.sh" \
        -o "$tmp_backup" 2>/dev/null || true
fi
if [ -s "$tmp_backup" ]; then
    as_root install -m 0755 "$tmp_backup" "$DIR/cssthema-backup.sh"
fi
if as_root test -e "$DIR/.env" && as_root test -e "$DIR/compose.yaml"; then
    if [ "${SKIP_BACKUP:-0}" = 1 ]; then
        warn "no backup before the update (SKIP_BACKUP=1)."
    elif ! as_root test -x "$DIR/cssthema-backup.sh"; then
        warn "release $compose_ref has no backup script, so there is no backup before the update."
    elif [ -z "$(cd "$DIR" && as_root docker compose ps -q --status running postgres </dev/null 2>/dev/null)" ]; then
        warn "LookForge is not running, so there is no backup before the update."
    else
        say "Making a backup before the update"
        # Without CSSTHEMA_VERSION of this run: the backup uses the images that are here already.
        as_root env -u CSSTHEMA_VERSION "$DIR/cssthema-backup.sh" create before-update </dev/null ||
            fail "the backup before the update failed; nothing was changed. Fix the error above, or skip the backup with SKIP_BACKUP=1."
    fi
fi
as_root install -m 0644 "$tmp_compose" "$DIR/compose.yaml"

# --- 4. .env with random secrets (only the first time) ----------------------------------------
random_hex() {
    if command -v openssl >/dev/null 2>&1; then
        openssl rand -hex 32
    else
        od -An -N32 -tx1 /dev/urandom | tr -d ' \n'
    fi
}

if as_root test -e "$DIR/.env"; then
    say "Keeping the existing $DIR/.env"
    if [ "$manage_version" = yes ] && [ "$env_version" != "$version" ]; then
        say "Version: ${env_version:-not set} -> $version"
        if [ -n "$env_version" ]; then
            as_root sed -i "s|^CSSTHEMA_VERSION=.*|CSSTHEMA_VERSION=$version|" "$DIR/.env"
        else
            echo "CSSTHEMA_VERSION=$version" | as_root tee -a "$DIR/.env" >/dev/null
        fi
    fi
    # Installs from before 0.14 run Redis without a password; give it one.
    if ! as_root grep -q '^REDIS_PASSWORD=.' "$DIR/.env"; then
        say "Adding a Redis password to $DIR/.env"
        as_root sed -i '/^REDIS_PASSWORD=/d' "$DIR/.env"
        echo "REDIS_PASSWORD=$(random_hex)" | as_root tee -a "$DIR/.env" >/dev/null
    fi
else
    say "Writing $DIR/.env with random secrets"
    umask 077
    {
        echo "# Written by install.sh on $(date -u +%Y-%m-%d). Settings: $DOCS_URL"
        echo "# install.sh only changes CSSTHEMA_VERSION here. After a change: docker compose up -d"
        echo "PUBLIC_BASE_URL=${PUBLIC_BASE_URL:-http://localhost:$HTTP_PORT}"
        echo "DASHBOARD_HOST=localhost"
        echo "TRUSTED_PROXIES=${TRUSTED_PROXIES:-172.16.0.0/12,10.0.0.0/8,192.168.0.0/16}"
        echo "REAL_IP_PROXIES=${REAL_IP_PROXIES:-}"
        echo "HTTP_PORT=$HTTP_PORT"
        echo "POSTGRES_PASSWORD=$(random_hex)"
        echo "SECRET_KEY=$(random_hex)"
        echo "ENCRYPTION_KEY=$(random_hex)"
        echo "REDIS_PASSWORD=$(random_hex)"
        echo "AUTH_MODE=lokaal"
        echo "DEFAULT_LANGUAGE=${DEFAULT_LANGUAGE:-en}"
        echo "TRASH_RETENTION_DAYS=90"
        echo "AGENT_SNAPSHOT_RETENTION_DAYS=90"
        echo "CSSTHEMA_VERSION=$version"
        echo "COMPOSE_DIR=$DIR"
    } | as_root tee "$DIR/.env" >/dev/null
    as_root chmod 600 "$DIR/.env"
    umask 022
fi

if [ "$manage_version" = yes ]; then
    echo "$version" | as_root tee "$DIR/.release" >/dev/null
fi

# The api (uid 10001) archives imported hand-made CSS files in css-files/.
as_root chown 10001 "$DIR/css-files"

# --- 5. Start --------------------------------------------------------------------------------
cd "$DIR"
if [ "${CSSTHEMA_PULL:-1}" != 0 ]; then
    say "Pulling images"
    as_root docker compose pull
fi
say "Starting (database migrations run automatically)"
as_root docker compose up -d --wait --wait-timeout 300 ||
    fail "LookForge did not become healthy; see: cd $DIR && sudo docker compose logs"

# A first admin account whenever there is no local account yet, not only on the first run: a
# first attempt that failed after writing .env (port in use, pull failed) would leave none.
# `cssthema-account list` says so when there is no local account yet.
accounts="$(as_root docker compose exec -T api cssthema-account list </dev/null 2>/dev/null || true)"
login_hint="log in with your own account"
case "$accounts" in *"No local accounts yet"*)
    login_hint="log in with the account above, then choose your own password and MFA"
    say "Creating the first admin account $ADMIN_EMAIL"
    # </dev/null: without it the command reads the rest of this script from the pipe (curl | bash).
    as_root docker compose exec -T api cssthema-account nieuw "$ADMIN_EMAIL" --rol admin </dev/null ||
        warn "could not create the account. Try: cd $DIR && sudo docker compose exec api cssthema-account nieuw $ADMIN_EMAIL --rol admin"
    ;;
esac

port="$(as_root sed -n 's/^HTTP_PORT=//p' "$DIR/.env" | head -n 1)"
css_url="$(as_root sed -n 's/^PUBLIC_BASE_URL=//p' "$DIR/.env" | head -n 1)"
ip="$(hostname -I 2>/dev/null | awk '{ print $1 }')"
cat <<EOF

LookForge is running.
  Dashboard:     http://${ip:-localhost}:${port:-$HTTP_PORT}/
                 ($login_hint)
  CSS address:   ${css_url:-not set}
  Documentation: $DOCS_URL
  Update:        run the same command again (makes a backup first)
  Backup:        cd $DIR && sudo ./cssthema-backup.sh
  Settings:      $DIR/.env (then: cd $DIR && sudo docker compose up -d)
EOF
case "$css_url" in
    "" | http://localhost* | https://localhost* | http://127.* | https://127.*)
        cat <<EOF

Next step: the CSS address still points at this machine, so the rule for your reverse proxy
does nothing yet. Create a host for your CSS domain in your reverse proxy that forwards to
port ${port:-$HTTP_PORT} on this machine, set that address as PUBLIC_BASE_URL in $DIR/.env,
for example
  PUBLIC_BASE_URL=https://css.example.com
then run: cd $DIR && sudo docker compose up -d
EOF
        ;;
esac

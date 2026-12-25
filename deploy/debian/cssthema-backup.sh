#!/usr/bin/env bash
# cssthema-backup: backups of the installation without Docker (deploy/debian/install.sh
# installs this as /usr/local/sbin/cssthema-backup, with a daily systemd timer).
#
#   cssthema-backup [create] [label]   database, css-files, storage, configuration, commit
#                                      and database migration
#   cssthema-backup list               existing backups, newest at the bottom
#   cssthema-backup restore <folder>   restore a backup (asks for confirmation first)
#   cssthema-backup verify [folder]    test-restore the newest (or given) backup into a
#                                      separate database and compare; leaves LookForge alone
#   (the Dutch names maak, lijst, terugzetten and controleren work too)
#
# Settings in /etc/cssthema/cssthema.env:
#   BACKUP_DIR=/var/backups/cssthema   point this at a shared folder (NFS, SMB, Proxmox bind
#                                      mount) for a copy outside the container
#   BACKUP_KEEP=14                     this many nightly backups are kept, and as many others
#                                      (before an update or restore, by hand); the oldest go
#   BACKUP_AGE_RECIPIENT=age1...       encrypt the configuration in each backup (it holds
#                                      SECRET_KEY and ENCRYPTION_KEY) to this age public key;
#                                      keep the private key off this server
# The database and the folders are the ones the app uses: DATABASE_URL or POSTGRES_HOST (also on
# another server), CSS_FILES_DIR and STORAGE_DIR.
# After each successful backup the time is in /var/lib/cssthema/laatste-backup.
set -euo pipefail

# The CSSTHEMA_ variables are for tests.
ENV_FILE=${CSSTHEMA_ENV_FILE:-/etc/cssthema/cssthema.env}
APP_DIR=${CSSTHEMA_APP_DIR:-@APP_DIR@}
DATA_DIR=${CSSTHEMA_DATA_DIR:-/var/lib/cssthema}
STANDAARD_BACKUP_DIR=/var/backups/cssthema

die() { printf 'cssthema-backup: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run this as root"
[ -r "$ENV_FILE" ] || die "$ENV_FILE not found"
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
BACKUP_DIR=${BACKUP_DIR:-$STANDAARD_BACKUP_DIR}
BACKUP_KEEP=${BACKUP_KEEP:-14}
BACKUP_AGE_RECIPIENT=${BACKUP_AGE_RECIPIENT:-}
case $BACKUP_AGE_RECIPIENT in '' | age1*) ;; *) die "BACKUP_AGE_RECIPIENT must be an age public key (age1...)" ;; esac
case $BACKUP_KEEP in '' | *[!0-9]*) die "BACKUP_KEEP must be a number" ;; esac
[ "$BACKUP_KEEP" -ge 1 ] || die "BACKUP_KEEP must be at least 1"
CSS_DIR=${CSS_FILES_DIR:-$DATA_DIR/css-files}
OPSLAG_DIR=${STORAGE_DIR:-$DATA_DIR/storage}

# --- The database of the app ----------------------------------------------------------------
# Sets DB, DB_USER and, when the database is not the local PostgreSQL, the PG* variables of
# libpq. The owner (MIGRATION_DATABASE_URL) goes first: only that role can restore.
db_gegevens() {
    python3 -I - <<'PY'
import os
import shlex
from urllib.parse import parse_qs, unquote, urlsplit

env = os.environ
url = env.get("MIGRATION_DATABASE_URL") or env.get("DATABASE_URL") or ""
if url:
    # Several hosts (h1:5432,h2:5432) are allowed, so not .hostname and .port.
    parts = urlsplit(url)
    login, _, hosts = parts.netloc.rpartition("@")
    user, _, password = login.partition(":")
    user, password = unquote(user), unquote(password)
    name = unquote(parts.path.lstrip("/"))
    query = {key: values[-1] for key, values in parse_qs(parts.query).items()}
    ssl = query.get("ssl") or query.get("sslmode") or ""
else:
    hosts = env.get("POSTGRES_HOST") or "localhost"
    user = env.get("POSTGRES_USER") or "cssthema"
    password = env.get("POSTGRES_PASSWORD") or ""
    name = env.get("POSTGRES_DB") or "cssthema"
    ssl = ""
names, ports = [], []
for part in (hosts or "localhost").split(","):
    part = part.strip()
    if part.startswith("["):  # [::1]:5432
        host, _, port = part[1:].partition("]")
        port = port.lstrip(":")
    elif part.count(":") == 1:
        host, _, port = part.partition(":")
    else:
        host, port = part, ""
    names.append(host)
    ports.append(port or (env.get("POSTGRES_PORT") if not url else "") or "5432")
local = set(names) <= {"localhost", "127.0.0.1", "::1"} and set(ports) == {"5432"}
values = {"DB": name, "DB_USER": user, "DB_LOKAAL": "1" if local else "0"}
if not local:
    values |= {"PGHOST": ",".join(names), "PGPORT": ",".join(ports), "PGDATABASE": name}
    values |= {"PGUSER": user, "PGPASSWORD": password, "PGCONNECT_TIMEOUT": "10"}
    if len(names) > 1:
        values["PGTARGETSESSIONATTRS"] = "read-write"
    if ssl:
        values["PGSSLMODE"] = {"true": "require", "1": "require", "True": "require"}.get(ssl, ssl)
for key, value in values.items():
    print(f"export {key}={shlex.quote(value)}")
PY
}
gegevens=$(db_gegevens) || die "could not read the database address from $ENV_FILE"
eval "$gegevens"
unset gegevens
[ -n "$DB" ] || die "no database name in $ENV_FILE"
# Lokaal als de beheerder postgres (via de socket); anders met het account van de app.
if [ "$DB_LOKAAL" = 1 ]; then ALS=(runuser -u postgres --); else ALS=(); fi
db_run() { ${ALS[@]+"${ALS[@]}"} "$@"; }
psql_admin() { db_run psql -X -q -v ON_ERROR_STOP=1 "$@"; }

# Per tabel het aantal rijen, in één query en dus op één moment.
TELLINGEN="SELECT c.relname || ' ' || (xpath('/row/n/text()', query_to_xml(
    format('SELECT count(*) AS n FROM %I.%I', n.nspname, c.relname), false, true, '')))[1]::text
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY c.relname COLLATE \"C\";"

# Eén databasesessie die open blijft, voor het slot en de momentopname van een back-up.
sessie_open() {
    coproc SESSIE { psql_admin -A -t -d "$DB"; }
    exec {SESSIE_UIT}<&"${SESSIE[0]}" {SESSIE_IN}>&"${SESSIE[1]}"
}
ANTWOORD=
vraag() { # vraag SQL: het antwoord komt in ANTWOORD; mislukt als de sessie stopte
    local regel
    ANTWOORD=
    (printf '%s\n\\echo :einde:\n' "$1" >&"$SESSIE_IN") 2>/dev/null || return 1
    while IFS= read -r regel <&"$SESSIE_UIT"; do
        [ "$regel" != ":einde:" ] || return 0
        ANTWOORD+=${ANTWOORD:+$'\n'}$regel
    done
    return 1
}
sessie_dicht() { exec {SESSIE_IN}>&- {SESSIE_UIT}<&-; }

# De laatste migratie(s) van de code in APP_DIR: revisies die geen down_revision van een
# andere zijn. Daarop moet een teruggezette database staan, anders migreert de api hem bij
# het starten naar een ander schema (of start hij niet).
code_heads() {
    local versions=$APP_DIR/backend/migrations/versions revs downs rev
    revs=$(sed -n 's/^revision[^=]*= *"\([^"]*\)".*/\1/p' "$versions"/*.py)
    downs=$(sed -n 's/^down_revision[^=]*= *"\([^"]*\)".*/\1/p' "$versions"/*.py)
    for rev in $revs; do
        case $'\n'"$downs"$'\n' in *$'\n'"$rev"$'\n'*) ;; *) echo "$rev" ;; esac
    done
}

# globaal: de EXIT-trap draait na het einde van maak(), waar een `local` al weg is
tmp=
koppelingen=
klaar=()
opruimen() {
    local dir
    for dir in "$tmp" "$koppelingen" ${klaar[@]+"${klaar[@]}"}; do
        if [ -n "$dir" ]; then rm -rf -- "$dir"; fi
    done
}
trap opruimen EXIT

# pak MAP NAAM ARCHIEF: de inhoud van MAP als NAAM/... in het archief, waar de map ook staat.
# tar exits with 1 when a file changed while it was read (for example a theme that was saved
# just then): the archive is complete apart from that file, so that is a warning, not a failure.
pak() {
    local code=0
    tar -C "$1" --exclude='./.backup-*' --transform="s,^\\.,$2,S" -czf "$3" . || code=$?
    if [ "$code" -eq 1 ]; then
        echo "cssthema-backup: note: a file in $1 changed during the backup; the next backup has the new version." >&2
    elif [ "$code" -ne 0 ]; then
        die "tar of $1 failed (exit code $code)"
    fi
}

# klaarzetten ARCHIEF MAP: uitpakken naast de huidige inhoud, die nog niet verandert. Binnen MAP
# zelf, want die kan een eigen mount zijn. wisselen MAP zet de inhoud daarna op zijn plaats.
klaarzetten() {
    install -d "$2"
    local nieuw
    nieuw=$(mktemp -d "$2/.backup-XXXXXX")
    klaar+=("$nieuw")
    tar -C "$nieuw" --strip-components=1 -xzf "$1" || die "could not unpack $1; nothing was changed"
    chown -R cssthema:cssthema "$nieuw"
}
wisselen() {
    local dir=$1 nieuw=$2
    find "$dir" -mindepth 1 -maxdepth 1 ! -path "$nieuw" -exec rm -rf -- {} +
    find "$nieuw" -mindepth 1 -maxdepth 1 -exec mv -t "$dir" -- {} +
    rmdir "$nieuw"
}

maak() {
    local label=${1:-handmatig} prune=${2:-ja}
    case $label in *[!a-z0-9-]*) die "a label may only contain lower-case letters, digits and -" ;; esac
    local dir
    for dir in "$CSS_DIR" "$OPSLAG_DIR"; do
        [ -d "$dir" ] || die "folder $dir does not exist (CSS_FILES_DIR and STORAGE_DIR in $ENV_FILE); is its disk mounted?"
    done
    local name
    name=$(date +%Y%m%d-%H%M%S)-$label
    # Alleen aanmaken als hij ontbreekt: install -d zet ook de rechten van een bestaande map,
    # en dat mag root niet op een bind mount van Proxmox (unprivileged LXC) of NFS.
    [ -d "$BACKUP_DIR" ] || install -d -m 0700 "$BACKUP_DIR"
    if [ "$BACKUP_DIR" != "$STANDAARD_BACKUP_DIR" ] &&
        [ "$(stat -c %d "$BACKUP_DIR")" = "$(stat -c %d /)" ]; then
        echo "cssthema-backup: note: $BACKUP_DIR is not a separate mount (NFS, SMB, bind mount), so the backup stays inside the container. Is the share mounted?" >&2
    fi
    # Halve back-ups van een vorige, afgebroken run (bevatten ook cssthema.env).
    find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '.bezig-*' -mmin +60 -exec rm -rf -- {} +
    tmp=$(mktemp -d "$BACKUP_DIR/.bezig-XXXXXX")

    # Assets in de storage en hun rijen in de database horen bij elkaar. Met het slot dat de app
    # ook neemt (services/storage.py) verandert er even niets: in die tijd een momentopname van
    # de database en harde koppelingen naar de bestanden. De dump en tar lopen daarna, zonder slot.
    sessie_open
    vraag "SET lock_timeout = '60s'; SELECT 1;" || die "could not connect to database $DB"
    local slot="SELECT pg_advisory_lock($((0x63742d6173736574)));"
    if ! vraag "$slot"; then
        echo "cssthema-backup: note: a large import is running, so a file from that import can be missing from this backup." >&2
        sessie_dicht
        sessie_open
    fi
    vraag "BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT pg_export_snapshot();" ||
        die "could not start the database backup"
    local momentopname=$ANTWOORD opslag=$OPSLAG_DIR
    if [ -d "$OPSLAG_DIR/assets" ]; then
        koppelingen=$(mktemp -d "$OPSLAG_DIR/.backup-XXXXXX")
        # Geen harde koppelingen op deze schijf (SMB): dan gewoon de map zelf.
        if cp -al "$OPSLAG_DIR/assets" "$koppelingen/assets" 2>/dev/null; then
            opslag=$koppelingen
        else
            rm -rf -- "$koppelingen"
            koppelingen=
        fi
    fi
    vraag "$TELLINGEN" || die "could not count the tables of database $DB"
    printf '%s\n' "$ANTWOORD" >"$tmp/tellingen"
    vraag "SELECT pg_advisory_unlock_all();" || die "the database connection was lost"
    db_run pg_dump -Fc --snapshot="$momentopname" -d "$DB" >"$tmp/database.dump"
    sessie_dicht
    pak "$CSS_DIR" css-files "$tmp/css-files.tar.gz"
    if [ "$opslag" = "$koppelingen" ]; then
        # De rest van de storage (zoals het crashlog) hoort er ook bij.
        find "$OPSLAG_DIR" -mindepth 1 -maxdepth 1 ! -name assets ! -name '.backup-*' \
            -exec cp -a -t "$koppelingen" -- {} + ||
            echo "cssthema-backup: note: a file in $OPSLAG_DIR changed during the backup." >&2
    fi
    pak "$opslag" storage "$tmp/storage.tar.gz"
    [ -z "$koppelingen" ] || rm -rf -- "$koppelingen"
    koppelingen=
    # Bevat SECRET_KEY, ENCRYPTION_KEY en het databasewachtwoord: zonder dit bestand is een
    # terugzetting op een nieuwe container lastiger. De back-upmap is daarom alleen leesbaar
    # voor root; met BACKUP_AGE_RECIPIENT staat het bestand er alleen versleuteld in, zodat wie
    # de back-upmap kan lezen er geen sessie mee kan namaken.
    if [ -n "$BACKUP_AGE_RECIPIENT" ]; then
        command -v age >/dev/null || die "BACKUP_AGE_RECIPIENT is set but age is not installed (apt install age)"
        age -r "$BACKUP_AGE_RECIPIENT" -o "$tmp/cssthema.env.age" "$ENV_FILE"
    else
        cp "$ENV_FILE" "$tmp/cssthema.env"
    fi
    # De code die nu draait (install.sh noteert die), niet wat er al binnengehaald is.
    if [ -s "$DATA_DIR/geinstalleerde-commit" ]; then
        cp "$DATA_DIR/geinstalleerde-commit" "$tmp/commit"
    else
        git -C "$APP_DIR" rev-parse HEAD >"$tmp/commit" 2>/dev/null || echo onbekend >"$tmp/commit"
    fi
    # En de migratie van de database: terugzetten vergelijkt die met de code.
    psql_admin -d "$DB" -tAc "SELECT version_num FROM alembic_version" >"$tmp/revisie" 2>/dev/null ||
        echo onbekend >"$tmp/revisie"
    chmod -R go-rwx "$tmp"
    while [ -e "$BACKUP_DIR/$name" ]; do  # een andere back-up in dezelfde seconde
        sleep 1
        name=$(date +%Y%m%d-%H%M%S)-$label
    done
    mv -T "$tmp" "$BACKUP_DIR/$name"
    tmp=
    date -Iseconds >"$DATA_DIR/laatste-backup"
    echo "$BACKUP_DIR/$name"

    [ "$prune" = ja ] || return 0
    # Bewaartermijn: alleen mappen die dit script maakte (beginnen met een datum). Nachtelijke
    # en andere back-ups tellen apart: een dag met veel updates wist zo de nachten niet.
    bewaar '2*-auto'
    bewaar '2*' '2*-auto'
}

bewaar() { # bewaar PATROON [BEHALVE]
    local old
    old=$(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name "$1" ! -name "${2:-/}" | sort | head -n "-$BACKUP_KEEP")
    if [ -n "$old" ]; then
        printf '%s\n' "$old" | while IFS= read -r dir; do rm -rf -- "$dir"; done
    fi
}

lijst() {
    [ -d "$BACKUP_DIR" ] || { echo "no backups in $BACKUP_DIR yet"; return; }
    local dir commit
    find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '2*' | sort | while IFS= read -r dir; do
        commit=$(cat "$dir/commit" 2>/dev/null || echo onbekend)
        [ "$commit" = onbekend ] || commit=${commit:0:7}
        printf '%s  %s  commit %s  migration %s\n' "$(du -sh "$dir" | cut -f1)" "$dir" \
            "$commit" "$(cat "$dir/revisie" 2>/dev/null || echo ?)"
    done
    if [ -s "$DATA_DIR/laatste-backup" ]; then
        echo "last successful backup: $(cat "$DATA_DIR/laatste-backup")"
    fi
}

# De dump als SQL voor psql. pg_restore 17 en nieuwer (Debian 13) zet altijd transaction_timeout;
# een externe server met PostgreSQL 16 of ouder kent die niet en weigert dan de hele dump. Alleen
# in de kop, vóór de eerste rijen.
dump_als_sql() { # dump_als_sql DUMP [opties van pg_restore]
    local dump=$1
    shift
    db_run pg_restore --no-owner --no-acl "$@" -f - <"$dump" |
        sed "1,/^COPY /s/^SET transaction_timeout = 0;\$/SELECT set_config(name, '0', false) FROM pg_settings WHERE name = 'transaction_timeout';/"
}

# In één transactie: lukt er iets niet, dan staat de oude inhoud er nog. Zonder COMMIT (pg_restore
# stopte onderweg) draait de database alles terug. Rechten (GRANT) komen niet mee: die zet de api
# bij het starten zelf, en een dump van een andere server noemt rollen die hier niet bestaan.
database_terugzetten() {
    local eigenaar="$DB_USER" wie="true"
    if [ "$DB_LOKAAL" = 1 ]; then
        if [ "$(psql_admin -tAc "SELECT count(*) FROM pg_database WHERE datname = '$DB'")" = 0 ]; then
            db_run createdb -E UTF8 -T template0 --locale=C.UTF-8 --owner="$DB_USER" "$DB" || return 1
        fi
    else
        wie="usename = current_user"
    fi
    {
        cat <<SQL
SET lock_timeout = '60s';
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
  WHERE datname = current_database() AND pid <> pg_backend_pid() AND $wie \\g /dev/null
BEGIN;
SET LOCAL client_min_messages = warning;
DROP SCHEMA public CASCADE;
CREATE SCHEMA public AUTHORIZATION "$eigenaar";
GRANT USAGE ON SCHEMA public TO PUBLIC;
SQL
        dump_als_sql "$1" --role="$eigenaar" && echo "COMMIT;"
    } | psql_admin -d "$DB" >/dev/null
}

terugzetten() {
    local src=${1:-} yes=${2:-}
    [ -n "$src" ] || die "usage: cssthema-backup restore <folder> (see: cssthema-backup list)"
    [ -d "$src" ] || src=$BACKUP_DIR/$src
    [ -f "$src/database.dump" ] && [ -f "$src/css-files.tar.gz" ] || die "no complete backup in $src"
    local commit current revisie heads
    commit=$(cat "$src/commit" 2>/dev/null || true)
    commit=${commit:-onbekend}
    current=$(git -C "$APP_DIR" rev-parse HEAD 2>/dev/null || echo onbekend)
    # Back-ups van vóór de migratie-notitie hebben geen revisie: dan alleen op de commit.
    revisie=$(cat "$src/revisie" 2>/dev/null || true)
    heads=$(code_heads)

    echo "Restoring $src"
    if [ "$DB_LOKAAL" = 0 ]; then
        echo "The database is on $PGHOST. Do other servers use it too? Stop cssthema-api and cssthema-worker there first."
    fi
    echo "This replaces the database, css-files and storage. A backup of the current state is made first."
    if [ "$yes" != "-y" ]; then
        read -r -p "Type yes to continue: " answer
        case $answer in yes | ja) ;; *) die "aborted" ;; esac
    fi

    # Eerst alles wat kan mislukken zonder iets te veranderen.
    db_run pg_restore -l <"$src/database.dump" >/dev/null || die "$src/database.dump is damaged; nothing was changed"
    # Zonder bewaartermijn: die zou de back-up die je terugzet (de oudste) kunnen wissen.
    if [ "$DB_LOKAAL" = 1 ] && [ "$(psql_admin -tAc "SELECT count(*) FROM pg_database WHERE datname = '$DB'")" = 0 ]; then
        echo "There is no database $DB, so no backup of the current state."
    elif [ "${SKIP_BACKUP:-0}" = 1 ]; then
        echo "No backup of the current state (SKIP_BACKUP=1)."
    else
        maak voor-terugzetten nee >/dev/null ||
            die "the backup of the current state failed; nothing was changed (skip it with SKIP_BACKUP=1)"
    fi
    [ -f "$src/database.dump" ] || die "$src disappeared during the restore; nothing was changed"
    klaarzetten "$src/css-files.tar.gz" "$CSS_DIR"
    local nieuwe_css=${klaar[-1]} nieuwe_opslag=
    if [ -f "$src/storage.tar.gz" ]; then
        klaarzetten "$src/storage.tar.gz" "$OPSLAG_DIR"
        nieuwe_opslag=${klaar[-1]}
    fi
    systemctl stop cssthema-api cssthema-worker

    if ! database_terugzetten "$src/database.dump"; then
        systemctl start cssthema-api cssthema-worker || true
        die "restoring the database failed; the database and the files are unchanged"
    fi
    wisselen "$CSS_DIR" "$nieuwe_css"
    if [ -n "$nieuwe_opslag" ]; then
        wisselen "$OPSLAG_DIR" "$nieuwe_opslag"
    fi
    klaar=()

    # Caches legen, anders blijft de oude CSS nog even geleverd worden.
    for cli in redis-cli valkey-cli; do
        if command -v "$cli" >/dev/null; then
            "$cli" -u "$REDIS_URL" FLUSHDB >/dev/null 2>&1 || true
            break
        fi
    done
    rm -rf /var/cache/nginx/css/*
    systemctl reload nginx || true

    if [ -f "$src/cssthema.env.age" ]; then
        echo "Note: the configuration in the backup is encrypted and $ENV_FILE was not changed."
        echo "To compare: age -d -i <your key file> $src/cssthema.env.age | diff - $ENV_FILE"
    elif ! cmp -s "$src/cssthema.env" "$ENV_FILE"; then
        echo "Note: the configuration in the backup differs from $ENV_FILE (which was not changed)."
        echo "Compare with: diff $src/cssthema.env $ENV_FILE"
    fi

    # Alleen starten als de code bij de teruggezette database past: de api migreert bij het
    # starten naar het schema van de code die er nu staat, en een nieuwere code zou de
    # teruggezette database zo meteen weer omzetten. Niet gestart: de database hoort nu bij de
    # commit van de back-up. Die noteren, want een oudere install.sh schrijft dat bestand niet,
    # en anders noemt de volgende back-up de nieuwere code bij de oude migratie.
    if [ "$commit" = onbekend ]; then
        echo onbekend >"$DATA_DIR/geinstalleerde-commit"
        echo
        echo "Data restored, not started: the backup does not know which version of the code it belongs to"
        echo "(database migration ${revisie:-unknown}; the code here is at ${heads//$'\n'/, }). Find that version"
        echo "with git -C $APP_DIR reflog and start everything with:"
        echo "  git -C $APP_DIR checkout --detach <commit> && bash $APP_DIR/deploy/debian/install.sh"
    elif { [ -n "$revisie" ] && [ "$revisie" != "$heads" ]; } || { [ -z "$revisie" ] && [ "$commit" != "$current" ]; }; then
        echo "$commit" >"$DATA_DIR/geinstalleerde-commit"
        echo
        echo "Data restored, not started. The backup belongs to another version of the code ($commit${revisie:+, database migration $revisie})."
        echo "Put that code back and start everything with:"
        echo "  git -C $APP_DIR checkout --detach $commit && bash $APP_DIR/deploy/debian/install.sh"
        # Het installatiecommando kiest de nieuwste release; main kan code bevatten die nog niet
        # uitgebracht is.
        local map=
        [ "$APP_DIR" = /opt/cssthema ] || map="CSSTHEMA_DIR=$APP_DIR "
        echo "Later, to update to the newest release:"
        echo "  curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/lookforge/main/deploy/debian/install.sh | ${map}bash"
    else
        systemctl start cssthema-api cssthema-worker
        echo "Restored and started."
        if [ "$commit" != "$current" ]; then
            echo "(The backup is from commit ${commit:0:7}; the code is at ${current:0:7}, with the same database schema.)"
        fi
    fi
}

# Proefterugzetting: database in een tijdelijke database, archieven lezen, rijen tellen en
# vergelijken met de live database. Een back-up die je nooit terugzette, is geen back-up.
controleren() {
    local src=${1:-} db=cssthema_controle tabel live proef
    if [ -z "$src" ]; then
        src=$(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '2*' 2>/dev/null | sort | tail -n 1)
        [ -n "$src" ] || die "no backups in $BACKUP_DIR yet (make one with: cssthema-backup create)"
    fi
    [ -d "$src" ] || src=$BACKUP_DIR/$src
    [ -f "$src/database.dump" ] && [ -f "$src/css-files.tar.gz" ] || die "no complete backup in $src"
    echo "Verifying $src"
    tmp=$(mktemp -d)
    tar -tzf "$src/css-files.tar.gz" >/dev/null || die "css-files.tar.gz is damaged"
    echo "  css-files.tar.gz: $(tar -tzf "$src/css-files.tar.gz" | grep -vc '/$') files"
    if [ -f "$src/storage.tar.gz" ]; then
        tar -tzf "$src/storage.tar.gz" >/dev/null || die "storage.tar.gz is damaged"
        echo "  storage.tar.gz: $(tar -tzf "$src/storage.tar.gz" | grep -vc '/$') files"
    fi
    if [ -s "$src/cssthema.env.age" ]; then
        echo "  cssthema.env: encrypted (cssthema.env.age)"
    else
        [ -s "$src/cssthema.env" ] || die "cssthema.env is missing from the backup"
    fi
    local tellingen
    db_run dropdb --if-exists "$db" 2>/dev/null || true
    if db_run createdb -E UTF8 -T template0 --locale=C.UTF-8 "$db" 2>/dev/null; then
        : >"$BACKUP_DIR/.controle.log"
        if ! dump_als_sql "$src/database.dump" 2>>"$BACKUP_DIR/.controle.log" |
            psql_admin -d "$db" 2>>"$BACKUP_DIR/.controle.log" >/dev/null; then
            db_run dropdb --if-exists "$db"
            die "pg_restore failed, see $BACKUP_DIR/.controle.log"
        fi
        echo "  database: restored into $db, migration $(psql_admin -d "$db" -tAc 'SELECT version_num FROM alembic_version')"
        tellingen=$(psql_admin -d "$db" -tAc "$TELLINGEN")
        psql_admin -d "$db" -tAc "SELECT 'storage/' || storage_key FROM assets" >"$tmp/assets" 2>/dev/null || true
        db_run dropdb --if-exists "$db"
    elif [ "$DB_LOKAAL" = 0 ]; then
        # Een account op een andere server mag vaak geen database maken: dan de dump helemaal
        # lezen en de rijen daarin tellen.
        echo "  database: $DB_USER may not create a test database there, so the dump is read instead"
        tellingen=$(pg_restore -a -f - <"$src/database.dump" | awk '
            /^COPY public\./ && !tabel { tabel = $2; sub(/^public\./, "", tabel); n = 0; next }
            tabel && $0 == "\\." { print tabel, n; tabel = ""; next }
            tabel { n++ }' | LC_ALL=C sort) || die "the database dump is damaged"
        : >"$tmp/assets"
    else
        die "could not create the test database $db"
    fi
    rm -f "$BACKUP_DIR/.controle.log"

    # Back-ups van nu noteren zelf hoeveel rijen elke tabel had; oudere niet.
    if [ -s "$src/tellingen" ]; then
        if ! diff <(LC_ALL=C sort "$src/tellingen") <(LC_ALL=C sort <<<"$tellingen") >"$tmp/verschil"; then
            sed -n 's/^</  expected:/p; s/^>/  restored:/p' "$tmp/verschil" >&2
            die "the restored database does not have the rows that were there during the backup"
        fi
    fi
    case $'\n'"$tellingen"$'\n' in
        *$'\nalembic_version 0\n'* ) die "the backup has no database migration: it is empty" ;;
        *$'\nalembic_version '* ) ;;
        *) die "the backup holds no LookForge tables" ;;
    esac
    printf '  %s tables, %s rows; now in use:\n' "$(wc -l <<<"$tellingen")" "$(awk '{ n += $2 } END { print n + 0 }' <<<"$tellingen")"
    for tabel in themes theme_versions host_bindings services users audit_logs; do
        proef=$(awk -v t="$tabel" '$1 == t { print $2 }' <<<"$tellingen")
        live=$(psql_admin -d "$DB" -tAc "SELECT count(*) FROM $tabel" 2>/dev/null || echo -)
        printf '  %-15s backup %6s   now %6s\n' "$tabel" "${proef:--}" "$live"
        [ -n "$proef" ] || die "table $tabel is missing from the backup"
    done
    # Bestanden waar de database naar verwijst: ontbreekt er een die hier wel staat, dan is de
    # back-up niet compleet. Stond hij hier ook niet meer, dan was hij al eerder weg.
    if [ -f "$src/storage.tar.gz" ]; then
        local kwijt=0 weg=0 naam
        while IFS= read -r naam; do
            [ -n "$naam" ] || continue
            if [ -f "$OPSLAG_DIR/${naam#storage/}" ]; then kwijt=$((kwijt + 1)); else weg=$((weg + 1)); fi
        done < <(LC_ALL=C comm -23 <(LC_ALL=C sort "$tmp/assets") <(tar -tzf "$src/storage.tar.gz" | LC_ALL=C sort))
        [ "$weg" = 0 ] || echo "  note: $weg files that the database refers to are not in the backup and not in $OPSLAG_DIR either"
        [ "$kwijt" = 0 ] || die "$kwijt files that the database refers to are missing from the backup"
    fi
    date -Iseconds >"$DATA_DIR/laatste-controle"
    echo "The backup is usable (test restore succeeded; now = the live database, which may have grown since)."
}

cmd=${1:-maak}
case $cmd in
    # Engelse en Nederlandse namen doen hetzelfde.
    maak | create) shift || true; maak "$@" ;;
    lijst | list) lijst ;;
    terugzetten | restore) shift; terugzetten "$@" ;;
    controleren | verify) shift; controleren "$@" ;;
    -h | --help | help) sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//' ;;
    *) maak "$cmd" ;;
esac

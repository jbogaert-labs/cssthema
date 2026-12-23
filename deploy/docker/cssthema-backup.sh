#!/usr/bin/env bash
# cssthema-backup.sh: backups of the installation with Docker Compose. install.sh puts it next to
# compose.yaml (/opt/cssthema) and runs it before every update. Run it as root:
#
#   ./cssthema-backup.sh [create] [label]   database, storage, css-files, .env and compose.yaml
#   ./cssthema-backup.sh list               existing backups, newest at the bottom
#   ./cssthema-backup.sh verify [folder]    test-restore the newest (or given) backup into a
#                                           separate database and compare; changes nothing
#   ./cssthema-backup.sh restore <folder>   restore a backup (asks for confirmation first)
#
# Every night at 03:30, with a test restore:
#   echo '30 3 * * * root cd /opt/cssthema && ./cssthema-backup.sh create auto >/dev/null && ./cssthema-backup.sh verify >/dev/null' > /etc/cron.d/cssthema-backup
#
# Settings (environment variables):
#   BACKUP_DIR=./backups   the folder for the backups; copy them to another machine too
#   BACKUP_KEEP=14         this many backups with the label "auto" are kept, and as many others
# A backup holds .env with SECRET_KEY and ENCRYPTION_KEY: keep it where only you can read it.
set -euo pipefail

die() { printf 'cssthema-backup: %s\n' "$*" >&2; exit 1; }
note() { printf 'cssthema-backup: note: %s\n' "$*" >&2; }

cd "$(dirname "$(readlink -f "$0")")"
[ -f compose.yaml ] && [ -f .env ] || die "there is no compose.yaml and .env in $PWD"
[ -r .env ] || die "cannot read $PWD/.env; run this as root"
BACKUP_DIR=${BACKUP_DIR:-./backups}
BACKUP_KEEP=${BACKUP_KEEP:-14}
case $BACKUP_KEEP in '' | *[!0-9]* | 0) die "BACKUP_KEEP must be a number, at least 1" ;; esac

# Commands in the containers. The database user of the image is the administrator there.
in_postgres() { docker compose exec -T postgres sh -c "$1"; }
# shellcheck disable=SC2016  # expanded in the container
PSQL='psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER"'
# shellcheck disable=SC2016
APP_DB='-d "$POSTGRES_DB"'
# A container of its own: this also works when the api does not start, such as after a bad update.
in_api() { docker compose run --rm --no-deps -T --entrypoint sh api -c "$1" 2> >(grep -v '^ *Container \|^$' >&2); }
need_postgres() {
    [ -n "$(docker compose ps -q --status running postgres 2>/dev/null)" ] ||
        die "the database is not running; start it first: docker compose up -d postgres --wait"
}

# Rows per table, all counted at one moment.
COUNTS="SELECT c.relname || ' ' || (xpath('/row/n/text()', query_to_xml(
    format('SELECT count(*) AS n FROM %I.%I', n.nspname, c.relname), false, true, '')))[1]::text
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY c.relname COLLATE \"C\";"

tmp=
links=
unpacked=
cleanup() {
    if [ -n "$tmp" ]; then rm -rf -- "$tmp"; fi
    if [ -n "$links" ]; then in_api "rm -rf -- '$links'" </dev/null >/dev/null 2>&1 || true; fi
    if [ -n "$unpacked" ]; then in_api "rm -rf -- '$unpacked'" </dev/null >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT

# One database session that stays open, for the lock and the snapshot of a backup.
open_session() {
    coproc SESSION { in_postgres "$PSQL $APP_DB"; }
    exec {SESSION_OUT}<&"${SESSION[0]}" {SESSION_IN}>&"${SESSION[1]}"
}
ANSWER=
ask() { # ask SQL: the answer is in ANSWER; fails when the session ended
    local line
    ANSWER=
    (printf '%s\n\\echo :end:\n' "$1" >&"$SESSION_IN") 2>/dev/null || return 1
    while IFS= read -r line <&"$SESSION_OUT"; do
        [ "$line" != ":end:" ] || return 0
        ANSWER+=${ANSWER:+$'\n'}$line
    done
    return 1
}
close_session() { exec {SESSION_IN}>&- {SESSION_OUT}<&-; }

create() {
    local label=${1:-manual} prune=${2:-yes} name source=/data/storage snapshot code=0
    case $label in *[!a-z0-9-]*) die "a label may only contain lower-case letters, digits and -" ;; esac
    need_postgres
    name=$(date +%Y%m%d-%H%M%S)-$label
    [ -d "$BACKUP_DIR" ] || install -d -m 0700 "$BACKUP_DIR"
    find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '.partial-*' -mmin +60 -exec rm -rf -- {} +
    tmp=$(mktemp -d "$BACKUP_DIR/.partial-XXXXXX")

    # Files in storage and their rows in the database belong together. The lock is the one the app
    # takes for them: it is held while the snapshot is taken and the files are hard-linked. The
    # dump and tar run after that, without the lock.
    open_session
    ask "SET lock_timeout = '60s'; SELECT 1;" || die "could not connect to the database"
    if ! ask "SELECT pg_advisory_lock($((0x63742d6173736574)));"; then
        note "a large import is running, so a file from that import can be missing from this backup"
        close_session
        open_session
    fi
    ask "BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT pg_export_snapshot();" ||
        die "could not start the database backup"
    snapshot=$ANSWER
    links=$(in_api 'cd /data/storage && d=$(mktemp -d .backup-XXXXXX) && if [ -d assets ]; then cp -al assets "$d/"; fi && echo "/data/storage/$d"' </dev/null) ||
        links=
    ask "$COUNTS" || die "could not count the tables"
    printf '%s\n' "$ANSWER" >"$tmp/counts"
    ask "SELECT pg_advisory_unlock_all();" || die "the database connection was lost"
    in_postgres "pg_dump -Fc --snapshot='$snapshot' -U \"\$POSTGRES_USER\" $APP_DB" </dev/null >"$tmp/database.dump"
    in_postgres "$PSQL $APP_DB -c 'SELECT version_num FROM alembic_version'" </dev/null >"$tmp/migration"
    close_session

    if [ -n "$links" ]; then
        in_api "cd /data/storage && find . -mindepth 1 -maxdepth 1 ! -name assets ! -name '.backup-*' -exec cp -a -t '$links' -- {} +" </dev/null ||
            note "a file in storage changed during the backup"
        source=$links
    fi
    # Code 1: a file changed while tar read it. The archive is complete apart from that file.
    in_api "tar -C '$source' --exclude='./.backup-*' --transform='s,^\\.,storage,S' -czf - ." </dev/null >"$tmp/storage.tar.gz" || code=$?
    [ "$code" -le 1 ] || die "tar of the storage failed"
    if [ -n "$links" ]; then in_api "rm -rf -- '$links'" </dev/null; links=; fi
    code=0
    tar --exclude='css-files/.backup-*' -czf "$tmp/css-files.tar.gz" css-files || code=$?
    [ "$code" -le 1 ] || die "tar of css-files failed"
    cp .env compose.yaml "$tmp/"
    chmod -R go-rwx "$tmp"
    while [ -e "$BACKUP_DIR/$name" ]; do # another backup in the same second
        sleep 1
        name=$(date +%Y%m%d-%H%M%S)-$label
    done
    mv -T "$tmp" "$BACKUP_DIR/$name"
    tmp=
    echo "$BACKUP_DIR/$name"
    [ "$prune" = yes ] || return 0
    # Nightly and other backups count apart: many updates in a day do not remove the nights.
    keep '2*-auto'
    keep '2*' '2*-auto'
}

keep() { # keep PATTERN [EXCEPT]: remove all but the newest
    find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name "$1" ! -name "${2:-/}" | sort |
        head -n "-$BACKUP_KEEP" | while IFS= read -r dir; do rm -rf -- "$dir"; done
}

backups() { find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '2*' 2>/dev/null | sort; }

list() {
    local dir
    [ -n "$(backups)" ] || { echo "no backups in $BACKUP_DIR yet"; return; }
    backups | while IFS= read -r dir; do
        printf '%s  %s  %s  migration %s\n' "$(du -sh "$dir" | cut -f1)" "$dir" \
            "$(version "$dir/.env")" "$(cat "$dir/migration")"
    done
}

version() { sed -n 's/^CSSTHEMA_VERSION=//p' "$1" | tail -n 1; }

find_backup() { # the folder in SRC, checked as far as possible without changing anything
    SRC=${1:-$(backups | tail -n 1)}
    [ -n "$SRC" ] || die "no backups in $BACKUP_DIR yet (make one with: $0 create)"
    [ -d "$SRC" ] || SRC=$BACKUP_DIR/$SRC
    local file
    for file in database.dump storage.tar.gz css-files.tar.gz counts; do
        [ -s "$SRC/$file" ] || die "no complete backup in $SRC ($file is missing)"
    done
    for file in storage css-files; do
        tar -tzf "$SRC/$file.tar.gz" >/dev/null || die "$SRC/$file.tar.gz is damaged"
    done
}

# Replaces what is in the database, in one transaction: without the COMMIT at the end (pg_restore
# stopped halfway, or a statement failed) everything stays as it was.
restore_database() { # restore_database DATABASE-ARGUMENT
    {
        cat <<'SQL'
SET lock_timeout = '60s';
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
  WHERE datname = current_database() AND pid <> pg_backend_pid() \g /dev/null
BEGIN;
SET LOCAL client_min_messages = warning;
DROP SCHEMA public CASCADE;
CREATE SCHEMA public AUTHORIZATION CURRENT_USER;
GRANT USAGE ON SCHEMA public TO PUBLIC;
SQL
        in_postgres 'pg_restore --no-owner --no-acl -f -' <"$SRC/database.dump" && echo "COMMIT;"
    } | in_postgres "$PSQL $1" >/dev/null
}

verify() {
    local db=cssthema_verify missing
    find_backup "${1:-}"
    need_postgres
    echo "Verifying $SRC"
    tmp=$(mktemp -d)
    in_postgres "dropdb --if-exists -U \"\$POSTGRES_USER\" $db && createdb -T template0 -U \"\$POSTGRES_USER\" $db" </dev/null 2>/dev/null ||
        die "could not create the test database $db"
    if restore_database "-d $db"; then
        in_postgres "$PSQL -d $db" <<<"$COUNTS" >"$tmp/counts"
        in_postgres "$PSQL -d $db" <<<"SELECT 'storage/' || storage_key FROM assets;" >"$tmp/assets"
    fi
    in_postgres "dropdb --if-exists -U \"\$POSTGRES_USER\" $db" </dev/null
    [ -s "$tmp/counts" ] || die "the database in the backup could not be restored"
    if ! diff <(LC_ALL=C sort "$SRC/counts") <(LC_ALL=C sort "$tmp/counts") >"$tmp/difference"; then
        sed -n 's/^</  expected:/p; s/^>/  restored:/p' "$tmp/difference" >&2
        die "the restored database does not have the rows that were there during the backup"
    fi
    grep -q '^alembic_version [1-9]' "$tmp/counts" || die "the backup is empty"
    missing=$(LC_ALL=C comm -23 <(LC_ALL=C sort "$tmp/assets") <(tar -tzf "$SRC/storage.tar.gz" | LC_ALL=C sort) | grep -c . || true)
    [ "$missing" = 0 ] || note "$missing files that the database refers to are not in the backup"
    echo "The backup is usable: $(wc -l <"$tmp/counts") tables, $(awk '{ n += $2 } END { print n + 0 }' "$tmp/counts") rows, $(tar -tzf "$SRC/storage.tar.gz" | grep -vc '/$' || true) files in storage."
}

restore() {
    local yes=${2:-} answer key
    [ -n "${1:-}" ] || die "usage: $0 restore <folder> (see: $0 list)"
    find_backup "$1"
    need_postgres
    echo "Restoring $SRC"
    echo "This replaces the database, storage and css-files. A backup of the current state is made first."
    if [ "$(version "$SRC/.env")" != "$(version .env)" ]; then
        echo "The backup was made with version $(version "$SRC/.env"); its data is converted to $(version .env), the version here."
        echo "To go back to the old version, stop now and first run: cp $SRC/.env $SRC/compose.yaml $PWD/"
    fi
    if [ "$yes" != -y ]; then
        read -r -p "Type yes to continue: " answer
        [ "$answer" = yes ] || die "aborted"
    fi
    if [ "${SKIP_BACKUP:-0}" = 1 ]; then
        echo "No backup of the current state (SKIP_BACKUP=1)."
    else
        create before-restore no >/dev/null ||
            die "the backup of the current state failed; nothing was changed (skip it with SKIP_BACKUP=1)"
    fi
    # First unpack next to the current files; those change after the database succeeded. A restore
    # that stops before that takes this second copy of the storage away again (cleanup).
    unpacked=/data/storage/.backup-restore
    in_api 'cd /data/storage && rm -rf .backup-restore && mkdir .backup-restore && tar -C .backup-restore --strip-components=1 --no-same-owner -xzf -' <"$SRC/storage.tar.gz" ||
        die "could not unpack storage.tar.gz; nothing was changed"
    tmp=$(mktemp -d css-files/.backup-XXXXXX)
    tar -C "$tmp" --strip-components=1 -xzf "$SRC/css-files.tar.gz" ||
        die "could not unpack css-files.tar.gz; nothing was changed"

    docker compose stop api worker >/dev/null 2>&1
    if ! restore_database "$APP_DB"; then
        docker compose up -d >/dev/null 2>&1 || true
        die "restoring the database failed; the database and the files are unchanged"
    fi
    unpacked= # from here on it is the new content
    in_api 'cd /data/storage && find . -mindepth 1 -maxdepth 1 ! -name .backup-restore -exec rm -rf -- {} + && find .backup-restore -mindepth 1 -maxdepth 1 -exec mv -t . -- {} + && rmdir .backup-restore' </dev/null
    find css-files -mindepth 1 -maxdepth 1 ! -path "$tmp" -exec rm -rf -- {} +
    find "$tmp" -mindepth 1 -maxdepth 1 -exec mv -t css-files -- {} +
    rmdir "$tmp"
    tmp=
    # Empty the cache, or the old CSS is served for a while.
    # shellcheck disable=SC2016
    docker compose exec -T redis sh -c 'redis-cli ${REDIS_PASSWORD:+-a "$REDIS_PASSWORD"} FLUSHALL' </dev/null >/dev/null 2>&1 || true

    for key in SECRET_KEY ENCRYPTION_KEY; do
        if [ "$(grep "^$key=" "$SRC/.env")" != "$(grep "^$key=" .env)" ]; then
            note "$key in the backup differs from $PWD/.env. Copy it from $SRC/.env, or everyone has to set up MFA again."
        fi
    done
    docker compose up -d --wait --wait-timeout 300 >/dev/null 2>&1 ||
        die "restored, but LookForge did not become healthy; see: docker compose logs"
    echo "Restored and started."
}

case ${1:-create} in
    create | maak) shift || true; create "${1:-}" ;;
    list | lijst) list ;;
    verify | controleren) verify "${2:-}" ;;
    restore | terugzetten) restore "${2:-}" "${3:-}" ;;
    -h | --help | help) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//' ;;
    *) die "unknown command: $1 (create, list, verify or restore)" ;;
esac

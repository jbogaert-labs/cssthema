# Backup and restore

A backup holds the database, the uploaded and hand-made CSS files, and the configuration with
its secrets. Store backups outside the host.

## Debian

`install.sh` sets up a nightly backup (about 03:30) and makes one before every update. The last
14 are kept in `/var/backups/cssthema/` (change with `BACKUP_DIR` and `BACKUP_KEEP`).

| What | Command |
| --- | --- |
| Make a backup now | `cssthema-backup` |
| List backups | `cssthema-backup list` |
| Restore | `cssthema-backup restore <folder>` |
| Test-restore into a separate database | `cssthema-backup verify` |

## Docker

In the folder with `compose.yaml` (`/opt/cssthema`):

```bash
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > backups/database.dump
tar czf backups/files.tar.gz .env css-files
docker compose exec -T api tar -C /data -czf - storage > backups/storage.tar.gz
```

Restore into a fresh install (same version):

```bash
tar xzf backups/files.tar.gz
docker compose up -d postgres
docker compose exec -T postgres sh -c 'pg_restore --clean --if-exists -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backups/database.dump
docker compose up -d
docker compose exec -T api tar -C /data -xzf - < backups/storage.tar.gz
docker compose restart api worker
```

`storage` holds the page snapshots, captured assets and screenshots that the database refers to.

A backup contains `.env` with `SECRET_KEY`, which signs sessions. Anyone who can read a backup
can take over the installation: keep backups on storage only you can read, and encrypt them
before they leave the machine (for example with `age` or `gpg`).

## ClusterForge

ClusterForge makes a backup on every node before each update. Restore with its command
*Back-up van vóór de update terugzetten*.

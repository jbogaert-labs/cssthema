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

### Encrypt the configuration in backups

The configuration in a backup holds `SECRET_KEY` and `ENCRYPTION_KEY`. With an
[age](https://age-encryption.org/) key pair, each backup stores it encrypted, so a copy of the
backup folder alone cannot be used to sign in. Make the key pair on another machine and keep the
private key there:

```bash
age-keygen -o lookforge-backup.key   # prints the public key: age1...
```

On the server, install age and add the public key to `/etc/cssthema/cssthema.env`:

```bash
sudo apt install age
echo 'BACKUP_AGE_RECIPIENT=age1...' | sudo tee -a /etc/cssthema/cssthema.env
```

Replace `age1...` with the public key from `age-keygen`. Backups and restores keep working
without the private key; you only need it to read the configuration of a backup, for example
for a restore on a new server: `age -d -i lookforge-backup.key cssthema.env.age`.

## Docker

In the folder with `compose.yaml` (`/opt/cssthema`):

```bash
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > backups/database.dump
tar czf backups/files.tar.gz .env css-files
docker compose exec -T api tar -C /data -czf - storage > backups/storage.tar.gz
```

Restore, in the same folder, with the same version as the backup. The first step wipes what is
there now, because the database must start again with the password from the `.env` in the
backup; without it the api stops on *password authentication failed*.

!!! warning
    `docker compose down -v` deletes the current database and stored files of this install.
    Only run it when the backup is the data you want to keep.

```bash
cd /opt/cssthema
sudo docker compose down -v
sudo tar xzf backups/files.tar.gz
sudo docker compose up -d postgres --wait
sudo docker compose exec -T postgres sh -c 'pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backups/database.dump
sudo docker compose up -d --wait
sudo docker compose exec -T api tar -C /data -xzf - < backups/storage.tar.gz
sudo docker compose restart api worker
```

### Nightly backup

A script that keeps one backup per day of the week, for example `/opt/cssthema/backup.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail
cd /opt/cssthema
dir="backups/$(date +%a)"
mkdir -p "$dir"
docker compose exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$dir/database.dump"
tar czf "$dir/files.tar.gz" .env css-files
docker compose exec -T api tar -C /data -czf - storage > "$dir/storage.tar.gz"
chmod -R go-rwx backups
```

Make it executable and run it every night at 03:30 as root:

```bash
sudo chmod 700 /opt/cssthema/backup.sh
echo '30 3 * * * root /opt/cssthema/backup.sh' | sudo tee /etc/cron.d/cssthema-backup
```

To restore one of them, use the restore steps above with that folder (for example
`backups/Mon/files.tar.gz`). Copy the backups to another machine as well.

`storage` holds the page snapshots, captured assets and screenshots that the database refers to.

A backup contains `.env` with `SECRET_KEY`, which signs sessions, and `ENCRYPTION_KEY`, which
protects the stored MFA secrets. Anyone who can read a backup
can take over the installation: keep backups on storage only you can read, and encrypt them
before they leave the machine (for example with `age` or `gpg`).

## ClusterForge

ClusterForge makes a backup on every node before each update and restores it with its own
command (*Restore the backup from before the update*).

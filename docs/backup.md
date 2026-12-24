# Backup and restore

A backup holds the database, the uploaded and hand-made CSS files, and the configuration with
its secrets. Store backups outside the host.

## Debian

`install.sh` sets up a nightly backup (about 03:30) and makes one before every update. The last
14 nightly backups are kept in `/var/backups/cssthema/`, and the last 14 others (change with
`BACKUP_DIR` and `BACKUP_KEEP`).

| What | Command |
| --- | --- |
| Make a backup now | `cssthema-backup` |
| List backups | `cssthema-backup list` |
| Restore | `cssthema-backup restore <folder>` |
| Test-restore into a separate database | `cssthema-backup verify` |

The backup uses the database and folders from `/etc/cssthema/cssthema.env`, also when
`DATABASE_URL` or `POSTGRES_HOST` points to another server or `STORAGE_DIR` to another disk. It
stops with an error when a folder is missing, for example because a disk is not mounted.

A restore replaces the database in one step: when something fails, the current data stays as it
was. When several servers use the same database, stop `cssthema-api` and `cssthema-worker` on the
others first. The nightly test restore compares the number of rows in every table with the
numbers from the moment of the backup, and checks that no stored file is missing.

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

`install.sh` puts `cssthema-backup.sh` next to `compose.yaml` (`/opt/cssthema`) and makes a backup
before every update. Run it as root in that folder:

| What | Command |
| --- | --- |
| Make a backup now | `./cssthema-backup.sh` |
| List backups | `./cssthema-backup.sh list` |
| Test-restore into a separate database | `./cssthema-backup.sh verify` |
| Restore | `./cssthema-backup.sh restore <folder>` |

Backups are in `/opt/cssthema/backups/`: the database, `storage` (page snapshots, captured assets
and screenshots), `css-files`, `.env` and `compose.yaml`. The last 14 nightly backups are kept, and
the last 14 others. A restore first makes a backup of what is there now, and replaces the database
in one step: when something fails, the current data stays as it was.

Every night at 03:30, with a test restore:

```bash
echo '30 3 * * * root cd /opt/cssthema && ./cssthema-backup.sh create auto >/dev/null && ./cssthema-backup.sh verify >/dev/null' | sudo tee /etc/cron.d/cssthema-backup
```

Copy the backups to another machine as well.

**On a new server:** put `.env` and `compose.yaml` from the backup in `/opt/cssthema`, run the
[install command](install.md), copy the backup folder to `/opt/cssthema/backups/` and restore it.

**Back to the version from before an update:** copy `.env` and `compose.yaml` from the backup to
`/opt/cssthema` first, then restore that backup.

An install from before this script: run the install command again, or download
[`cssthema-backup.sh`](https://github.com/jbogaert-labs/lookforge/blob/main/deploy/docker/cssthema-backup.sh)
to `/opt/cssthema`.

### Windows

`install.ps1` makes a backup in `%USERPROFILE%\cssthema\backups` before every update. To restore
one, in PowerShell in the folder with `compose.yaml` (replace `<folder>`):

```powershell
docker compose stop api worker
docker compose cp backups\<folder>\database.dump postgres:/tmp/backup.dump
docker compose exec postgres sh -c 'pg_restore --clean --if-exists --no-owner --no-acl --single-transaction -U $POSTGRES_USER -d $POSTGRES_DB /tmp/backup.dump'
docker compose cp backups\<folder>\storage api:/data
docker run --rm -v cssthema_storage:/storage alpine chown -R 10001 /storage
Copy-Item backups\<folder>\css-files\* css-files -Recurse -Force
docker compose up -d
```

A backup contains `.env` with `SECRET_KEY`, which signs sessions, and `ENCRYPTION_KEY`, which
protects the stored MFA secrets. Anyone who can read a backup
can take over the installation: keep backups on storage only you can read, and encrypt them
before they leave the machine (for example with `age` or `gpg`).

## ClusterForge

ClusterForge makes a backup on every node before each update and restores it with its own
command (*Restore the backup from before the update*).

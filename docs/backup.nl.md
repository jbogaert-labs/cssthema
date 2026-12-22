# Back-up en terugzetten

Een back-up bevat de database, de geüploade en handgemaakte CSS-bestanden, en de configuratie met
de geheimen. Bewaar back-ups buiten de host.

## Debian

`install.sh` zet een nachtelijke back-up op (rond 03:30) en maakt er een vóór elke update. De
laatste 14 blijven in `/var/backups/cssthema/` (aan te passen met `BACKUP_DIR` en `BACKUP_KEEP`).

| Wat | Commando |
| --- | --- |
| Nu een back-up maken | `cssthema-backup` |
| Back-ups bekijken | `cssthema-backup lijst` |
| Terugzetten | `cssthema-backup terugzetten <map>` |
| Proefterugzetten in een aparte database | `cssthema-backup controleren` |

## Docker

In de map met `compose.yaml` (`/opt/cssthema`):

```bash
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > backups/database.dump
tar czf backups/files.tar.gz .env css-files
docker compose exec -T api tar -C /data -czf - storage > backups/storage.tar.gz
```

Terugzetten, in dezelfde map, met dezelfde versie als de back-up. De eerste stap wist wat er nu
staat, want de databank moet opnieuw beginnen met het wachtwoord uit de `.env` van de back-up;
zonder die stap stopt de api op *password authentication failed*.

!!! warning "Let op"
    `docker compose down -v` wist de huidige databank en bewaarde bestanden van deze
    installatie. Voer het alleen uit als de back-up de gegevens zijn die je wil houden.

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

### Nachtelijke back-up

Een script dat per weekdag één back-up bewaart, bijvoorbeeld `/opt/cssthema/backup.sh`:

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

Maak het uitvoerbaar en laat het elke nacht om 03:30 als root lopen:

```bash
sudo chmod 700 /opt/cssthema/backup.sh
echo '30 3 * * * root /opt/cssthema/backup.sh' | sudo tee /etc/cron.d/cssthema-backup
```

Om er een terug te zetten, volg je de stappen hierboven met die map (bijvoorbeeld
`backups/Mon/files.tar.gz`). Kopieer de back-ups ook naar een andere machine.

`storage` bevat de paginasnapshots, vastgelegde bestanden en schermafbeeldingen waar de
databank naar verwijst.

Een back-up bevat `.env` met `SECRET_KEY`, die sessies ondertekent. Wie een back-up kan lezen,
kan de installatie overnemen: bewaar back-ups op opslag die alleen jij kunt lezen, en versleutel
ze voor ze de machine verlaten (bijvoorbeeld met `age` of `gpg`).

## ClusterForge

ClusterForge maakt vóór elke update op elke node een back-up. Terugzetten met zijn commando
*Back-up van vóór de update terugzetten*.

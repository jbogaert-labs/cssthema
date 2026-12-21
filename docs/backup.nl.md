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

Terugzetten in een nieuwe installatie (zelfde versie):

```bash
tar xzf backups/files.tar.gz
docker compose up -d postgres
docker compose exec -T postgres sh -c 'pg_restore --clean --if-exists -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backups/database.dump
docker compose up -d
docker compose exec -T api tar -C /data -xzf - < backups/storage.tar.gz
docker compose restart api worker
```

`storage` bevat de paginasnapshots, vastgelegde bestanden en schermafbeeldingen waar de
databank naar verwijst.

Een back-up bevat `.env` met `SECRET_KEY`, die sessies ondertekent. Wie een back-up kan lezen,
kan de installatie overnemen: bewaar back-ups op opslag die alleen jij kunt lezen, en versleutel
ze voor ze de machine verlaten (bijvoorbeeld met `age` of `gpg`).

## ClusterForge

ClusterForge maakt vóór elke update op elke node een back-up. Terugzetten met zijn commando
*Back-up van vóór de update terugzetten*.

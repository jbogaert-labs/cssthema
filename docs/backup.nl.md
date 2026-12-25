# Back-up en terugzetten

Een back-up bevat de database, de geüploade en handgemaakte CSS-bestanden, en de configuratie met
de geheimen. Bewaar back-ups buiten de host.

## Debian

`install.sh` zet een nachtelijke back-up op (rond 03:30) en maakt er een vóór elke update. De
laatste 14 nachtelijke back-ups blijven in `/var/backups/cssthema/`, en de laatste 14 andere (aan
te passen met `BACKUP_DIR` en `BACKUP_KEEP`).

| Wat | Commando |
| --- | --- |
| Nu een back-up maken | `cssthema-backup` |
| Back-ups bekijken | `cssthema-backup lijst` |
| Terugzetten | `cssthema-backup terugzetten <map>` |
| Proefterugzetten in een aparte database | `cssthema-backup controleren` |

De back-up gebruikt de database en mappen uit `/etc/cssthema/cssthema.env`, ook als
`DATABASE_URL` of `POSTGRES_HOST` naar een andere server wijst of `STORAGE_DIR` naar een andere
schijf. Ontbreekt een map, bijvoorbeeld omdat een schijf niet gekoppeld is, dan stopt hij met een
fout.

Terugzetten vervangt de database in één keer: gaat er iets mis, dan blijven de huidige gegevens
zoals ze waren. Gebruiken meer servers dezelfde database, stop dan eerst `cssthema-api` en
`cssthema-worker` op de andere. De nachtelijke proefterugzetting vergelijkt het aantal rijen van
elke tabel met de aantallen op het moment van de back-up, en controleert of er geen bewaard bestand
ontbreekt.

### De configuratie in back-ups versleutelen

De configuratie in een back-up bevat `SECRET_KEY` en `ENCRYPTION_KEY`. Met een
[age](https://age-encryption.org/)-sleutelpaar bewaart elke back-up die versleuteld, zodat een
kopie van de back-upmap alleen niet volstaat om aan te melden. Maak het sleutelpaar op een andere
machine en bewaar de privésleutel daar:

```bash
age-keygen -o lookforge-backup.key   # toont de publieke sleutel: age1...
```

Installeer age op de server en zet de publieke sleutel in `/etc/cssthema/cssthema.env`:

```bash
sudo apt install age
echo 'BACKUP_AGE_RECIPIENT=age1...' | sudo tee -a /etc/cssthema/cssthema.env
```

Vervang `age1...` door de publieke sleutel van `age-keygen`. Back-ups en terugzetten werken
zonder de privésleutel; die heb je alleen nodig om de configuratie van een back-up te lezen,
bijvoorbeeld bij een terugzetting op een nieuwe server: `age -d -i lookforge-backup.key cssthema.env.age`.

## Docker

`install.sh` zet `cssthema-backup.sh` naast `compose.yaml` (`/opt/cssthema`) en maakt een back-up
vóór elke update. Voer het als root uit in die map:

| Wat | Commando |
| --- | --- |
| Nu een back-up maken | `./cssthema-backup.sh` |
| Back-ups bekijken | `./cssthema-backup.sh list` |
| Proefterugzetten in een aparte database | `./cssthema-backup.sh verify` |
| Terugzetten | `./cssthema-backup.sh restore <map>` |

Back-ups staan in `/opt/cssthema/backups/`: de database, `storage` (paginasnapshots, vastgelegde
bestanden en schermafbeeldingen), `css-files`, `.env` en `compose.yaml`. De laatste 14 nachtelijke
back-ups blijven, en de laatste 14 andere. Terugzetten maakt eerst een back-up van wat er nu staat
en vervangt de database in één keer: gaat er iets mis, dan blijven de huidige gegevens zoals ze
waren.

Elke nacht om 03:30, met een proefterugzetting:

```bash
echo '30 3 * * * root cd /opt/cssthema && ./cssthema-backup.sh create auto >/dev/null && ./cssthema-backup.sh verify >/dev/null' | sudo tee /etc/cron.d/cssthema-backup
```

Kopieer de back-ups ook naar een andere machine.

**Op een nieuwe server:** zet `.env` en `compose.yaml` uit de back-up in `/opt/cssthema`, voer het
[installatiecommando](install.md) uit, kopieer de back-upmap naar `/opt/cssthema/backups/` en zet ze
terug.

**Terug naar de versie van vóór een update:** kopieer eerst `.env` en `compose.yaml` uit de back-up
naar `/opt/cssthema` en zet daarna die back-up terug.

Een installatie van vóór dit script: voer het installatiecommando opnieuw uit, of download
[`cssthema-backup.sh`](https://github.com/jbogaert-labs/lookforge/blob/main/deploy/docker/cssthema-backup.sh)
naar `/opt/cssthema`.

### Windows

`install.ps1` maakt vóór elke update een back-up in `%USERPROFILE%\cssthema\backups`. Zo zet je er
een terug, in PowerShell in de map met `compose.yaml` (vervang `<map>`):

```powershell
docker compose stop api worker
docker compose cp backups\<map>\database.dump postgres:/tmp/backup.dump
docker compose exec postgres sh -c 'pg_restore --clean --if-exists --no-owner --no-acl --single-transaction -U $POSTGRES_USER -d $POSTGRES_DB /tmp/backup.dump'
docker compose cp backups\<map>\storage api:/data
docker run --rm -v cssthema_storage:/storage alpine chown -R 10001 /storage
Copy-Item backups\<map>\css-files\* css-files -Recurse -Force
docker compose up -d
```

Een back-up bevat `.env` met `SECRET_KEY`, die sessies ondertekent, en `ENCRYPTION_KEY`, die de
opgeslagen MFA-geheimen beschermt. Wie een back-up kan lezen,
kan de installatie overnemen: bewaar back-ups op opslag die alleen jij kunt lezen, en versleutel
ze voor ze de machine verlaten (bijvoorbeeld met `age` of `gpg`).

## ClusterForge

ClusterForge maakt vóór elke update op elke node een back-up. Terugzetten met zijn commando
*Back-up van vóór de update terugzetten*.

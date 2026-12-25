# Installeren

LookForge: one look for all your self-hosted apps. LookForge (de repository en de commando's
heten nog `cssthema`) draait in Docker op een kleine Linux-host of op een Windows-pc. Kies één
manier.

## Vereisten

Gemeten op verse testinstallaties: LookForge gebruikt ongeveer 290 MB RAM vlak na de installatie
en tot 370 MB terwijl je ermee werkt, en 1,0–1,4 GB schijf. Met 256 MB wordt de api gestopt
wegens geheugentekort.

### Zonder optionele onderdelen

Thema's, editor, publiceren en de pagina Hosts; plugins uit, geen demodata.

|  | Minimum | Aanbevolen |
|---|---|---|
| CPU | 1 kern, 64-bit (amd64 of arm64) | 1 kern |
| RAM, Linux (Docker of Debian zonder Docker) | 512 MB | 1 GB |
| RAM, Windows met Docker Desktop | 4 GB | 8 GB |
| Schijf (vrij), Debian zonder Docker | 2 GB | 5 GB |
| Schijf (vrij), Linux met Docker | 3 GB | 5 GB |
| Schijf (vrij), Windows met Docker Desktop | 10 GB | 20 GB |
| Software | Linux met Docker Engine en Docker Compose 2.20, Debian 12/13 zonder Docker, of Windows 10/11 (64-bit) met Docker Desktop | Actuele Docker-release op Debian 12/13 of Ubuntu 24.04 LTS |
| Container | Proxmox LXC: unprivileged, met nesting en keyctl aan. | |

### Met alles

Alle plugins aan (NPM-koppeling, importer, paletten, AI-voorstellen, themaset,
ntfy-meldingen, Over & updates), demodata, en echt gebruik: tientallen apps met snapshots,
screenshots, versies en back-ups.

|  | Minimum | Aanbevolen |
|---|---|---|
| CPU | 1 kern | 2 kernen |
| RAM, Linux (Docker of Debian zonder Docker) | 1 GB | 2 GB |
| RAM, Windows met Docker Desktop | 4 GB | 8 GB |
| Schijf (vrij), Debian zonder Docker | 5 GB | 10 GB |
| Schijf (vrij), Linux met Docker | 5 GB | 10 GB |
| Schijf (vrij), Windows met Docker Desktop | 10 GB | 20 GB |

Opmerkingen:

- **Windows**: Docker Desktop draait een Linux-VM (WSL 2) en heeft zelf een minimum van 4 GB RAM,
  los van wat LookForge nodig heeft.
- **Eerste installatie en updates op Debian zonder Docker** bouwen het dashboard op de host: dat
  vraagt een paar minuten ongeveer 2 GB vrij RAM (RAM plus swap). De Docker-installaties halen
  kant-en-klare images binnen en bouwen niets.
- **Vastlegtooling** (`vastleggen.py` met Playwright en Chromium) draait op je eigen pc, niet op
  de server: ongeveer 1 GB schijf en 0,5 GB RAM tijdens het vastleggen.
- **Lokale AI** voor de AI-voorstellen zit er niet bij: het model bepaalt het RAM/VRAM
  (bijvoorbeeld qwen3:0.6b ongeveer 0,5 GB, 8B-modellen ongeveer 5–6 GB).

De installatiescripts controleren de waarden van *Zonder optionele onderdelen* voor ze iets
veranderen. Onder het minimum stopt het Docker-script (zet `SKIP_CHECKS=1` om toch door te gaan);
tussen minimum en aanbevolen waarschuwt het en gaat het door. Het Debian-script zonder Docker
waarschuwt alleen.

## Linux met Docker (één regel)

```bash
curl -fsSL https://docs.jbogaert.be/lookforge/install.sh | bash
```

Op een minimale Debian: installeer eerst curl met apt install curl; als root laat je sudo weg.

Het script:

- controleert de CPU (amd64 of arm64), het RAM en de vrije schijfruimte;
- biedt aan Docker te installeren met het officiële script van get.docker.com als het ontbreekt
  (de vraag staat standaard op ja, `[Y/n]`; `NONINTERACTIVE=1` vóór `bash` zegt ja zonder te
  vragen), en controleert Compose v2;
- haalt `compose.yaml` van de nieuwste release naar `/opt/cssthema` en schrijft een `.env` met willekeurige geheimen
  (`chmod 600`);
- draait `docker compose pull` en `docker compose up -d`;
- toont het adres van het dashboard, het CSS-adres, een eerste admin-account `admin@cssthema` met een tijdelijk
  wachtwoord en de link naar deze documentatie.

**Bijwerken**: draai hetzelfde commando opnieuw. Het installeert de nieuwste release; je
gegevens en de instellingen in `.env` blijven, alleen `CSSTHEMA_VERSION` gaat mee.

Wil je het script eerst lezen? Download het, lees het, en draai dan `bash install.sh`.
Instellingen voor de eerste keer zet je vóór `bash`, bijvoorbeeld
`HTTP_PORT=8081 DEFAULT_LANGUAGE=nl bash install.sh`. Alle opties staan bovenaan
[install.sh](install.sh).

## Docker Compose met de hand

Hetzelfde als het script, stap voor stap. Vervang `v1.2.3` door de
[nieuwste release](https://github.com/jbogaert-labs/lookforge/releases):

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

Het laatste commando toont een eenmalig wachtwoord voor je eerste aanmelding. LookForge draait als
gebruiker 10001 en bewaart de scripts van de thema's in `css-files`; kan die gebruiker daar niet
schrijven, dan ontbreken die scripts tot je de eigenaar aanpast en herstart.

Zet in `.env` het netwerk van je pc bij `TRUSTED_PROXIES`, bijvoorbeeld
`TRUSTED_PROXIES=172.16.0.0/12,192.168.0.0/16`, en draai `sudo docker compose up -d` opnieuw.
Anders toont het dashboard alleen welk adres nog niet toegelaten is.

## Windows (één regel)

In PowerShell:

```powershell
irm https://docs.jbogaert.be/lookforge/install.ps1 | iex
```

Het script controleert RAM en vrije schijfruimte, biedt aan Docker Desktop te installeren met
`winget install -e --id Docker.DockerDesktop` als het ontbreekt (start daarna Docker Desktop en
draai het commando opnieuw), en zegt duidelijk wanneer Docker Desktop niet draait. Het installeert
in `%USERPROFILE%\cssthema`, schrijft een `.env` met geheimen uit de random-generator van
Windows, start LookForge en opent het dashboard in je browser. Opnieuw draaien = bijwerken. De
opties staan bovenaan [install.ps1](install.ps1).

## Debian 13 zonder Docker

Alles rechtstreeks op de host (nginx, PostgreSQL, Redis, geen containers), als root in een lege
container (LXC) of VM. Dit is een ander script dan de Docker-regel hierboven: het installeert git,
haalt LookForge binnen in `/opt/cssthema` (de nieuwste release) en zet alles op. Dezelfde regel opnieuw
draaien = bijwerken. Met `CSSTHEMA_VERSION=v1.2.3` vóór `bash` kies je een release;
`CSSTHEMA_BRANCH=main` volgt de ontwikkelbranch.

```bash
curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/lookforge/main/deploy/debian/install.sh | TRUSTED_PROXIES=192.0.2.0/24 PUBLIC_BASE_URL=https://css.example.com bash
```

Op een minimale Debian: installeer eerst curl met apt install curl; als root laat je sudo weg.

Vervang `192.0.2.0/24` door het netwerk van je pc en `https://css.example.com` door je publieke
CSS-domein. Het dashboard staat op `http://<IP van de container>/` (alleen op het LAN);
`DASHBOARD_HOST` is alleen nodig als je het ook via een naam in je reverse proxy opent.
Het script installeert nginx, PostgreSQL, Redis en de app, een nachtelijke back-up en de
zelfupdate, en toont het adres van het dashboard en een eerste admin-account. Dezelfde vereisten
gelden.

## ClusterForge

Met ClusterForge kies je de LookForge-template (drie nodes, hoge beschikbaarheid). ClusterForge
beheert dan updates en back-ups; de zelfupdate in LookForge staat uit.

## Na de installatie

1. Open `http://<IP van de host>:8080/` (Windows: `http://localhost:8080/`; Debian zonder
   Docker: poort 80) en meld je aan met het account dat het script toonde. Kies een eigen
   wachtwoord en scan de MFA-QR-code.
2. Maak in je reverse proxy een host voor je publieke CSS-domein (bijvoorbeeld
   `https://css.example.com`) die naar LookForge doorstuurt, zonder aanmelden.
3. Zet dat adres als `PUBLIC_BASE_URL`: in `/opt/cssthema/.env` (Docker; daarna
   `cd /opt/cssthema && sudo docker compose up -d`) of `/etc/cssthema/cssthema.env` (Debian
   zonder Docker; daarna `sudo systemctl restart cssthema-api cssthema-worker`). Zolang je dat
   niet doet, wijst de regel voor je proxy naar `http://localhost:8080` en doet hij niets; het
   dashboard en de pagina **Hosts** waarschuwen daarvoor.
4. Open **Hosts** in het dashboard en kopieer de regel voor je proxy hosts. De kaart **Eerste
   stappen** op het dashboard toont wat nog overblijft.

### Meer gebruikers

Een admin maakt accounts aan via **Gebruikers › Nieuwe gebruiker**; het dashboard toont één keer
een eenmalig wachtwoord. Op de server kan het ook, bijvoorbeeld als niemand zich nog kan aanmelden:

```bash
docker compose exec api cssthema-account new <e-mail> --role viewer
```

Draai het in `/opt/cssthema`. Rollen zijn `viewer`, `editor` en `admin`. Op Debian zonder Docker:
`sudo cssthema-account new <e-mail> --role viewer`. Bij de eerste aanmelding kiest de gebruiker
een eigen wachtwoord en stelt die MFA in.

## Verwijderen

!!! warning "Let op"
    Dit verwijdert LookForge met al zijn gegevens: thema's, versies, paletten, accounts en de
    databank. Maak eerst een back-up als je er iets van terug wil kunnen halen.

Docker:

```bash
cd /opt/cssthema && sudo docker compose down -v --rmi all
sudo rm -rf /opt/cssthema
```

`down -v` verwijdert ook de volumes (databank en bewaarde bestanden), `--rmi all` de images.
Haal daarna de regel uit je proxy hosts.

Windows: in PowerShell `cd $env:USERPROFILE\cssthema; docker compose down -v --rmi all`, en
verwijder daarna de map `%USERPROFILE%\cssthema`.

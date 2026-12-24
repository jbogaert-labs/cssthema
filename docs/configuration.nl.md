# Configuratie

Instellingen zijn omgevingsvariabelen: in `.env` naast `compose.yaml` (Docker) of in
`/etc/cssthema/cssthema.env` (Debian). Herstart na een wijziging: `docker compose up -d` of
`systemctl restart cssthema-api cssthema-worker`. Veel instellingen kun je ook in het dashboard
onder **Beheer** wijzigen; een omgevingsvariabele wint altijd van het dashboard.

| Variabele | Standaard | Betekenis |
| --- | --- | --- |
| `PUBLIC_BASE_URL` | `http://localhost:8080` | Adres waar je apps de CSS vandaan halen (https, zonder / op het einde). |
| `DASHBOARD_HOST` | `localhost` | Hostna(a)m(en) van het dashboard. Andere namen krijgen alleen CSS en scripts. Op het IP van de host staat het dashboard altijd. |
| `TRUSTED_PROXIES` | `172.16.0.0/12` (Docker-netwerken); de installatieregel schrijft `172.16.0.0/12,10.0.0.0/8,192.168.0.0/16` | Adressen en netwerken die het dashboard en de api mogen gebruiken: je reverse proxy en/of het netwerk van je pc. Van elders krijgt een verzoek 403, ook met een geldige API-key. Maak het zo krap als je kan. |
| `REAL_IP_PROXIES` | leeg | IP-adres van je reverse proxy: alleen van daar neemt LookForge het adres van de client over (`X-Forwarded-For`), voor de aanmeldlimiet en de auditlog. Nooit een netwerk met gewone toestellen. Leeg = de losse adressen, niet de netwerken, uit `TRUSTED_PROXIES`. |
| `EXCLUDED_HOSTS` | leeg | Hosts die nooit een thema krijgen, zoals je identity provider. |
| `OUTBOUND_ALLOW` | leeg | Beperkt de uitgaande verzoeken van LookForge (pagina importeren, NPM-import) tot deze hostnamen (`apps.example.com`, of `.example.com` voor een domein met subdomeinen) en netwerken (`192.0.2.0/24`). Leeg = elk adres dat niet toch al geblokkeerd is (de server zelf, loopback, link-local). |
| `AGENT_MAX_NEW_HOSTS_PER_DAY` | `25` | Nieuwe hosts die één API-key met `snapshots:push` per dag mag aanmaken. Hosts die al bestaan blijven altijd werken. `0` = geen limiet. |
| `THEME_VERSIONS_KEEP` | `0` | Zoveel versies per thema bewaren; oudere gaan 's nachts weg. `0` = alle. De live versie en versies waar een bewaarde rollback op teruggaat, blijven altijd. Het vaste adres van een gewiste versie (`/<thema>@3.css`) geeft 404. |
| `TRASH_RETENTION_DAYS` | `0`; nieuwe installaties `90` | Verwijderde thema's, diensten en paletten gaan na zoveel dagen definitief weg. `0` = nooit. |
| `AGENT_SNAPSHOT_RETENTION_DAYS` | `0`; nieuwe installaties `90` | Pagina's van ClusterForge die het zoveel dagen niet meer controleerde, gaan 's nachts weg, zoals met **Opruimen** op **Services**. `0` = alleen met de knop. |
| `AUDIT_RETENTION_DAYS` | `730` | Regels in het auditlogboek die ouder zijn, gaan 's nachts weg. `0` = alles bewaren. |
| `AI_MAX_PER_HOUR`, `AI_MAX_PER_DAY` | `10`, `50` | AI-voorstellen per gebruiker per uur en voor de hele installatie per dag (elk voorstel rekent Anthropic aan). `0` = geen limiet. |
| `API_DOCS` | leeg | `true` toont de api-docspagina's (`/api/docs`, `/api/redoc`). Leeg = alleen als `ENVIRONMENT` niet `production` is. Laat het uit op een echte installatie. |
| `AUTH_MODE` | `lokaal` | `lokaal` = accounts met wachtwoord + MFA (Authentik kan erbij). `geen` = geen login, alleen om te testen: elke request is de beheerder. |
| `DEFAULT_LANGUAGE` | `en` | Taal voor nieuwe gebruikers en het aanmeldscherm (`en`, `nl`). |
| `SECRET_KEY` | gegenereerd | Ondertekent sessies. Geheim houden; wijzigen meldt iedereen af. De api start niet met een lege waarde of een voorbeeldwaarde; gebruik minstens 32 willekeurige tekens (`openssl rand -hex 32`). |
| `ENCRYPTION_KEY` | leeg | Versleutelt geheimen in de database (MFA-geheimen, client secret van Authentik, token voor meldingen). Leeg = afgeleid van `SECRET_KEY`. Bewaar hem bij je back-ups: met een andere sleutel moeten accounts MFA opnieuw instellen. |
| `REDIS_PASSWORD` | gegenereerd | Alleen Docker: wachtwoord van de Redis-container. De installers voegen er een toe bij een update. Leeg = Redis zonder wachtwoord. |
| `POSTGRES_HOST` | `localhost` | Databaseserver (met `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD` en `POSTGRES_DB`, of alles samen in `DATABASE_URL`). Een cluster zonder virtueel adres: zet elke node in de lijst (`db1.example.com,db2.example.com:5433`); LookForge verbindt met de node waarop geschreven kan worden. |
| `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW` | `10`, `10` | Databaseverbindingen van de api: vast, en extra bij drukte. Daar komen er 5 bij voor de publieke CSS en 5 voor de worker (`DATABASE_PUBLIC_POOL_SIZE`, `DATABASE_WORKER_POOL_SIZE`), dus hoogstens 30 per node. Houd het totaal van alle nodes onder `max_connections` van PostgreSQL (standaard 100). |
| `DATABASE_STATEMENT_TIMEOUT`, `DATABASE_LOCK_TIMEOUT`, `DATABASE_IDLE_TRANSACTION_TIMEOUT` | `60`, `30`, `120` | Seconden waarna de database een query, het wachten op een slot en een stilstaande transactie stopt. `0` = geen limiet. |
| `MIGRATION_DATABASE_URL` | leeg | Database-URL van de eigenaarsrol voor de migraties; de app gebruikt dan zijn eigen rol uit `DATABASE_URL` en kan het auditlogboek niet aanpassen. Zie [Beveiliging](security.md#een-eigen-databaserol-voor-de-app-optioneel). |
| `BACKUP_AGE_RECIPIENT` | leeg | Alleen Debian: publieke age-sleutel (`age1…`); elke back-up bewaart de configuratie dan alleen versleuteld. Zie [Back-up](backup.md#de-configuratie-in-back-ups-versleutelen). |
| `HTTP_PORT` | `8080` | Alleen Docker: poort op de host. |
| `UPDATE_REPO` | deze repository | `eigenaar/naam` op GitHub voor de releasecheck. |
| `DOCS_URL`, `SPONSOR_URL`, `COFFEE_URL` | leeg | Links op **Over & updates**. Leeg: de standaardlinks van het project (GitHub Sponsors en Buy me a coffee). Zet de plugin *Over & updates* uit om ze te verbergen. |
| `NTFY_URL`, `NTFY_TOPIC`, `NTFY_TOKEN` | leeg | Meldingen via ntfy (plugin). Leeg = uit. |
| `ANTHROPIC_API_KEY` | leeg | Optionele AI-voorstellen in de editor. Leeg = uit. |
| `BUNDLED_THEMES` | `true` | Bij het starten elk thema (`alg-*`, `alg-var-*`, huisstijl) en script (`algemeen.js`, `eff-*.js`) uit de standaardset publiceren dat nog niet bestaat, zodat ze meteen te kiezen zijn op **Hosts**. Elke naam maar één keer: een verwijderd thema komt niet terug. `false` = uit. Zie [Thema's](themes.md). |

De volledige lijst met uitleg staat in
[`deploy/docker/env.example`](https://github.com/jbogaert-labs/lookforge/blob/main/deploy/docker/env.example).

## Authentik (optioneel)

Authentik is een extra aanmeldweg, nooit een vervanging: lokaal aanmelden blijft altijd werken,
en een account wordt pas gekoppeld als de gebruiker dat zelf doet in **Mijn account**. Instellen
via **Beheer › Authentik**.

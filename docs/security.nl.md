# Beveiliging

## Een kwetsbaarheid melden

Meld een beveiligingsprobleem **nooit in een publieke issue**. Gebruik het privé-meldformulier
van GitHub: open het tabblad **Security** van de repository en kies
**Report a vulnerability**. Vermeld de versie (Beheer › Over & updates), hoe je het probleem
opwekt en wat een aanvaller ermee kan. Alleen de nieuwste release krijgt beveiligingsfixes.

Elke host van LookForge antwoordt ook op `/.well-known/security.txt` (RFC 9116). Zet je eigen
contact met `SECURITY_CONTACT` (`mailto:`- of `https:`-adressen, met komma's) en eventueel
`SECURITY_POLICY_URL`.

## Wat LookForge zelf doet

- **Aanmelden** met e-mailadres, wachtwoord en MFA (TOTP) voor elk account. Authentik (OIDC)
  kan erbij als extra manier om aan te melden; het vervangt de lokale login nooit en maakt of
  koppelt nooit zelf accounts.
- **Rollen**: Admin, Editor en Viewer. API-keys kunnen nooit meer dan de rol van wie ze
  maakte, en elke scope opent alleen zijn eigen endpoints: `themes:read` leest thema's,
  paletten, scripts en hosts; `themes:write` wijzigt conceptthema's en paletten;
  `themes:publish` is ook nodig voor alles wat live komt of verdwijnt (publiceren,
  terugrollen, importeren met publiceren, een thema met versies verwijderen, herstellen of
  hernoemen); definitief verwijderen vraagt een aangemelde sessie; `services:read`/`services:write` lezen en wijzigen
  services en pagina's; `snapshots:push` levert alleen pagina's aan; `audit:read` leest de
  audit-log en de systeeminfo (alleen keys van een Admin). Gebruikers, aanmeldingen, API-keys, instellingen,
  plugins, updates, scripts, host-koppelingen en de gedeelde themaset kan je alleen aangemeld
  in het dashboard beheren, nooit met een API-key. Een endpoint zonder scope weigert elke key.
  Aanmeldingen (met hun IP-adres) komen ook in de audit-log, dus een key van een Admin met
  `audit:read` kan ze daar lezen; geef die scope alleen aan keys die hem nodig hebben.
- **API-keys volgen hun eigenaar, niet de aanmeldblokkering**: een key werkt niet meer als zijn
  eigenaar uitgeschakeld of verwijderd is of zich niet meer kan aanmelden (bv. een
  Authentik-account terwijl Authentik uit staat). De tijdelijke blokkering na te veel foute
  wachtwoorden of codes blokkeert alleen het aanmelden; de keys van dat account blijven werken.
  Trek een key in of schakel het account uit om hem te stoppen.
- **Het dashboard is niet publiek**: het antwoordt alleen op de hostnamen in `DASHBOARD_HOST`
  en op de IP-adressen van de machine. De api aanvaardt alleen verzoeken van
  `TRUSTED_PROXIES`; het adres van de client komt alleen van de proxy in `REAL_IP_PROXIES`, en
  `HTTP_ALLOW_FROM` beperkt wie poort 80 überhaupt bereikt. Een browser van een ander adres
  krijgt een pagina met het adres dat LookForge zag en het commando om het toe te voegen; een
  API-key van zo'n adres wordt geweigerd, ook een geldige.
- **Verzoeken van andere sites worden geweigerd**: een verzoek uit een browser dat iets wijzigt,
  moet een passende `Origin` en `Sec-Fetch-Site: same-origin` (of `none`) meesturen, en het
  sessiecookie is `SameSite=Strict`. Scripts en tools zoals curl sturen geen van beide; zij
  hebben een sessie of API-key nodig en komen alleen binnen via `TRUSTED_PROXIES`.
- **Limieten** op aanmelden, de api en de publieke CSS; AI-voorstellen hebben een limiet per
  gebruiker per uur en per installatie per dag, en een agent-key mag per dag maar een beperkt
  aantal nieuwe hosts aanmaken.
- **Afmelden houdt stand**: de afgemelde cookie staat in Redis (in Docker op schijf). Kan Redis
  hem niet bewaren, dan worden alle sessies van dat account afgemeld.
- **Geen versie voor vreemden**: het versienummer staat er pas na het aanmelden, en `/healthz`
  geeft het alleen aan verzoeken van de machine zelf.
- **Bekende wachtwoorden worden geweigerd**: een nieuw wachtwoord mag niet een van zo'n 10.000
  gelekte wachtwoorden zijn, ook niet met cijfers of leestekens eromheen.
- **Content-Security-Policy zonder `'unsafe-inline'`** voor scripts en stijlblokken: nginx zet
  per verzoek een nieuwe nonce, en alleen scripts met die nonce (en wat zij laden) draaien, niet
  elk script op het eigen adres van het dashboard. Alleen `style`-attributen blijven toegestaan,
  omdat de code-editor (Monaco) zijn regels daarmee tekent. Andere sites mogen het dashboard
  niet in een frame tonen. De end-to-endtests draaien het dashboard onder deze policy.
- **Geïmporteerde pagina's worden zonder code bewaard**: HTML van een pagina-upload, een kloon
  met je browser, de agent of een vastleggingsarchief wordt met een parser opnieuw opgebouwd,
  zonder scripts, event handlers, scriptlinks of ingebedde documenten. SVG-bestanden uit die
  pagina's verschijnen alleen als afbeelding.
- **Geen api-docspagina's in productie**: Swagger UI en ReDoc laden scripts van een publiek CDN,
  dus `/api/docs`, `/api/redoc` en `/api/v1/openapi.json` zijn er alleen met `API_DOCS=true`, of
  als `API_DOCS` leeg is en `ENVIRONMENT` niet `production`. De api logt dan bij de start een
  waarschuwing. Het schema staat in de repo (`backend/openapi.json`). Api-antwoorden zonder
  eigen policy krijgen `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` en,
  tenzij ze er zelf een zetten, `Cache-Control: no-store`.
- **Andere headers**: `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`,
  `Permissions-Policy` en `Cross-Origin-Opener-Policy`.
- **Geheimen** (MFA-geheimen, client secret van Authentik, token voor meldingen) staan
  versleuteld bewaard met `ENCRYPTION_KEY` (of `SECRET_KEY` als die leeg is). Bewaar die sleutel
  bij je back-ups: na een terugzetting met een andere sleutel moeten accounts MFA opnieuw
  instellen (`cssthema-account reset`).
- **Het auditlogboek kan alleen groeien**: er kunnen alleen rijen bij. Oude rijen wist een
  databasefunctie die de laatste 7 dagen nooit raakt. Voor de sterkste garantie gebruikt de app
  een eigen databaserol (zie hieronder), zodat zelfs wie het databasewachtwoord van de app heeft
  het logboek niet kan aanpassen.
- **Geen telemetrie.** LookForge neemt alleen contact op met GitHub om nieuwe releases te
  zoeken, en dat kan je uitzetten.

## Een eigen databaserol voor de app (optioneel)

Standaard gebruiken de app en de migraties één databaserol, die eigenaar is van de tabellen.
Met een tweede rol kan de app auditrijen alleen nog toevoegen en lezen, terwijl de migraties de
eigenaar houden. Maak de rol één keer aan als PostgreSQL-superuser (op Debian:
`sudo -u postgres psql`):

```sql
CREATE ROLE lookforge_app LOGIN PASSWORD 'een-lang-willekeurig-wachtwoord';
GRANT CONNECT ON DATABASE cssthema TO lookforge_app;
```

Geef de app daarna die rol en de migraties de eigenaar, in het env-bestand
(`/etc/cssthema/cssthema.env` op Debian):

```bash
DATABASE_URL=postgresql+asyncpg://lookforge_app:een-lang-willekeurig-wachtwoord@localhost:5432/cssthema
MIGRATION_DATABASE_URL=postgresql+asyncpg://cssthema:het-wachtwoord-van-de-eigenaar@localhost:5432/cssthema
```

Vervang beide wachtwoorden door je eigen; de eigenaar is de rol die nu in gebruik is. Na elke
migratie geeft LookForge de app-rol precies de rechten die hij nodig heeft.

## Wat bij je reverse proxy hoort

TLS, HSTS, open poorten en de firewall zijn voor al je apps dezelfde, dus die stel je één keer
in bij de reverse proxy of op de host, niet in elke app. LookForge stuurt zelf geen HSTS: zet
*HSTS* aan voor de host in Nginx Proxy Manager (tabblad SSL), of in de proxy die je gebruikt.

## Thema's en scripts

Thema's en scripts die een admin publiceert, draaien bewust in je apps. Geef de rollen Admin en
Editor dus alleen aan mensen die je vertrouwt, en laad geen scripts in gevoelige apps zoals een
wachtwoordkluis.

Omdat een script draait in de sessie van wie een gethemede app opent, kan alleen een **Admin die
aangemeld is in het dashboard** scripts uploaden, vervangen of verwijderen, scripts aan een
host-koppeling toevoegen of weghalen (ook `*` en de acties bulk, import en huisstijl), een
koppeling met scripts aanzetten of hernoemen, een koppeling weghalen of hernoemen
waardoor die host de scripts van `*` krijgt, of `extra_js` in de gedeelde themaset wijzigen.
Een Editor beheert thema's, paletten en de CSS van hosts. Een API-key kan nooit scripts wijzigen.

Met aanmelden aan vraagt het dashboard vóór zo'n wijziging je wachtwoord en MFA-code (of een
nieuwe aanmelding met SSO). Die bevestiging geldt 10 minuten in dezelfde browser. Met
meldingen (ntfy) aan geeft elke wijziging van een script of van de scripts van een host een
melding.

Het vaste blok per host (*Hosts › NPM-config*, of `regel.py --per-app`) legt elk script vast met
`integrity="sha384-…"`: een browser voert alleen precies het bestand uit waarvoor je het blok
kopieerde. Kopieer het blok opnieuw als je een script vervangt; tot dan laadt dat script niet. De
regel met `$ct_host` volgt de pagina *Hosts* zonder nieuw blok en kan de inhoud dus niet vastleggen.

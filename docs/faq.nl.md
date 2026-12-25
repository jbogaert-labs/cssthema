# Veelgestelde vragen

**Moet mijn app aangepast worden?**
Nee. De reverse proxy voegt één `<link>` (en eventueel een script) aan de pagina toe.

**Welke reverse proxies werken?**
Alles wat de inhoud van het antwoord kan herschrijven, zoals nginx met `sub_filter`. Nginx Proxy
Manager is het best beschreven: plak de regel van de pagina **Hosts** in het tabblad *Advanced*.

**Mijn apps laden traag zolang LookForge gestopt is. Wat nu?**
Zet `proxy_connect_timeout 2s;` in het tabblad *Advanced* van de proxy host van het CSS-domein.
Pagina's verschijnen dan na twee seconden zonder thema, in plaats van tot een minuut te wachten.
Zie [Reverse proxy](reverse-proxy.md#twee-adressen).

**Een app ziet er na zijn update kapot uit. Wat nu?**
Open **Hosts › Alles controleren**: dat zegt per host wat er mis is. Zet de host op alleen het
algemene thema, of herstel het app-thema in de editor.

**Ik ben mijn wachtwoord kwijt.**
Een andere admin geeft je een eenmalig wachtwoord via **Gebruikers › Wachtwoord wijzigen** (je
MFA blijft), of reset daar je MFA als je je telefoon kwijt bent. Op de server: Debian
`cssthema-account reset <e-mail>`, Docker `docker compose exec api cssthema-account reset <e-mail>`.
Je krijgt dan een tijdelijk wachtwoord en stelt MFA opnieuw in.

**Hoe voeg ik een gebruiker toe?**
Via **Gebruikers › Nieuwe gebruiker**, of op de server met
`docker compose exec api cssthema-account new <e-mail> --role viewer`. Zie
[Meer gebruikers](install.md#meer-gebruikers).

**Kan ik een taal toevoegen?**
Ja. Kopieer `frontend/src/locales/en` naar een map met de nieuwe taalcode en vertaal de bestanden.
Voor deze site zet je een `<pagina>.<code>.md` naast elke pagina in `docs/`. Zie
[docs/ops/languages.nl.md](https://github.com/jbogaert-labs/lookforge/blob/main/docs/ops/languages.nl.md).

**Waar meld ik een beveiligingsprobleem?**
Privé, zoals beschreven in
[SECURITY.md](https://github.com/jbogaert-labs/lookforge/blob/main/SECURITY.md).

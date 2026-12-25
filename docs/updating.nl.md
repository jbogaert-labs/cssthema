# Bijwerken

**Beheer › Over & updates** toont de versie die draait, nieuwe releases met hun releasenotities, en
hoe deze installatie bijgewerkt wordt. Releases volgen [semantic versioning](https://semver.org);
de wijzigingen staan in de
[changelog](https://github.com/jbogaert-labs/lookforge/blob/main/CHANGELOG.md).


![About & updates](assets/screenshots/about-updates.png)

## Debian: één klik

Kies de release, vul je wachtwoord en MFA-code in en klik **Bijwerken naar …**. LookForge:

1. maakt een back-up van de database en de configuratie;
2. installeert de release;
3. controleert of de nieuwe versie gezond is;
4. draait automatisch terug (code en gegevens) als die controle mislukt.

Vink *Proefdraaien* aan om alleen te controleren of een update zou lukken. Met de hand:
`git -C /opt/cssthema fetch --tags && git -C /opt/cssthema checkout --detach <tag> && bash /opt/cssthema/deploy/debian/install.sh`.

## Docker

Draai het installatiescript opnieuw: het zet `CSSTHEMA_VERSION` in `.env` op de nieuwste release,
neemt `compose.yaml` uit diezelfde release en start alles. Je andere instellingen blijven.
*Beheer › Over & updates* toont het juiste commando voor jouw installatie.

Met de hand: pas `CSSTHEMA_VERSION` aan, haal `compose.yaml` van die release in de map met `.env`
(`/opt/cssthema`) en start alles. Zonder de nieuwe `compose.yaml` mis je wijzigingen aan de
diensten, zoals nieuwe instellingen of een strenger afgeschermde container:

```bash
cd /opt/cssthema
# Vervang v1.2.3 door de release die je in CSSTHEMA_VERSION zette.
curl -fsSL -o compose.yaml https://raw.githubusercontent.com/jbogaert-labs/lookforge/v1.2.3/compose.yaml
docker compose pull && docker compose up -d
```

Een versie die je zelf in `.env` zet, blijft staan: een release-tag zoals
`v1.2.3` (`1.2.3` werkt ook; `v1.2` of `1.2` volgt de patchreleases van die versie). Databasemigraties lopen automatisch als de api start.

De images hebben een ondertekende verklaring van waar ze gebouwd zijn. Controleren met de
[GitHub CLI](https://cli.github.com):

```bash
gh attestation verify oci://ghcr.io/jbogaert-labs/cssthema-api:v1.2.3 --repo jbogaert-labs/lookforge
```

Images tot en met v0.15.0 zijn gebouwd toen de repository nog `cssthema` heette: controleer die
met `--repo jbogaert-labs/cssthema`.

## ClusterForge

Niet via LookForge zelf bijwerken. In ClusterForge: **Clusters › cssthema › Specificatie ›
Wijzigen…**, zet **LookForge version** op de release-tag of commit die **Over & updates** toont,
en dan **Plan bekijken › Toepassen**. ClusterForge werkt de nodes één voor één bij, telkens eerst
met een back-up.

Zolang nodes verschillende releases draaien, gebruiken ze allebei de database die de eerste node
gemigreerd heeft. Dat werkt tussen een release en de eerstvolgende: sla dus geen releases over
als je per node bijwerkt, en werk alle nodes dezelfde dag bij. Elke node heeft dezelfde
`ENCRYPTION_KEY` en `SECRET_KEY` nodig. Een node die herstart vóór zijn eigen update, logt
`database_newer_than_code` en start gewoon. Release 0.14 en ouder kan dat nog niet: zo'n node
blijft draaien, maar start na een herstart pas weer als hij bijgewerkt is.


## Crashlog en een bug melden

**Beheer › Over & updates › Crashlog** houdt de fouten van de api en de worker bij (in
`STORAGE_DIR/crashlog/`, hoogstens 512 kB per proces), met wachtwoorden, tokens en sleutels
gemaskeerd. Er wordt niets verstuurd. Zet het uit met **Fouten bijhouden**, download het met
**Exporteren** en gebruik **Bug melden op GitHub**: het bugformulier opent met je versie al
ingevuld; sleep het geëxporteerde bestand in het vak *Logs*. **Leegmaken** gooit de bewaarde
fouten weg.

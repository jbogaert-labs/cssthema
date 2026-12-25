# Thema's en paletten

## Thema's

Een thema is een CSS-bestand met een naam en een slug, bv. `grafana` → `/grafana.css` op het
publieke CSS-domein.

- **Draft en gepubliceerd**: je bewerkt een draft; pas **Publiceren** zet het live. Elke
  publicatie is een nieuwe versie, met een diff tegenover de vorige en **terugzetten** in één klik.
- **Live editor**: Monaco met CSS-aanvulling en linting, en ernaast een preview op een snapshot
  van de echte app-pagina (uit **Services**).
- **Kleurpaneel** (Ctrl+K › *Kleurpaneel*): elke kleur van het thema als staal met hex en RGB,
  en de `--`-variabelen waarin ze staat. Een wijziging staat meteen in de editor en de preview;
  **Terug naar origineel** draait ze allemaal terug, **Als variant bewaren** zet ze in een nieuw
  thema (als concept) en zet dit thema terug. Werkt op elk thema, met of zonder palet.
- **CSS-template maken** (preview): met een gekoppeld palet wijzen de rollen in `:root` naar zijn
  tokens (`var(--ct-bg, …)`), met de kleur van de pagina als terugval.
- **Dupliceren, exporteren en importeren**: per thema, of alle thema's in één bestand.
- **Controle bij publiceren**: syntaxfouten, `url()` of `@import` naar een host buiten de
  allowlist en scripttrucs (`expression(`, `javascript:`) worden geweigerd, met het regelnummer.

## Paletten

Een palet is een set kleuren als `--ct-*`-variabelen (`--ct-bg`, `--ct-surface`, `--ct-fg`,
`--ct-muted`, `--ct-accent`, …). Een thema dat die variabelen gebruikt, volgt zijn palet: kies
een ander palet en elke app met dat thema verandert tegelijk van kleur.

LookForge heeft ingebouwde paletten (Nord, Dracula, Catppuccin, Gruvbox, Solarized, Tokyo Night,
Terminal) en toont voor elk een WCAG-contrastcontrole. Dupliceer een ingebouwd palet om het aan
te passen, of importeer er een als JSON.

Een gewijzigd palet komt in een thema als je dat thema publiceert, en in de gedeelde themaset als
je op **In themaset zetten** klikt. Een palet is hoogstens 32 KB, alle gepubliceerde samen 256 KB.

Je eigen apps kunnen dezelfde `--ct-*`-tokens gebruiken: zie [Gedeelde themaset](theme-set.md).

## Hosts: welke app krijgt wat

Op de pagina **Hosts** heeft elke proxy host een stapel thema's, in volgorde: meestal eerst een
algemene huisstijl, dan het thema van die app. Hosts zonder eigen rij volgen `*`. De proxy laadt
`/host/<hostnaam>.css`: die stapel in één bestand, met ETag en caching.

## Kant-en-klare thema's, kleuren en effecten

Een nieuwe installatie publiceert bij de eerste start de standaardset uit
[`themes/`](https://github.com/jbogaert-labs/lookforge/tree/main/themes), zodat je meteen kan
kiezen op **Hosts**:

- **Algemeen thema**: `algemeen.css` en de lichtere modules (`alg-kern`, `alg-fw-*`,
  `alg-app-*`) werken op bijna elke app, met de netwerkachtergrond van `algemeen.js` die de muis
  volgt.
- **App-thema's** (`alg-<app>`) voor tientallen bekende self-hosted apps.
- **Huisstijl** (`huisstijl`, `hs-*`): **Hosts › Huisstijl op alle hosts** zet hem op je eigen
  hosts, met per herkende app een passend thema. Eerst als proefronde.
- **Kleurvarianten**: 47 donkere paletten (`alg-var-nord`, `alg-var-tokyonight`,
  `alg-var-matrix`, `alg-var-kerst`, `alg-var-wolk` ...) plus een lichte en een automatische variant. Kies er
  per host een in de kolom **Kleur** op **Hosts**; het netwerk blijft grijs.
- **Effecten**: 24 scripts die op de muis reageren, zoals sneeuw, sterren, matrix-regen,
  vuurvliegjes, noorderlicht, een synthwave-raster, vonken, regen met een paraplu rond de
  cursor, vuurwerk, een school vissen, printplaat-sporen, een radar, een cursorspoor,
  kantelende kaarten, de bewegende laag van de variant Wolk en wintersneeuw die op kaarten blijft
  liggen (`eff-*`).

Niet in de standaardset: app-thema's waarvan de kop zegt dat ze nog niet getest zijn, en de
thema's in
[`themes/not-bundled.txt`](https://github.com/jbogaert-labs/lookforge/blob/main/themes/not-bundled.txt)
(pagina's en apps van het eigen netwerk van de auteur). Ze blijven in de repository: upload er
een op **Import** als je hem wil. Een bestaande installatie houdt elk thema dat ze al heeft. Met
`BUNDLED_THEMES=false` start je zonder.

CSS en JS blijven gescheiden: op **Hosts** krijgt een host zijn thema's (vorm en kleuren) en
zijn scripts (netwerk en effecten) los van elkaar, terwijl de regel in de proxy voor elke host
dezelfde blijft. Meer in de [README van de themabibliotheek](https://github.com/jbogaert-labs/lookforge/blob/main/themes/README.nl.md).

## Een thema starten

- **Importeer** bestaande CSS-bestanden, of een pagina via URL of upload, op **Import** en
  **Services**.
- **Services** bewaart van elke app een snapshot van de pagina (HTML en CSS, zonder scripts),
  zodat de editor op de echte opmaak kan previewen.

### Een pagina klonen met je browser

De beste manier om een pagina binnen te halen is **Services › Kloon met je browser**: je legt
ze vast zoals jij ze ziet, aangemeld en na JavaScript, met het menu of de dialoog open die je wil
stijlen. Ook voor apps achter Authentik en apps die alles met JavaScript opbouwen.

1. Sleep de knop **LookForge-kloon** naar je bladwijzerbalk.
2. Open de pagina van de app en klik op de bladwijzer. Rechtsboven verschijnt een paneel.
3. Kies **Opslaan in LookForge**: een venster van het dashboard bewaart de pagina met jouw sessie
   (in de bladwijzer staat geen wachtwoord of API-key). Lukt dat niet (pop-ups geblokkeerd, of
   de app laat geen venster naar een andere site toe), kies dan **Downloaden** en upload het
   `.cssthema.json`-bestand bij **Webpagina uploaden**.

De CSS van de app, de afbeeldingen en de fonts komen mee, zodat de preview er net zo uitziet.
Scripts, wachtwoorden en wat je in velden typte niet. Werkt een bladwijzer niet op een pagina,
plak dan het script (knop **Script kopiëren**) in de console van de browser (F12).

Een pagina via haar URL opgehaald (of door een agent aangeleverd) ziet alleen de HTML van de server: van een
app die haar pagina met JavaScript opbouwt, is dat een lege pagina. Die krijgt de status
**lege pagina**; leg ze dan vast met de bladwijzer.

## Optionele plugins

Optionele plugins voegen AI-voorstellen, versiedetectie na een app-update en een
  contrastcontrole toe.

**Uiterlijk van LookForge** (Beheer › Uiterlijk van LookForge): een eigen accentkleur, één
achtergrondfoto en een logo voor het dashboard en het aanmeldscherm. Tekst op knoppen wordt zwart
of wit zodat ze leesbaar blijft, en links, de focusrand en de rand van de kaart krijgen een versie
van het accent met minstens 4,5:1 contrast in de huidige modus (donker, licht, hoog contrast ...).
Met een foto blijft het paneel 90% dekkend met vervaging en de bovenbalk 82%; een schakelaar
verbergt de foto zonder hem te wissen. Afbeeldingen zijn alleen PNG, JPEG of WebP (gecontroleerd
op de inhoud, nooit SVG): een logo tot 1 MB, een achtergrond tot 5 MB. Elk onderdeel heeft een
eigen knop om terug te gaan; zonder keuze verandert er niets.

**Sneeuw** (Beheer › Sneeuw, experimenteel): per thema valt er sneeuw op elke host die het laadt,
in een periode die elk jaar terugkomt (bijvoorbeeld 12-01 tot 02-29) en in de hoeveelheid die je
kiest. Het staat voor elk thema uit tot je het aanzet. Sneeuw blijft achter de tekst, neemt nooit
een klik, valt niet voor bezoekers die minder beweging vragen en stopt in een verborgen tabblad.
Hosts volgen een wijziging binnen ongeveer een minuut, zonder opnieuw te publiceren. Staat de
plugin uit, dan laadt het wintereffect `eff-winter` nergens, ook niet waar het met de hand bij een
host staat.

Apps veranderen hun opmaak bij een update. **Hosts › Alles controleren** en de versiedetectie
tonen welke thema's een blik nodig hebben.

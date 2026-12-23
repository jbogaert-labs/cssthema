# Effecten

[English](README.md)

JS-effecten voor elke app achter LookForge, in de geest van het netwerk van `algemeen.js`: ze
reageren op de muis (en op een klik of tik). Elk effect is een eigen script, los van de thema's:
de CSS bepaalt de vorm en de kleuren, het script voegt de beweging toe. Het netwerk van
`algemeen.js` blijft; een effect komt erbovenop.

| Script | Effect | Muis | Klik | Past bij |
|---|---|---|---|---|
| `eff-sneeuw` | dwarrelende sneeuw | blaast de vlokken opzij en neemt ze mee | een windstoot | `ijs`, `kerst` |
| `eff-sterren` | sterrenhemel in drie lagen | parallax; rond de muis lichten sterren op tot een sterrenbeeld | een vallende ster | `kosmos`, `noorderlicht` |
| `eff-matrix` | digitale regen van tekens | de regen valt sneller, de koppen lichten wit op | de regen begint daar opnieuw | `matrix`, `amber` |
| `eff-vuurvliegjes` | knipperende vuurvliegjes | ze zwermen rond de cursor | ze stuiven uiteen | `bos` |
| `eff-bubbels` | opstijgende bellen | duwt ze opzij; snel bewegen laat ze knappen | laat de bellen in de buurt ploppen, blaast nieuwe | `oceaan` |
| `eff-bloesem` | sakurablaadjes | wind en een kleine draaikolk | blaast ze in het rond | `sakura` |
| `eff-aurora` | noorderlicht in de bovenste helft | het licht buigt op en wordt helderder | een opflakkering | `nord`, `noorderlicht` |
| `eff-raster` | synthwave-vloer onder een gestreepte zon | het verdwijnpunt volgt; snel bewegen geeft gas | een lichtpuls over de vloer | `synthwave` |
| `eff-hexagon` | een raster van zeshoeken | licht op rond de muis en dooft uit | een golf door het raster | `cyberpunk` |
| `eff-vonken` | opstijgende gloeiende vonken | ze wervelen in de warmte; snel bewegen trekt een vonkenspoor | een vonkenregen | `vulkaan`, `amber` |
| `eff-regen` | schuine regen met spatjes | een onzichtbare paraplu boven de cursor; de muis bepaalt de wind | bliksem (niet op een knop of link) | `storm`, `tokyonight` |
| `eff-zoeklicht` | een zachte lichtvlek achter de pagina | volgt met wat vertraging; zoekt zelf als de muis stilstaat | een flits | `woestijn`, `koffie`, `zonsondergang` |
| `eff-vuurwerk` | vuurpijlen die openspatten in gekleurde vonken | de pijlen mikken op de buurt van de cursor | schiet er een af die daar ontploft (op een knop of link alleen wat vonkjes) | `middernacht`, `kosmos`, `oled` |
| `eff-vissen` | een school visjes | ze schieten weg voor de cursor | strooit voer waar ze op afkomen | `oceaan`, `koraal` |
| `eff-golven` | een zee onderaan het scherm, in vier lagen | het water komt omhoog onder de muis; snel bewegen maakt de zee ruwer | een steentje dat opspat en golven uitstuurt | `oceaan`, `koraal`, `ijs` |
| `eff-circuit` | printplaat-sporen met lichtpulsen | de sporen bij de muis lichten op en sturen pulsen uit | een stoot pulsen vanaf die plek | `printplaat`, `matrix`, `oxocarbon` |
| `eff-radar` | een radarscherm met een draaiende straal en stipjes | de afstandsring volgt de muis; de straal pingt de cursor | een doelwit dat een paar rondes blijft staan | `matrix`, `limoen`, `noorderlicht` |
| `eff-stroming` | deeltjes die een stroming volgen en een zijden spoor nalaten | een draaikolk rond de cursor | blaast de deeltjes uit elkaar | `nightowl`, `amethist`, `poimandres` |
| `eff-mist` | mistbanken die traag voorbijdrijven | de mist trekt open rond de muis en loopt weer dicht; snel bewegen roert erin | blaast een gat | `halloween`, `storm`, `zenburn` |
| `eff-kompas` | een veld naaldjes, als ijzervijlsel rond een magneet | ze wijzen allemaal naar de muis | een schokgolf waarop ze tollen | `cobalt`, `storm`, `flexoki` |
| `eff-spoor` | een komeetstaart achter de aanwijzer | het spoor zelf | een kring met sterretjes | elke variant |
| `eff-kantel` | kaarten kantelen mee met de muis (geen canvas) | de kaart onder de muis draait naar je toe | | elke variant |
| `eff-wolk` | lichtpulsen over de netwerkbol en uit de wolk, met deeltjes die verbinden | deeltjes volgen de muis | | `wolk` |
| `eff-winter` | sneeuw die achter de pagina valt en op kaarten, knoppen en de wolk blijft liggen | veegt de sneeuw weg | | elke donkere variant, `wolk` |

Alle behalve `eff-spoor` en `eff-kantel` tekenen **achter** de pagina, zoals het netwerk.
`eff-spoor` tekent erboven (klikken gaan er gewoon door); `eff-kantel` draait de kaarten zelf.

## In gebruik nemen

1. Dashboard › **Import** › **Uploaden**: de bestanden uit deze map (met **Ja, publiceren** en
   **Nieuwe versie van het bestaande thema**). Elke `.js` wordt een script met dezelfde naam.
2. **Hosts** › een host (of `*`) › scripts: zet er bv. `eff-sneeuw` bij, naast `algemeen`. Meer
   dan één effect per host kan (`eff-aurora` met `eff-sterren`, of elk effect met `eff-spoor` en
   `eff-kantel`).
3. Ctrl+F5 in de app.

De NPM-regel blijft voor elke host dezelfde. Niet op een wachtwoordkluis of een andere app waar
je geheimen intypt (zie *Eén regel voor alle hosts* in [../README.nl.md](../README.nl.md)).

## Kleur

Een effect neemt het accent van de kleurvariant op die host (`alg-var-*` of `eigen-var-*`); op
een grijs thema zonder variant gebruikt het zijn eigen kleuren (witte sneeuw, groene matrix,
roze bloesem ...). Op een lichte variant schakelt het vanzelf naar donkerdere tinten. Zelf
kiezen, in een thema of in de CSS van een host:

```css
:root {
  --eff-kleur: 136, 192, 208;   /* hoofdkleur (r, g, b of #hex) */
  --eff-kleur-2: 255, 255, 255; /* tweede kleur, waar het effect er een gebruikt */
}
```

## Instellingen

Allemaal in CSS, bv. in een variant of een klein eigen thema op die host:

| Variabele | Wat |
|---|---|
| `--eff: none` | alle effecten uit |
| `--eff-<naam>: 0` | één effect uit, bv. `--eff-sneeuw: 0` |
| `--eff-dichtheid`, `--eff-<naam>-dichtheid` | hoeveelheid, 0.1 tot 3 (standaard 1) |
| `--eff-snelheid`, `--eff-<naam>-snelheid` | snelheid, 0.1 tot 3 (standaard 1) |
| `--eff-zicht`, `--eff-<naam>-zicht` | doorzichtigheid van de laag, 0 tot 1 |
| `--eff-kantel` | welke elementen kantelen (selector), standaard kaarten en panelen; `none` zet het uit |
| `--eff-kantel-max` | hoogste kanteling in graden (standaard 5) |

Voorbeeld: op een gsm geen effecten, en elders minder sneeuw:

```css
@media (pointer: coarse) { :root { --eff: none; } }
:root { --eff-sneeuw-dichtheid: 0.6; }
```

## Goed om te weten

- **prefers-reduced-motion**: een stilstaand beeld (of niets bij `eff-spoor` en `eff-kantel`).
- In een iframe draait niets, en een effect pauzeert als het tabblad verborgen is, als de app
  het hele venster bedekt, of als de app zelf een canvas over het venster tekent (een app die
  zelf een netwerk tekent).
- Elk effect kijkt elke twee seconden of zijn CSS veranderde (kleur, aan/uit, hoeveelheid): een
  andere variant werkt zonder herladen.
- Kost ongeveer evenveel als het netwerk van `algemeen.js` (gemeten 15 tot 55 ms script per
  seconde op een venster van 1280×800, zonder GPU); de zwaarste (`eff-aurora` en `eff-mist`)
  tekenen 30 beelden per seconde.
- `eff-kantel` laat grote vlakken met rust en kantelt geen kaart waarin je aan het typen bent.

## Wolk en winter

`eff-wolk` en `eff-winter` zijn met de hand geschreven (het script hieronder laat ze staan) en
hebben eigen instellingen:

- `eff-wolk`: `--eff-wolk: 0` zet het uit, `--wolk-deeltjes: 0` houdt alleen de lichtpulsen.
- `eff-winter`: `--winter` (`auto` volgens de datum, `1` altijd, `0` nooit), `--winter-periode`
  (`"12-01 / 02-29"`, de noordelijke winter; `"06-01 / 08-31"` voor de zuidelijke),
  `--winter-vlakken` (een selector van de vlakken waar sneeuw op blijft liggen, of `none` voor
  alleen vallende sneeuw) en `--eff-winter-dichtheid` (0.1 tot 3). De datum is die van de
  bezoeker.
- De plugin **Sneeuw** (*Beheer › Sneeuw*) voegt `eff-winter` per thema toe, met een eigen periode
  en hoeveelheid, en de plugin uitzetten haalt het van elke host.
- Een installatie die al eigen scripts `eigen-wolk` of `eigen-winter` heeft (van een vroegere
  handgemaakte versie), laadt die niet op dezelfde host als `eff-wolk` of `eff-winter`: kies er
  op *Hosts* één van de twee.

## Een effect maken of aanpassen

De scripts hier zijn gegenereerd: pas `scripts/themes/effecten/<naam>.js` aan (één effect) of
`scripts/themes/effecten/kern.js` (wat alle effecten delen: canvas, muis, lus, kleuren,
stilstaand beeld) en draai `python scripts/themes/effecten.py`; `--check` controleert dat deze map
klopt. Een nieuw `<naam>.js` daar wordt hier `eff-<naam>.js`, en de thematest
(`pnpm e2e:themes`) test elk effect vanzelf.

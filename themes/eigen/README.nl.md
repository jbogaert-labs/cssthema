# Eigen thema's

[English](README.md)

Thema's voor Jonas' eigen applicaties, in de stijl van aiverslag: donker verloop, het netwerk dat
de muis volgt, glazen kaarten en grijze knoppen met gloed, geen scanlijnen. Anders dan de
`alg-*`-thema's staan ze **op zichzelf**: ze hebben `algemeen.css` of `alg-kern` niet nodig.

| Bestand | Wat |
|---|---|
| `eigen-vaultx.css` | Vault-X (React, variabelen op `:root`) |
| `eigen-clusterforge.css` | ClusterForge (Next.js, Tailwind 4) |
| `eigen-media.css` | Mediaplatform (React, tokens in `web/src/tokens.css`; licht, donker en systeem) |
| `eigen-lokale-ai.css` | Lokale AI (`lokaleai/static/app.css`, tien variabelen op `:root`) |
| `eigen-modlab.css` | ModLab (`ui/*.html`, beide generaties variabelen; het oranje wordt het accent) |
| `eigen-pentest.css` | Pentest-interface (Jinja-templates met vaste kleuren; het klantrapport blijft licht) |
| `varianten/eigen-var-*.css` | Kleurvarianten van alle eigen thema's (zie hieronder) |
| `eigen-gloed.js` | JS-overlay: zachte gloed onder de muis op kaarten en knoppen |
| `../algemeen.js` | JS-overlay: het netwerk achter de app, met lijnen naar de muis (altijd grijs) |
| `../effecten/eff-*.js` | Extra JS-effecten die de muis volgen (sneeuw, sterren, matrix ...), zie [effecten/README.nl.md](../effecten/README.nl.md) |

De Homepage heeft geen eigen thema nodig: die heeft de stijl van aiverslag al en neemt zelf een
thema van cssthema over (*Instellingen › Weergave › Thema uit cssthema*, bv.
`https://css.example.com/alg-var-tokyonight.css`). Elke `alg-var-*` werkt daar dus.

Alle eigen thema's zijn gebouwd op de broncode van de app, niet op een draaiende installatie
(alleen met nagemaakte pagina's in beeld getest). Ziet iets er na het inloggen anders uit, pas
dan het blok van die app aan.

## In gebruik nemen

CSS (de thema's) en JS (de scripts) kies je los van elkaar, per host, op de pagina **Hosts** van
het dashboard. In NPM staat bij elke proxy host dezelfde regel; daar verandert niets.

1. Dashboard › **Import** › **Uploaden**: de map `themes/eigen/` (of de losse bestanden, ook uit
   `varianten/`), `themes/algemeen.js` en de effecten die je wil uit `themes/effecten/`, met
   **Ja, publiceren** en **Nieuwe versie van het bestaande thema**.
2. **Hosts** › de host van de app › thema `eigen-<app>` (eventueel met een kleur in de kolom
   **Kleur**), scripts `algemeen` en `eigen-gloed` (en eventueel een `eff-*`):

   | Host (voorbeeld) | Thema | Scripts |
   |---|---|---|
   | `vaultx.example.com` | `eigen-vaultx` | geen (zie hieronder) |
   | `clusterforge.example.com` | `eigen-clusterforge` | `algemeen`, `eigen-gloed` |
   | `media.example.com` | `eigen-media` | `algemeen`, `eigen-gloed` |
   | `lokaleai.example.com` | `eigen-lokale-ai` | `algemeen`, `eigen-gloed` |
   | `modlab.example.com` | `eigen-modlab` | `algemeen`, `eigen-gloed` |
   | `pentest.example.com` | `eigen-pentest` | `algemeen`, `eigen-gloed` |

3. Ctrl+F5 in de app.

- ClusterForge: zet in ClusterForge het donkere thema aan (knop rechtsboven of Instellingen ›
  Donker).
- Vault-X weigert stylesheets van een ander domein (CSP `style-src 'self'`): laad het thema daar
  via `/alg-thema/` zoals bij `alg-vaultx.css`, en zonder scripts: een wachtwoordkluis krijgt
  geen JavaScript van cssthema.
- Pentest: beschouw je de interface als gevoelig, laat de scripts dan weg; het thema werkt
  zonder (dan zonder netwerk en muisgloed).

## Kleurvarianten

Elk eigen thema kleurt met dezelfde `--eigen-*`-tokens. Een variant uit `varianten/` overschrijft
alleen die tokens en laadt als **laatste**, na `eigen-<app>`. Op de pagina *Hosts* kies je hem in
de kolom **Kleur**: bij een host met een `eigen-*`-thema zet die `eigen-var-<naam>`, bij de
andere `alg-var-<naam>`. Het netwerk van `algemeen.js` blijft grijs.

Donker: `nord`, `dracula`, `catppuccin`, `gruvbox`, `oceaan`, `tokyonight`, `solarized`,
`onedark`, `monokai`, `rosepine`, `everforest`, `kanagawa`, `ayu`, `github`, `material`,
`nightowl`, `palenight`, `horizon`, `cobalt`, `zenburn`, `oxocarbon`, `poimandres`, `flexoki`,
`synthwave`, `cyberpunk`, `matrix`, `amber`, `bos`, `zonsondergang`, `sakura`, `vulkaan`,
`amethist`, `ijs`, `oled`, `kosmos`, `noorderlicht`, `kerst`, `woestijn`, `storm`, `koffie`,
`middernacht`, `koraal`, `robijn`, `limoen`, `printplaat`, `halloween`.
Licht: `eigen-var-licht` (wit glas, donkere tekst, zonder netwerk).

Dezelfde paletten bestaan als `alg-var-*` voor het algemene thema. Ze komen uit
`scripts/themes/varianten.py`: voeg daar een palet toe en draai het script; het houdt tekst,
links en knoppen op minstens 4.5:1 contrast en `--check` controleert dat de bestanden kloppen.

## Aanpassen

- Kleuren: de `--eigen-*`-tokens bovenaan elk bestand (zelfde grijzen als `algemeen.css`), of
  een `eigen-var-*` erachter.
- Gloed: `:root { --eigen-gloed: ".card, .btn"; }` kiest de elementen; `none` zet hem uit.
  `--eigen-gloed-kleur` en `--eigen-gloed-maat` regelen kleur en grootte.
- Netwerk uit: `:root { --alg-netwerk: 0; }`. Toch een kleur:
  `:root { --alg-netwerk-kleur: 136, 192, 208; }`.
- Een nieuwe eigen app: kopieer het tokenblok en de achtergrond uit een van de bestanden, zet de
  kleuren van de app (variabelen of klassen) op de tokens, en gebruik geen vaste kleuren: dan
  werken de varianten vanzelf.

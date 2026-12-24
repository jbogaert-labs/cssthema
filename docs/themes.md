# Themes and palettes

## Themes

A theme is a CSS file with a name and a slug, for example `grafana` → `/grafana.css` on the
public CSS domain.

- **Draft and published**: you edit a draft; only **Publish** makes it live. Every publish is a
  new version, with a diff against the previous one and a one-click **rollback**.
- **Live editor**: Monaco with CSS autocomplete and linting, and a preview on a snapshot of the
  real app page (from **Services**) next to it.
- **Color panel** (Ctrl+K › *Color panel*): every color of the theme as a swatch with its hex
  and RGB values, and the `--` variables that hold it. A change shows at once in the editor and
  the preview; **Back to original** undoes all of them, **Save as variant** keeps them in a new
  draft theme and puts this one back. It works on any theme, with or without a palette.
- **Make CSS template** (preview): with a palette linked, the roles in `:root` point to its
  tokens (`var(--ct-bg, …)`), with the color of the page as the fallback.
- **Duplicate, export and import**: per theme, or all themes at once as one file.
- **Lint on publish**: syntax errors, `url()` or `@import` to a host outside the allowlist and
  script tricks (`expression(`, `javascript:`) are refused, with the line number.

## Palettes

A palette is a set of colours as `--ct-*` variables (`--ct-bg`, `--ct-surface`, `--ct-fg`,
`--ct-muted`, `--ct-accent`, …). A theme that uses those variables follows its palette: pick
another palette and every app with that theme changes colour at the same time.

LookForge has built-in palettes (Nord, Dracula, Catppuccin, Gruvbox, Solarized, Tokyo Night,
Terminal) and shows a WCAG contrast check for each. Duplicate a built-in palette to change it,
or import one as JSON.

A changed palette reaches a theme when you publish that theme, and the shared theme set when you
click **Publish to theme set**. A palette is at most 32 KB, all published ones together 256 KB.

Your own apps can use the same `--ct-*` tokens: see [Shared theme set](theme-set.md).

## Hosts: which app gets what

On the **Hosts** page every proxy host has a stack of themes, applied in order: usually a
general house style first, then the theme for that app. Hosts without their own row follow
`*`. The proxy loads `/host/<hostname>.css`, which is that stack in one file, with ETag and
caching.

## Ready-made themes, colors and effects

A new install publishes the standard set from
[`themes/`](https://github.com/jbogaert-labs/lookforge/tree/main/themes) at its first start, so
it can be picked on **Hosts** right away:

- **General theme**: `algemeen.css` and its lighter modules (`alg-kern`, `alg-fw-*`,
  `alg-app-*`) work on almost any app, with the network background of `algemeen.js` that follows
  the mouse.
- **App themes** (`alg-<app>`) for dozens of common self-hosted apps.
- **House style** (`huisstijl`, `hs-*`): **Hosts › House style on all hosts** puts it on your own
  hosts, with a matching theme per recognised app. It is a dry run first.
- **Color variants**: 47 dark palettes (`alg-var-nord`, `alg-var-tokyonight`, `alg-var-matrix`,
  `alg-var-kerst`, `alg-var-wolk` ...) plus a light and an automatic variant. Pick one per host in the **Color**
  column on **Hosts**; the network stays grey.
- **Effects**: 24 scripts that react to the mouse, such as snow, stars, matrix rain, fireflies,
  northern lights, a synthwave grid, sparks, rain with an umbrella around the cursor,
  fireworks, a school of fish, circuit-board traces, a radar, a cursor trail, tilting cards, the
  moving layer of the Cloud variant and winter snow that settles on cards (`eff-*`).

Left out of the standard set: app themes whose header says they are not tested yet, and the
themes listed in
[`themes/not-bundled.txt`](https://github.com/jbogaert-labs/lookforge/blob/main/themes/not-bundled.txt)
(pages and apps of the author's own network). They stay in the repository: upload one on
**Import** when you want it. An existing install keeps every theme it already has. Set
`BUNDLED_THEMES=false` to start without any of them.

CSS and JS stay separate: on **Hosts** a host gets its themes (look and colors) and its scripts
(network and effects) independently, while the rule in the proxy stays the same for every host.
More in the [theme library README](https://github.com/jbogaert-labs/lookforge/blob/main/themes/README.md).

## Getting a theme started

- **Import** existing CSS files, or a page by URL or upload, on **Import** and **Services**.
- **Services** keeps a snapshot of each app's page (HTML and CSS, without scripts), so the
  editor can preview against the real markup.

### Cloning a page with your browser

The best way to bring in a page is **Services › Clone with your browser**: you capture it the way
you see it, signed in and after JavaScript, with the menu or dialog open that you want to style.
This also works for apps behind Authentik and for apps that build everything with JavaScript.

1. Drag the **LookForge clone** button to your bookmarks bar.
2. Open the page of the app and click the bookmark. A panel appears top right.
3. Choose **Save to LookForge**: a window of the dashboard stores the page with your own session
   (the bookmark holds no password or API key). If that does not work (pop-ups blocked, or the
   app does not allow a window to another site), choose **Download** and upload the
   `.cssthema.json` file under **Upload a web page**.

The app's CSS, images and fonts come along, so the preview looks the same. Scripts, passwords and
what you typed into fields do not. If a bookmark does nothing on a page, paste the script
(**Copy script** button) into the browser console (F12).

A page fetched by its URL (or delivered by an agent) only sees the server's HTML: for an app that builds
its page with JavaScript that is an empty page. It gets the status **empty page**; capture it with
the bookmark instead.

## Optional plugins

Optional plugins add AI proposals, version detection after an app update and a contrast check.

**LookForge appearance** (Settings › LookForge appearance): your own accent color, one
background photo and a logo for the dashboard and the sign-in screen. Button text turns black or
white to stay readable, and links, the focus ring and the card border use a version of the accent
with at least 4.5:1 contrast in the current mode (dark, light, high contrast ...). With a photo,
the panel stays 90% opaque with a blur and the top bar 82%; a switch hides the photo without
deleting it. Images are PNG, JPEG or WebP only (checked on their content, never SVG): a logo up
to 1 MB, a background up to 5 MB. Each part has its own reset; without a choice nothing changes.

**Snow** (Settings › Snow, experimental): per theme, snow falls on every host that loads it, in
a period that comes back each year (for example 12-01 to 02-29) and in the amount you choose.
It is off for every theme until you switch it on. Snow stays behind the text, never takes a
click, does not fall for visitors who ask for less motion and stops in a hidden tab. Hosts follow
a change within about a minute, without publishing again. With the plugin off, the winter effect
`eff-winter` loads nowhere, also where it was added to a host by hand.

Apps change their markup when they update. **Hosts › Check all** and the version detection
point out which themes need a look.

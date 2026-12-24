# Reverse proxy

LookForge does not change your apps. Your reverse proxy adds one line to every HTML page it
passes on: a `<link>` to the CSS that LookForge serves for that host. The examples use
Nginx Proxy Manager (NPM); any nginx-based proxy with `sub_filter` works the same way.

## Two addresses

| Address | What it serves | Who opens it |
|---|---|---|
| Dashboard, e.g. `http://192.0.2.20/` | The editor and the admin pages | You, on the LAN |
| Public CSS domain, e.g. `https://css.example.com` | Only published CSS and JS | Every browser that opens one of your apps |

Set the public domain as `PUBLIC_BASE_URL`. That domain never serves the dashboard (it answers
404 there by design). In NPM, create a proxy host for it that points to LookForge.

In the **Advanced** tab of that proxy host, add a short connect timeout:

```nginx
proxy_connect_timeout 2s;
```

Every app page waits for its stylesheet before it shows anything. Without this line, a browser
waits up to a minute (the nginx default) for each page while LookForge is stopped or
restarting; with it, the page shows without the theme after two seconds.

## The rule for every host

Open **Hosts › Rule for NPM** in the dashboard and copy the block. It is the same for every
proxy host, because it reads the host name of each request (`$host`), checks it and
uses the checked copy `$ct_host`:

- it asks the app for an uncompressed page, only for HTML navigations, so `sub_filter` can
  find `</head>`;
- it inserts `<link rel="stylesheet" href="https://css.example.com/host/$ct_host.css">` before
  `</head>`.

Paste it in the **Advanced** tab of a proxy host and save. Which themes a host gets is decided
on the **Hosts** page, not in NPM: change the stack there and the browser picks it up on the
next load. Hosts without their own row follow the `*` row.

## Many hosts at once

`scripts/npm/regel.py` puts the rule in the Advanced tab of all your proxy hosts through the
NPM API: first as a dry run with a diff per host, then for real with `--toepassen`. It keeps
everything else in Advanced, makes a backup first and restores a host when nginx rejects the
new config. Read [scripts/npm/README.md](https://github.com/jbogaert-labs/lookforge/blob/main/scripts/npm/README.md)
before using it.

## Check

**Hosts › Check all** opens every host like a browser does and reports per host whether the
rule is in the page and whether the app's Content-Security-Policy allows the CSS domain.

## Things to know

- **Content-Security-Policy**: an app with a strict `style-src` blocks the CSS domain. Allow it
  in that app (or in the header your proxy sets), or leave the host out.
- **Sensitive apps** (password managers, identity providers): give them CSS only, no scripts.
- **Shadow DOM**: apps that draw inside Shadow DOM can only be styled through their own CSS
  variables. See [Themes](themes.md).

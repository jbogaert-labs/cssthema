# FAQ

**Does my app need to be changed?**
No. The reverse proxy adds one `<link>` (and optionally a script) to the page.

**Which reverse proxies work?**
Anything that can rewrite the response body, such as nginx with `sub_filter`. Nginx Proxy
Manager is documented best: paste the line from the **Hosts** page in the *Advanced* tab.

**My apps load slowly while LookForge is stopped. What now?**
Add `proxy_connect_timeout 2s;` to the *Advanced* tab of the proxy host of the CSS domain. Pages
then show without the theme after two seconds instead of waiting up to a minute. See
[Reverse proxy](reverse-proxy.md#two-addresses).

**An app looks broken after its update. What now?**
Open **Hosts › Check all**: it says per host what is wrong. Switch the host to the general theme
only, or fix the app theme in the editor.

**I lost my password.**
Another admin can give you a one-time password on **Users › Change password** (your MFA stays),
or reset your MFA there if you lost your phone. On the server: Debian
`cssthema-account reset <email>`, Docker `docker compose exec api cssthema-account reset <email>`.
You then get a temporary password and set up MFA again.

**How do I add a user?**
On **Users › New user**, or on the server with
`docker compose exec api cssthema-account new <email> --role viewer`. See
[More users](install.md#more-users).

**Can I add a language?**
Yes. Copy `frontend/src/locales/en` to a folder with the new language code and translate the
files. For this site, add a `<page>.<code>.md` next to every page in `docs/`. See
[docs/ops/languages.md](https://github.com/jbogaert-labs/lookforge/blob/main/docs/ops/languages.md).

**Where do I report a security issue?**
Privately, as described in
[SECURITY.md](https://github.com/jbogaert-labs/lookforge/blob/main/SECURITY.md).

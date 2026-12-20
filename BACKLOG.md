# Backlog

What is still to be done in cssthema. Each item is one pull request with green CI and a test list
of at most five steps.

Since 20 December 2026 this repository (jbogaert-labs/cssthema) is the source for all
development. The earlier rounds (B, R2–R17, SSO S1–S7, plugins P1, version detection V1–V7,
Z1–Z7) are all done; their history, with pull request numbers up to #374, stays in the former
private development repository, which is now an archive. New items get pull request numbers of
this repository.

Legend: ✅ done (merged) · 🔨 in progress · ⏳ not started

## Working rules

- **Plugins first**: every new feature is a plugin that can be switched on and off, brings its
  own dependencies, and leaves nothing in the core when it is off.
- **SSO is an addition**: Authentik/OIDC never replaces local sign-in (password + MFA), never
  creates a second account for an existing e-mail address, and is only linked explicitly in the
  user's own settings.
- **Public in English**: changelog, release notes, README and docs are written in English (docs
  also in Dutch as `.nl.md`). The app itself stays fully bilingual, English and Dutch.
- **No internal data**: no secrets, internal IP addresses or private host names; the Lekscan
  workflow checks every pull request.

## Open items

| # | Item | Kind | Status | PR |
|---|---|---|---|---|
| Z1b | Contrast check per app, part 2: show the result of the contrast check (text below 4.5:1 with the host's theme stack) on *Hosts* and in the theme drift check. Part 1 (the *Contrast* button in the editor preview, plugin `contrastcheck`) is done. | quality | ⏳ | |
| Z6 | Respect an app's own light/dark choice (Zabbix Blue/Dark, Grafana light): test every app theme in both. | quality | ⏳ | |
| V3b | Version detection: a per-theme setting "Publish automatically after an app update" (off by default, so the proposal stays a draft). Check first whether it already exists. | feature | ⏳ | |
| M1 | Translate the remaining Dutch code comments and CI step names to English, so the whole public repository reads in English. | docs | ⏳ | |

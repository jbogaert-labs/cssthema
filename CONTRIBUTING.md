# Contributing

Thanks for helping! A few rules keep LookForge easy to run and to review.

- **One change per pull request**, with a short test list (at most five steps) in the
  description. The PR template shows the headings.
- **New features are plugins**: they can be switched off in *Admin › Plugins*, and nothing of
  them runs in the core when they are off (`backend/src/cssthema/plugins/__init__.py`,
  [docs/ops/plugins.md](docs/ops/plugins.md)).
- **No hard-coded texts** in the dashboard: add keys to `frontend/src/locales/en/*.json` and the
  other languages ([docs/ops/languages.md](docs/ops/languages.md)).
- **No secrets, own domains or internal IP addresses** in code, tests or docs: use `example.com`
  and `192.0.2.x`. A test checks this.
- Run `make lint typecheck test` (and `make openapi` when the API changes) before you push.
- **Migrations keep the previous release working**: nodes of a cluster are updated one by one on
  the same database. Add columns and tables first; remove, rename or re-encode data one release
  later, when no code reads the old form any more.
- Note user-visible changes under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md).

Security problems: see [SECURITY.md](SECURITY.md).

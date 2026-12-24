# Updating

**Admin › About & updates** shows the running version, new releases with their release notes,
and how this installation is updated. Releases follow [semantic versioning](https://semver.org);
the changes are in the
[changelog](https://github.com/jbogaert-labs/lookforge/blob/main/CHANGELOG.md).


![About & updates](assets/screenshots/about-updates.png)

## Debian: one click

Pick the release, enter your password and MFA code, and click **Update to …**. LookForge then:

1. makes a backup of the database and configuration;
2. installs the release;
3. checks that the new version is healthy;
4. rolls back automatically (code and data) if that check fails.

An update stops before it changes anything when the release tag points to another commit than
before, or is not part of `main`.

Tick *Dry run* to only check whether an update would work. By hand:
`git -C /opt/cssthema fetch --tags && git -C /opt/cssthema checkout --detach <tag> && bash /opt/cssthema/deploy/debian/install.sh`.

## Docker

Run the install script again: it moves `CSSTHEMA_VERSION` in `.env` to the newest release, takes
`compose.yaml` from that same release and starts it. Your other settings stay. *Admin › About &
updates* shows the exact command for your installation.

By hand: change `CSSTHEMA_VERSION`, download `compose.yaml` of that release into the folder with
`.env` (`/opt/cssthema`), and start it. Without the new `compose.yaml` you miss changes to the
services, such as new settings or a hardened container:

```bash
cd /opt/cssthema
# Replace v1.2.3 with the release you set in CSSTHEMA_VERSION.
curl -fsSL -o compose.yaml https://raw.githubusercontent.com/jbogaert-labs/lookforge/v1.2.3/compose.yaml
docker compose pull && docker compose up -d
```

A version you set in `.env` yourself stays: a release tag such as `v1.2.3`
(`1.2.3` works too; `v1.2` or `1.2` follows the patch releases of that version).
Database migrations run automatically when the api starts.

The images have a signed statement of where they were built. To check one with the
[GitHub CLI](https://cli.github.com):

```bash
gh attestation verify oci://ghcr.io/jbogaert-labs/cssthema-api:v1.2.3 --repo jbogaert-labs/lookforge
```

Images up to v0.15.0 were built while the repository was called `cssthema`: check those with
`--repo jbogaert-labs/cssthema`.

## ClusterForge

Do not update from LookForge itself. In ClusterForge (its screens are in Dutch): **Clusters ›
cssthema › Specificatie › Wijzigen…**, set **LookForge version** to the release tag or commit
shown on **About & updates**, then **Plan bekijken › Toepassen**. ClusterForge updates the nodes one by one, each with a backup first.

While nodes run different releases, both use the database that the first node migrated. That
works between a release and the one right after it, so do not skip releases with a node-by-node
update, and finish the update on all nodes the same day. Every node needs the same
`ENCRYPTION_KEY` and `SECRET_KEY`. A node that restarts before its own update logs
`database_newer_than_code` and starts normally. Release 0.14 and older cannot do that yet: such a
node keeps running, but after a restart it only starts again once it is updated.


## Crash log and reporting a bug

**Admin › About & updates › Crash log** keeps the errors of the api and the worker (in
`STORAGE_DIR/crashlog/`, at most 512 kB per process), with passwords, tokens and keys masked.
Nothing is sent anywhere. Turn it off with **Keep errors**, download it with **Export**, and use
**Report a bug on GitHub**: the bug form opens with your version filled in; drag the exported file
into its *Logs* box. **Clear** removes the kept errors.

"""De installatiescripts kiezen een vaste release (docs/install.sh, deploy/debian/install.sh)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(
    BASH is None or not Path("/proc/meminfo").exists(), reason="needs bash on Linux"
)

CURL = """#!/bin/bash
echo "$*" >>"$LOG"
case "$*" in
    *releases/latest*) printf 'https://example.com/releases/tag/%s' "$NEWEST" ;;
    *cssthema-backup.sh*)
        while [ $# -gt 0 ]; do [ "$1" = -o ] && echo "$BACKUP" >"$2"; shift; done ;;
    *) while [ $# -gt 0 ]; do [ "$1" = -o ] && echo "services: {}" >"$2"; shift; done ;;
esac
"""
BACKUP = """#!/bin/bash
echo "backup $* $(cat "${0%/*}/compose.yaml")" >>"$LOG"
echo "backup version ${CSSTHEMA_VERSION:-none}" >>"$LOG"
exit ${BACKUP_CODE:-0}
"""
DOCKER = """#!/bin/bash
echo "docker $*" >>"$LOG"
case "$*" in
    *"cssthema-account list"*) [ -n "${ACCOUNTS:-}" ] && echo "$ACCOUNTS" ;;
    "compose version --short") echo 2.30.0 ;;
    "compose ps "*) echo "${RUNNING:-}" ;;
    info*DockerRootDir*) echo / ;;
esac
"""


def _stub(folder: Path, name: str, text: str) -> None:
    path = folder / name
    path.write_text(text)
    path.chmod(0o755)


@pytest.fixture
def stubs(tmp_path: Path) -> Path:
    folder = tmp_path / "bin"
    folder.mkdir()
    _stub(folder, "id", "#!/bin/bash\necho 0\n")
    for name in ("chown", "apt-get"):
        _stub(folder, name, "#!/bin/bash\n")
    return folder


class Docker:
    def __init__(self, tmp: Path, stubs: Path) -> None:
        _stub(stubs, "curl", CURL)
        _stub(stubs, "docker", DOCKER)
        self.stubs, self.dir, self.log = stubs, tmp / "cssthema", tmp / "curl.log"

    def run(self, newest: str, ok: bool = True, **env: str) -> str:
        """Draait het script; geeft CSSTHEMA_VERSION uit .env terug."""
        self.log.write_text("")
        done = subprocess.run(  # noqa: S603
            [str(BASH), str(ROOT / "docs/install.sh")],
            env={
                "PATH": f"{self.stubs}:{os.environ['PATH']}",
                "LOG": str(self.log),
                "NEWEST": newest,
                "BACKUP": BACKUP,
                "CSSTHEMA_DIR": str(self.dir),
                "SKIP_CHECKS": "1",
                "NONINTERACTIVE": "1",
                **env,
            },
            capture_output=True,
            text=True,
            check=False,
        )
        assert (done.returncode == 0) is ok, done.stdout + done.stderr
        lines = (self.dir / ".env").read_text().splitlines()
        [version] = [x for x in lines if x.startswith("CSSTHEMA_VERSION=")]
        return version.removeprefix("CSSTHEMA_VERSION=")

    def compose_from(self) -> str:
        [line] = [x for x in self.log.read_text().splitlines() if "compose.yaml" in x]
        return line.split("/lookforge/")[1].split("/compose.yaml")[0]


@pytest.fixture
def docker(tmp_path: Path, stubs: Path) -> Docker:
    return Docker(tmp_path, stubs)


def test_docker_installs_and_updates_to_the_newest_release(docker: Docker) -> None:
    assert docker.run("v1.2.3") == "v1.2.3"
    assert docker.compose_from() == "v1.2.3"
    env = docker.dir / ".env"
    secrets = env.read_text().replace("v1.2.3", "")
    assert docker.run("v1.3.0") == "v1.3.0"
    assert docker.compose_from() == "v1.3.0"
    assert env.read_text().replace("v1.3.0", "") == secrets


def test_docker_keeps_a_version_you_chose(docker: Docker) -> None:
    docker.run("v1.2.3")
    env = docker.dir / ".env"
    env.write_text(env.read_text().replace("=v1.2.3", "=1.1.0"))
    assert docker.run("v1.3.0") == "1.1.0"
    assert docker.compose_from() == "v1.1.0"
    assert docker.run("v1.3.0", CSSTHEMA_VERSION="v1.2.9") == "v1.2.9"


def test_docker_moves_latest_to_a_fixed_release(docker: Docker) -> None:
    docker.run("v1.2.3", CSSTHEMA_VERSION="latest")
    assert docker.compose_from() == "v1.2.3"
    assert docker.run("v1.3.0") == "v1.3.0"


def test_docker_creates_an_admin_whenever_no_local_account_exists(docker: Docker) -> None:
    from cssthema.account_cli import listing

    [none] = listing([], [])
    docker.run("v1.2.3", ACCOUNTS=none)
    assert "cssthema-account nieuw admin@cssthema" in docker.log.read_text()
    # A second run (for example after a first attempt that failed after writing .env) still
    # creates one when there is none, and leaves an existing account alone.
    docker.run("v1.2.3", ACCOUNTS=none)
    assert "cssthema-account nieuw" in docker.log.read_text()
    docker.run("v1.2.3", ACCOUNTS="admin@cssthema  admin  active")
    assert "cssthema-account nieuw" not in docker.log.read_text()


def test_docker_makes_a_backup_before_an_update(docker: Docker) -> None:
    docker.run("v1.0.0", RUNNING="abc")
    assert "backup create" not in docker.log.read_text()  # nothing to back up yet
    (docker.dir / "compose.yaml").write_text("old\n")
    docker.run("v1.0.9", RUNNING="abc", CSSTHEMA_VERSION="v1.1.0")
    log = docker.log.read_text()
    # With the images that are here, not those of the new version (not downloaded yet).
    assert "backup version none" in log
    # With the compose.yaml from before the update, and before anything else changes.
    assert log.index("backup create before-update old") < log.index("docker compose pull")
    # A failed backup stops the update; SKIP_BACKUP=1 goes on without one.
    (docker.dir / "compose.yaml").write_text("old\n")
    assert docker.run("v1.2.0", ok=False, RUNNING="abc", BACKUP_CODE="1") == "v1.1.0"
    assert (docker.dir / "compose.yaml").read_text() == "old\n"
    assert docker.run("v1.2.0", RUNNING="abc", BACKUP_CODE="1", SKIP_BACKUP="1") == "v1.2.0"


# --- Debian zonder Docker: de bootstrap van `curl … | bash` ------------------------------------


class Debian:
    def __init__(self, tmp: Path, stubs: Path) -> None:
        self.stubs, self.dir, self.origin = stubs, tmp / "opt", tmp / "origin"
        self.origin.mkdir()
        self.git("init", "-q", "-b", "main")
        script = self.origin / "deploy/debian/install.sh"
        script.parent.mkdir(parents=True)
        script.write_text("echo installed\n")

    def git(self, *args: str, cwd: Path | None = None) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        return subprocess.run(  # noqa: S603
            [str(shutil.which("git")), *identity, *args],
            cwd=cwd or self.origin,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit(self, tag: str = "") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", tag or "work")
        if tag:
            self.git("tag", "-f", tag)
        return self.git("rev-parse", "HEAD")

    def run(self, **env: str) -> subprocess.CompletedProcess[str]:
        script = (ROOT / "deploy/debian/install.sh").read_text()
        return subprocess.run(  # noqa: S603
            [str(BASH)],
            input=script,
            env={
                "PATH": f"{self.stubs}:{os.environ['PATH']}",
                "HOME": str(self.stubs),
                "CSSTHEMA_DIR": str(self.dir),
                "CSSTHEMA_REPO": str(self.origin),
                **env,
            },
            cwd=self.stubs,
            capture_output=True,
            text=True,
            check=False,
        )

    def head(self) -> str:
        return self.git("rev-parse", "HEAD", cwd=self.dir)


@pytest.fixture
def debian(tmp_path: Path, stubs: Path) -> Debian:
    return Debian(tmp_path, stubs)


def test_debian_installs_the_newest_release_and_not_main(debian: Debian) -> None:
    debian.commit("v0.9.0")
    release = debian.commit("v0.10.0")
    debian.commit("v0.11.0-rc.1")
    debian.commit()
    done = debian.run()
    assert done.returncode == 0 and "installed" in done.stdout, done.stderr
    assert debian.head() == release
    newer = debian.commit("v0.11.0")
    assert debian.run().returncode == 0
    assert debian.head() == newer


def test_debian_refuses_a_release_that_changed_afterwards(debian: Debian) -> None:
    first = debian.commit("v1.0.0")
    assert debian.run().returncode == 0
    debian.commit("v1.0.0")
    done = debian.run()
    assert done.returncode == 1 and "changed after it was published" in done.stderr
    assert debian.head() == first


def test_debian_never_goes_back(debian: Debian) -> None:
    debian.commit("v1.0.0")
    ahead = debian.commit()
    assert debian.run(CSSTHEMA_BRANCH="main").returncode == 0
    assert debian.head() == ahead
    done = debian.run()
    assert done.returncode == 1 and "CSSTHEMA_BRANCH=main" in done.stderr
    assert debian.head() == ahead
    assert debian.run(CSSTHEMA_VERSION="v9.9.9").returncode == 1

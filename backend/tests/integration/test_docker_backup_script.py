"""deploy/docker/cssthema-backup.sh, met een `docker` die de commando's hier uitvoert."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine

from cssthema.services import storage
from tests.integration.database import alembic

SCRIPT = Path(__file__).resolve().parents[3] / "deploy/docker/cssthema-backup.sh"
TOOLS = ("bash", "pg_dump", "pg_restore", "psql", "tar")
pytestmark = pytest.mark.skipif(
    any(shutil.which(tool) is None for tool in TOOLS), reason="needs the PostgreSQL client"
)
# Everything after `sh -c` or `-c` runs here; /data/storage is a folder of the test.
DOCKER = """#!/bin/bash
echo "$*" >>"$LOG"
case "$*" in
    "compose ps"*) echo "$RUNNING" ;;
    "compose exec -T postgres sh -c "*) exec sh -c "${!#}" ;;
    "compose run "*" api -c "*)
        command=${!#}
        exec bash -c "${command//\\/data\\/storage/$STORAGE}"
        ;;
esac
"""
# In the container pg_restore and the server have the same version. The pg_restore here can be
# newer than the server of the tests, and then sets something PostgreSQL 16 does not know.
PG_RESTORE = f"""#!/bin/bash
set -o pipefail
"{shutil.which("pg_restore")}" "$@" | sed '/^SET transaction_timeout = 0;$/d'
"""


class Backup:
    def __init__(self, tmp: Path, url: URL) -> None:
        self.url, self.dir, self.storage = url, tmp / "cssthema", tmp / "storage"
        self.log = tmp / "docker.log"
        self.css, self.running = self.dir / "css-files", "abc"
        for folder in (self.css, self.storage / "assets", tmp / "bin"):
            folder.mkdir(parents=True)
        shutil.copy(SCRIPT, self.dir)
        self.write_env("v1.0.0")
        (self.dir / "compose.yaml").write_text("services: {}\n")
        for name, script in (("docker", DOCKER), ("pg_restore", PG_RESTORE)):
            stub = tmp / "bin" / name
            stub.write_text(script)
            stub.chmod(0o755)
        self.path = f"{tmp / 'bin'}:{os.environ['PATH']}"

    def write_env(self, version: str, key: str = "a") -> None:
        lines = (f"CSSTHEMA_VERSION={version}", f"SECRET_KEY={key}", "ENCRYPTION_KEY=b")
        (self.dir / ".env").write_text("\n".join(lines) + "\n")

    def run(self, *args: str, ok: bool = True) -> str:
        done = subprocess.run(  # noqa: S603
            ["bash", str(self.dir / SCRIPT.name), *args],  # noqa: S607
            env={
                "PATH": self.path,
                "LOG": str(self.log),
                "RUNNING": self.running,
                "STORAGE": str(self.storage),
                "PGHOST": self.url.host or "localhost",
                "PGPORT": str(self.url.port or 5432),
                "PGPASSWORD": self.url.password or "",
                "POSTGRES_USER": self.url.username or "",
                "POSTGRES_DB": self.url.database or "",
            },
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert (done.returncode == 0) is ok, done.stdout + done.stderr
        return done.stderr + done.stdout

    def make(self, label: str = "manual") -> Path:
        return self.dir / self.run("create", label).splitlines()[-1]

    async def sql(self, statement: str, **values: object) -> object:
        engine = create_async_engine(self.url)
        try:
            async with engine.begin() as conn:
                result = await conn.execute(text(statement), values)
                return result.scalar() if result.returns_rows else None
        finally:
            await engine.dispose()

    async def add_asset(self, data: bytes) -> Path:
        sha = hashlib.sha256(data).digest()
        path = storage.asset_path(self.storage, sha)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        await self.sql(
            "INSERT INTO assets (id, storage_key, content_type, size_bytes, sha256)"
            " VALUES (gen_random_uuid(), :key, 'text/plain', :size, :sha)",
            key=str(path.relative_to(self.storage)),
            size=len(data),
            sha=sha,
        )
        return path


@pytest.fixture
async def backup(tmp_path: Path, database: URL) -> Backup:
    done = alembic(database, "upgrade", "head")
    assert done.returncode == 0, done.stderr
    return Backup(tmp_path, database)


async def test_backup_verify_and_restore(backup: Backup) -> None:
    (backup.css / "eigen.css").write_text("a{}")
    asset = await backup.add_asset(b"een")
    (backup.storage / "crashlog").mkdir()
    (backup.storage / "crashlog/api.log").write_text("fout")
    folder = backup.make()
    assert not list(backup.storage.glob(".backup-*"))
    assert sorted(path.name for path in folder.iterdir()) == [
        ".env",
        "compose.yaml",
        "counts",
        "css-files.tar.gz",
        "database.dump",
        "migration",
        "storage.tar.gz",
    ]
    assert "The backup is usable" in backup.run("verify")
    assert "v1.0.0" in backup.run("list")

    await backup.sql("DELETE FROM assets")
    await backup.sql("CREATE TABLE later (id int)")
    asset.unlink()
    (backup.css / "eigen.css").write_text("anders")
    (backup.css / "later.css").write_text("c{}")
    backup.write_env("v2.0.0", key="other")
    output = backup.run("restore", folder.name, "-y")
    assert "Restored and started" in output
    assert "made with version v1.0.0" in output and "SECRET_KEY in the backup differs" in output
    assert await backup.sql("SELECT count(*) FROM assets") == 1
    assert await backup.sql("SELECT to_regclass('public.later')") is None
    assert asset.read_bytes() == b"een"
    assert sorted(path.name for path in backup.storage.iterdir()) == ["assets", "crashlog"]
    assert [path.name for path in backup.css.iterdir()] == ["eigen.css"]
    assert (backup.css / "eigen.css").read_text() == "a{}"
    calls = backup.log.read_text()
    assert calls.index("stop api worker") < calls.index("up -d --wait")


async def test_damage_is_noticed_and_changes_nothing(backup: Backup) -> None:
    await backup.add_asset(b"een")
    folder = backup.make()
    dump = folder / "database.dump"
    whole = dump.read_bytes()
    await backup.add_asset(b"twee")
    dump.write_bytes(whole[: len(whole) // 3])
    backup.run("verify", str(folder), ok=False)
    output = backup.run("restore", str(folder), "-y", ok=False)
    assert "the database and the files are unchanged" in output
    assert await backup.sql("SELECT count(*) FROM assets") == 2
    # No second copy of the files stays behind.
    assert [path.name for path in backup.storage.iterdir()] == ["assets"]
    assert not list(backup.css.iterdir())
    dump.write_bytes(whole)
    counts = folder / "counts"
    counts.write_text(counts.read_text().replace("assets 1", "assets 2"))
    assert "expected: assets 2" in backup.run("verify", str(folder), ok=False)


async def test_stops_without_the_database_and_keeps_kinds_apart(backup: Backup) -> None:
    backup.running = ""
    assert "the database is not running" in backup.run("create", ok=False)
    backup.running = "abc"
    for kind, count in (("auto", 15), ("before-update", 15)):
        for number in range(count):
            (backup.dir / f"backups/2025{number:04}-000000-{kind}").mkdir(parents=True)
    newest = backup.make("before-update")
    names = sorted(path.name for path in (backup.dir / "backups").iterdir())
    assert sum(name.endswith("-auto") for name in names) == 14
    assert sum(name.endswith("-before-update") for name in names) == 14
    assert newest.name in names and "20250000-000000-auto" not in names

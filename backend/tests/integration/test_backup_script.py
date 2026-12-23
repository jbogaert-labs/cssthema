"""deploy/debian/cssthema-backup.sh tegen een echte PostgreSQL die niet die van localhost is."""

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
from tests.integration.database import alembic, dsn

SCRIPT = Path(__file__).resolve().parents[3] / "deploy/debian/cssthema-backup.sh"
TOOLS = ("bash", "pg_dump", "pg_restore", "psql", "tar", "git")
pytestmark = pytest.mark.skipif(
    any(shutil.which(tool) is None for tool in TOOLS), reason="needs the PostgreSQL client"
)


class Backup:
    def __init__(self, tmp: Path, url: URL) -> None:
        self.url, self.data, self.backups = url, tmp / "data", tmp / "backups"
        # Not below the data folder: the script has to follow the settings.
        self.css, self.storage = tmp / "elsewhere/css", tmp / "elsewhere/storage"
        for folder in (self.data, self.css, self.storage / "assets", tmp / "bin"):
            folder.mkdir(parents=True)
        for name, output in (("id", "echo 0"), ("systemctl", ""), ("chown", "")):
            stub = tmp / "bin" / name
            stub.write_text(f"#!/bin/bash\n{output}\n")
            stub.chmod(0o755)
        self.env_file = tmp / "cssthema.env"
        self.settings: dict[str, str] = {
            # A second (never tried) server: with only localhost:5432 the script would use the
            # administrator of the local PostgreSQL.
            "DATABASE_URL": self._dsn(),
            "CSS_FILES_DIR": str(self.css),
            "STORAGE_DIR": str(self.storage),
            "BACKUP_DIR": str(self.backups),
            "REDIS_URL": "redis://127.0.0.1:1/0",
            "SECRET_KEY": "x",
        }
        self.path = f"{tmp / 'bin'}:{os.environ['PATH']}"

    def _dsn(self) -> str:
        host, port = self.url.host or "localhost", self.url.port or 5432
        return dsn(self.url).replace(f"@{host}:{port}", f"@{host}:{port},db.example.com:{port}")

    def run(self, *args: str, ok: bool = True) -> str:
        lines = (f"{key}='{value}'" for key, value in self.settings.items())
        self.env_file.write_text("\n".join(lines) + "\n")
        done = subprocess.run(  # noqa: S603
            ["bash", str(SCRIPT), *args],  # noqa: S607
            env={
                "PATH": self.path,
                "CSSTHEMA_ENV_FILE": str(self.env_file),
                "CSSTHEMA_DATA_DIR": str(self.data),
                "CSSTHEMA_APP_DIR": str(SCRIPT.parents[2]),
            },
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert (done.returncode == 0) is ok, done.stdout + done.stderr
        return done.stderr + done.stdout

    def make(self, label: str = "handmatig") -> Path:
        return Path(self.run("maak", label).splitlines()[-1])

    async def sql(self, statement: str, **values: object) -> object:
        engine = create_async_engine(self.url)
        try:
            async with engine.begin() as conn:
                result = await conn.execute(text(statement), values)
                return result.scalar() if result.returns_rows else None
        finally:
            await engine.dispose()

    async def add_asset(self, data: bytes) -> Path:
        path = storage.asset_path(self.storage, hashlib.sha256(data).digest())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        await self.sql(
            "INSERT INTO assets (id, storage_key, content_type, size_bytes, sha256)"
            " VALUES (gen_random_uuid(), :key, 'text/plain', :size, :sha)",
            key=str(path.relative_to(self.storage)),
            size=len(data),
            sha=hashlib.sha256(data).digest(),
        )
        return path


def restorable(dump: Path, *args: str) -> bool:
    command = ["pg_restore", *args, str(dump)]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0  # noqa: S603


@pytest.fixture
async def backup(tmp_path: Path, database: URL) -> Backup:
    done = alembic(database, "upgrade", "head")
    assert done.returncode == 0, done.stderr
    return Backup(tmp_path, database)


async def test_backup_verify_and_restore(backup: Backup) -> None:
    (backup.css / "eigen.css").write_text("a{}")
    (backup.css / ".archief").mkdir()
    (backup.css / ".archief/oud.css").write_text("b{}")
    asset = await backup.add_asset(b"een")
    (backup.storage / "crashlog").mkdir()
    (backup.storage / "crashlog/api.log").write_text("fout")
    folder = backup.make()
    assert "assets 1" in (folder / "tellingen").read_text().splitlines()
    assert (backup.data / "laatste-backup").exists()
    assert not list(backup.storage.glob(".backup-*"))
    assert "The backup is usable" in backup.run("controleren", str(folder))

    # Everything changes, and a restore brings it back.
    await backup.sql("DELETE FROM assets")
    await backup.sql("CREATE TABLE later (id int)")
    asset.unlink()
    (backup.css / "eigen.css").write_text("anders")
    (backup.css / "later.css").write_text("c{}")
    output = backup.run("terugzetten", str(folder), "-y")
    assert "Restored and started" in output or "Data restored" in output
    assert await backup.sql("SELECT count(*) FROM assets") == 1
    assert await backup.sql("SELECT to_regclass('public.later')") is None
    assert asset.read_bytes() == b"een"
    assert (backup.storage / "crashlog/api.log").read_text() == "fout"
    assert sorted(path.name for path in backup.css.iterdir()) == [".archief", "eigen.css"]
    assert (backup.css / "eigen.css").read_text() == "a{}"
    assert (backup.css / ".archief/oud.css").read_text() == "b{}"
    # The api can migrate and use the restored database.
    assert alembic(backup.url, "upgrade", "head").returncode == 0
    assert alembic(backup.url, "check").returncode == 0


async def test_restore_on_a_server_older_than_the_client(backup: Backup) -> None:
    # pg_restore 17 and newer set transaction_timeout, which PostgreSQL 16 does not know. Here
    # pg_restore does the same, whatever version is installed.
    stub = Path(backup.path.split(":")[0]) / "pg_restore"
    stub.write_text(
        "#!/bin/bash\nset -o pipefail\n"
        f'"{shutil.which("pg_restore")}" "$@" | sed "/^SET transaction_timeout = 0;$/d;'
        's/^SET lock_timeout = 0;$/&\\nSET transaction_timeout = 0;/"\n'
    )
    stub.chmod(0o755)
    await backup.add_asset(b"een")
    folder = backup.make()
    assert "The backup is usable" in backup.run("controleren", str(folder))
    await backup.sql("DELETE FROM assets")
    backup.run("terugzetten", str(folder), "-y")
    assert await backup.sql("SELECT count(*) FROM assets") == 1


async def test_restore_of_another_version_points_to_releases_not_main(backup: Backup) -> None:
    folder = backup.make()
    (folder / "revisie").write_text("0010\n")
    commit = (folder / "commit").read_text().strip()
    output = backup.run("terugzetten", str(folder), "-y")
    assert "Data restored, not started" in output
    assert f"checkout --detach {commit}" in output
    # The install command picks the newest release; main can hold code that is not released.
    assert "deploy/debian/install.sh | CSSTHEMA_DIR=" in output
    assert "switch main" not in output and " pull" not in output


async def test_a_failed_restore_changes_nothing(backup: Backup) -> None:
    await backup.add_asset(b"een")
    (backup.css / "eigen.css").write_text("a{}")
    folder = backup.make()
    dump = folder / "database.dump"
    whole = dump.read_bytes()
    await backup.add_asset(b"twee")
    # A readable table of contents, but the data stops halfway.
    for size in range(0, len(whole), 1000):
        dump.write_bytes(whole[:size])
        if restorable(dump, "-l"):
            break
    assert not restorable(dump, "-f", "-")
    output = backup.run("terugzetten", str(folder), "-y", ok=False)
    assert "the database and the files are unchanged" in output
    dump.write_bytes(whole)
    (folder / "css-files.tar.gz").write_bytes(b"geen archief")
    backup.run("terugzetten", str(folder), "-y", ok=False)
    assert await backup.sql("SELECT count(*) FROM assets") == 2
    assert (backup.css / "eigen.css").read_text() == "a{}"
    assert not list(backup.css.glob(".backup-*"))


async def test_verify_notices_missing_rows_and_files(backup: Backup) -> None:
    await backup.add_asset(b"een")
    folder = backup.make()
    counts = folder / "tellingen"
    counts.write_text(counts.read_text().replace("assets 1", "assets 2"))
    assert "expected: assets 2" in backup.run("controleren", str(folder), ok=False)
    # A file that disappeared before the backup is only a note, one the backup missed an error.
    gone = await backup.add_asset(b"twee")
    gone.unlink()
    folder = backup.make()
    assert "note: 1 files" in backup.run("controleren", str(folder))
    gone.parent.mkdir(exist_ok=True)
    gone.write_bytes(b"twee")
    assert "1 files" in backup.run("controleren", str(folder), ok=False)


async def test_backup_stops_without_its_folders_or_database(backup: Backup) -> None:
    backup.settings["STORAGE_DIR"] = str(backup.data / "niet-gekoppeld")
    assert "does not exist" in backup.run("maak", ok=False)
    backup.settings["STORAGE_DIR"] = str(backup.storage)
    backup.settings["DATABASE_URL"] = "postgresql+asyncpg://a:b@127.0.0.1:1/x"
    assert "could not connect" in backup.run("maak", ok=False)
    assert not [path for path in backup.backups.iterdir() if path.name[0] != "."]


async def test_nightly_backups_are_kept_apart(backup: Backup) -> None:
    backup.settings["BACKUP_KEEP"] = "2"
    backup.backups.mkdir()
    for name in ("20250101-000000-auto", "20250102-000000-auto", "20250103-000000-auto"):
        (backup.backups / name).mkdir()
    for day in range(1, 5):
        (backup.backups / f"2025020{day}-000000-voor-update").mkdir()
    newest = backup.make("voor-update")
    assert sorted(path.name for path in backup.backups.iterdir()) == [
        "20250102-000000-auto",
        "20250103-000000-auto",
        "20250204-000000-voor-update",
        newest.name,
    ]

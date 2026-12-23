"""A self-update request that nobody picks up does not block a new one for hours."""

from datetime import UTC, datetime, timedelta

from cssthema.services import over


def _ago(minutes: int) -> datetime:
    return datetime.now(UTC) - timedelta(minutes=minutes)


def test_a_request_blocks_only_briefly() -> None:
    assert over._busy(over.UpdateStatus(state="aangevraagd", requested_at=_ago(1)))
    assert not over._busy(over.UpdateStatus(state="aangevraagd", requested_at=_ago(15)))


def test_a_running_update_blocks_for_its_whole_timeout() -> None:
    assert over._busy(over.UpdateStatus(state="bezig", started_at=_ago(90)))
    assert not over._busy(over.UpdateStatus(state="bezig", started_at=_ago(140)))


def test_finished_updates_never_block() -> None:
    assert not over._busy(over.UpdateStatus(state="gelukt", started_at=_ago(1)))

"""Worker jobs travel through Redis as JSON, never as pickle."""

import pickle

import pytest

from cssthema.worker import WorkerSettings


def test_jobs_are_json() -> None:
    raw = WorkerSettings.job_serializer(
        {"t": 1, "f": "ping", "a": [], "k": {}, "r": ValueError("x")}
    )
    assert raw.startswith(b"{")
    assert WorkerSettings.job_deserializer(raw)["r"] == "ValueError('x')"


def test_a_pickled_job_is_refused() -> None:
    with pytest.raises(ValueError):
        WorkerSettings.job_deserializer(pickle.dumps({"f": "ping"}))

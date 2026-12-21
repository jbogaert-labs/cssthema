"""Veilige standaarden: login aan tenzij bewust uit, en geen bekende SECRET_KEY (CT-06)."""

import pytest
from fastapi.testclient import TestClient

from cssthema.config import Settings
from cssthema.main import create_app


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_login_is_on_by_default() -> None:
    assert _settings(secret_key="x" * 64).login_required


@pytest.mark.parametrize("secret", ["", "change-me", "verander-mij", "CHANGEME", " secret "])
def test_known_placeholder_secrets_are_refused(secret: str) -> None:
    problem = _settings(secret_key=secret).serving_problem()
    assert problem is not None and "SECRET_KEY" in problem
    # Ook zonder login: in productie beschermt de sleutel de geheimen in de database.
    assert _settings(secret_key=secret, auth_mode="geen").serving_problem() is not None


def test_own_secret_and_test_or_open_development_are_fine() -> None:
    assert _settings(secret_key="a" * 64).serving_problem() is None
    assert _settings(environment="test").serving_problem() is None
    assert _settings(environment="development", auth_mode="geen").serving_problem() is None
    assert _settings(environment="development").serving_problem() is not None


def test_api_refuses_to_start_with_the_default_secret() -> None:
    app = create_app(_settings(environment="production"))
    with pytest.raises(RuntimeError, match="SECRET_KEY"), TestClient(app):
        pass

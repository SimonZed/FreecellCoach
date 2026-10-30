"""Fixtures partagées des tests FreeCell Coach."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

os.environ.setdefault("FREECELL_DATA_DIR", str(Path(tempfile.gettempdir()) / "freecell-coach-tests"))
os.environ.setdefault("FREECELL_POOL_ENABLED", "0")

import pytest

from db.repository import Database
from solver.fcsolve import available as fcsolve_available
from workers.deal_pool import DealPool


@pytest.fixture(autouse=True)
def isolated_appdata(monkeypatch, tmp_path):
    """Empêche les tests d'écrire dans le vrai dossier ``%APPDATA%``.

    Les tests de migration et de sauvegarde doivent toujours travailler dans
    des dossiers temporaires, même s'ils utilisent les valeurs par défaut.
    """
    appdata = tmp_path / "appdata"
    appdata.mkdir()
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setenv("XDG_DATA_HOME", str(appdata))


@pytest.fixture(scope="session")
def database_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("fc-db") / "freecell.db"


@pytest.fixture(scope="session")
def prepared_deal(database_path: Path) -> dict:
    if not fcsolve_available():
        pytest.skip("fc-solve est requis pour les tests d'intégration avec une donne complète.")
    database = Database(database_path)
    database.init_schema()
    pool = DealPool(database)
    row, reason = pool.get_ms_deal(2)
    assert row is not None, reason
    return row


@pytest.fixture()
def app(database_path: Path, prepared_deal: dict):
    from app import create_app

    application = create_app(start_pool=False, db_path=database_path)
    application.testing = True
    yield application
    application.extensions["freecell_service"].shutdown()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(scope="session")
def deal_2():
    from engine.deals import Deal

    return Deal.from_ms(2)

"""Tests du mode bureau : serveur en thread, chemins et base seed."""

from __future__ import annotations

import json
import os
import socket
import time
import uuid
from urllib.error import URLError
from urllib.request import urlopen

import pytest

import config
import desktop
from app import create_app
from db.repository import Database
from desktop import (
    DesktopRuntime,
    FlaskServerThread,
    SingleInstance,
    ensure_seed_database,
    runtime_paths,
    shutdown_application,
)


def _get_json(url: str, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=1.0) as response:
                return json.loads(response.read().decode("utf-8"))
        except (OSError, URLError) as exc:
            last_error = exc
            time.sleep(0.05)
    raise AssertionError(f"Serveur injoignable : {last_error}")


def test_flask_server_starts_on_free_port_and_stops(tmp_path) -> None:
    application = create_app(start_pool=False, db_path=tmp_path / "desktop.db")
    with pytest.raises(ValueError):
        FlaskServerThread(application, host="0.0.0.0")
    server = FlaskServerThread(application)
    try:
        assert server.base_url.startswith("http://127.0.0.1:")
        assert server.port > 0
        assert server.is_running is False
        server.start()
        assert server.is_running is True
        payload = _get_json(server.base_url + "/api/health")
        assert payload["ok"] is True
        assert payload["db"].endswith("desktop.db")
        port = server.port
    finally:
        server.stop()
        shutdown_application(application)

    assert server.is_running is False
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.5)


def test_desktop_runtime_stops_server_service_and_pool(tmp_path, monkeypatch) -> None:
    application = create_app(start_pool=False, db_path=tmp_path / "desktop.db")
    server = FlaskServerThread(application)
    server.start()
    pool = application.extensions["freecell_pool"]
    service = application.extensions["freecell_service"]
    calls: list[str] = []
    monkeypatch.setattr(service, "shutdown", lambda: calls.append("service"))
    monkeypatch.setattr(pool, "stop", lambda: calls.append("pool"))
    runtime = DesktopRuntime(
        application=application,
        server=server,
        paths=runtime_paths(tmp_path / "user-data"),
    )
    runtime.stop()
    assert calls == ["service", "pool"]
    assert server.is_running is False
    # Le service mocké n'a pas arrêté son executor réel.
    service.executor.shutdown(wait=False, cancel_futures=True)


@pytest.mark.skipif(os.name != "nt", reason="Chemins %APPDATA% spécifiques à Windows")
def test_appdata_paths(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    paths = runtime_paths()
    assert paths.data_dir == tmp_path / "FreeCellCoach"
    assert paths.db_path == tmp_path / "FreeCellCoach" / "freecell.db"
    assert paths.log_path == tmp_path / "FreeCellCoach" / "freecell_coach.log"
    assert paths.webview_dir == tmp_path / "FreeCellCoach" / "webview"


def test_seed_database_is_copied_once(tmp_path) -> None:
    seed = tmp_path / "seed" / "freecell.db"
    seed.parent.mkdir()
    seed.write_bytes(b"seed-database")
    target = tmp_path / "user" / "freecell.db"
    assert ensure_seed_database(seed, target) is True
    assert target.read_bytes() == b"seed-database"
    target.write_bytes(b"user-database")
    assert ensure_seed_database(seed, target) is False
    assert target.read_bytes() == b"user-database"


def test_missing_seed_does_not_create_database(tmp_path) -> None:
    target = tmp_path / "user" / "freecell.db"
    assert ensure_seed_database(tmp_path / "absent.db", target) is False
    assert target.exists() is False


def test_working_database_is_copied_from_seed(tmp_path) -> None:
    seed = tmp_path / "seed.db"
    seed.write_bytes(b"seed-content")
    target = tmp_path / "work" / "freecell.db"
    assert config.ensure_working_database(target, seed) is True
    assert target.read_bytes() == b"seed-content"
    target.write_bytes(b"working-content")
    assert config.ensure_working_database(target, seed) is False
    assert target.read_bytes() == b"working-content"


def test_create_app_merges_seed_deals(tmp_path) -> None:
    seed_path = tmp_path / "seed.db"
    seed = Database(seed_path)
    seed.init_schema()
    with seed.connect() as connection:
        connection.execute(
            "INSERT INTO deals (deal_key, source, number, level, initial_state, in_pool) "
            "VALUES ('ms:42', 'ms', 42, 1, 'seed-state', 1)"
        )

    target_path = tmp_path / "user.db"
    application = create_app(
        start_pool=False,
        db_path=target_path,
        seed_path=seed_path,
    )
    try:
        database = application.extensions["freecell_db"]
        with database.connect() as connection:
            assert connection.execute(
                "SELECT initial_state FROM deals WHERE deal_key='ms:42'"
            ).fetchone()["initial_state"] == "seed-state"
    finally:
        application.extensions["freecell_service"].shutdown()


def test_webview2_message_contains_microsoft_link() -> None:
    assert desktop.WEBVIEW2_DOWNLOAD_URL in desktop.webview2_missing_message()


@pytest.mark.skipif(os.name != "nt", reason="Mutex nommé spécifique à Windows")
def test_single_instance_mutex() -> None:
    name = f"FreeCellCoach.Test.{uuid.uuid4()}"
    first = SingleInstance(name)
    second = SingleInstance(name)
    try:
        assert first.acquire() is True
        assert second.acquire() is False
        first.release()
        third = SingleInstance(name)
        try:
            assert third.acquire() is True
        finally:
            third.release()
    finally:
        first.release()


def test_main_falls_back_to_browser_without_webview2(tmp_path, monkeypatch) -> None:
    calls: list[str] = []

    class FakeInstance:
        def acquire(self) -> bool:
            return True

        def release(self) -> None:
            calls.append("release")

    class FakeRuntime:
        @classmethod
        def create(cls, **kwargs):
            calls.append("create")
            return cls()

        def stop(self) -> None:
            calls.append("stop")

    monkeypatch.setattr(desktop, "SingleInstance", FakeInstance)
    monkeypatch.setattr(desktop, "webview2_available", lambda: False)
    monkeypatch.setattr(
        desktop, "show_webview2_missing_message", lambda: calls.append("message")
    )
    monkeypatch.setattr(desktop, "DesktopRuntime", FakeRuntime)
    monkeypatch.setattr(
        desktop,
        "run_browser_fallback",
        lambda runtime, open_browser=True: calls.append("browser") or 0,
    )

    assert desktop.main(["--data-dir", str(tmp_path)]) == 0
    assert calls == ["message", "create", "browser", "stop", "release"]

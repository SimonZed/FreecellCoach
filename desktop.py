"""Mode bureau de FreeCell Coach.

Le serveur Flask tourne dans un thread sur ``127.0.0.1`` et un port libre ;
la fenêtre native est fournie par pywebview. Ce module reste importable sans
pywebview : les tests peuvent manipuler le serveur et les chemins sans ouvrir
de fenêtre.
"""

from __future__ import annotations

import argparse
import ctypes
import logging
import os
import shutil
import sys
import threading
import time
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

APP_DIR_NAME = "FreeCellCoach"
WINDOW_TITLE = "FreeCell Coach"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 800
WINDOW_MIN_SIZE = (1024, 700)
WEBVIEW2_DOWNLOAD_URL = (
    "https://developer.microsoft.com/microsoft-edge/webview2/"
)
MUTEX_NAME = "FreeCellCoach.SingleInstance.v1"
_WEBVIEW2_CLIENT_KEYS = (
    "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",  # runtime Evergreen
    "{2CD8A007-E189-409D-A2C8-9AF4EF3C72AA}",  # beta
    "{0D50BFEC-CD6A-4F9A-964C-C7416E3ACB10}",  # developer
    "{65C35B14-6C1D-4122-AC46-7148CC9D6497}",  # canary
)
_ERROR_ALREADY_EXISTS = 183
_IDYES = 6

logger = logging.getLogger("freecell_coach.desktop")


@dataclass(frozen=True)
class RuntimePaths:
    """Chemins utilisés par le mode bureau.

    ``data_dir`` est le dossier utilisateur complet (``%APPDATA%\\FreeCellCoach``
    sur Windows). La base et les journaux y sont écrits ; les ressources
    statiques restent dans le paquet de l'application.
    """

    data_dir: Path
    db_path: Path
    log_path: Path
    webview_dir: Path
    seed_db: Path
    icon: Path | None


def resource_root() -> Path:
    """Racine des ressources, y compris dans un exécutable PyInstaller."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


def default_appdata_root() -> Path:
    """Dossier utilisateur de l'application.

    Windows : ``%APPDATA%\\FreeCellCoach``. Les autres systèmes utilisent
    ``XDG_DATA_HOME/FreeCellCoach`` ou ``~/.local/share/FreeCellCoach``.
    """
    if os.name == "nt":
        base = os.environ.get("APPDATA")
        if not base:
            base = str(Path.home() / "AppData" / "Roaming")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base).expanduser().resolve() / APP_DIR_NAME


def runtime_paths(data_root: Path | str | None = None) -> RuntimePaths:
    """Calcule les chemins du mode bureau sans créer de dossier."""
    root = Path(data_root).expanduser().resolve() if data_root else default_appdata_root()
    icon = resource_root() / "assets" / "freecell_coach.ico"
    return RuntimePaths(
        data_dir=root,
        db_path=root / "freecell.db",
        log_path=root / "freecell_coach.log",
        webview_dir=root / "webview",
        seed_db=resource_root() / "data" / "seed" / "freecell_seed.db",
        icon=icon if icon.is_file() else None,
    )


def ensure_seed_database(seed: Path | str, target: Path | str) -> bool:
    """Copie la base seed vers le dossier utilisateur si elle est absente.

    Une base existante, même vide, est laissée intacte : l'utilisateur peut
    avoir commencé une progression. Retourne ``True`` si une copie a eu lieu.
    """
    seed_path = Path(seed)
    target_path = Path(target)
    if target_path.exists():
        return False
    if seed_path.resolve() == target_path.resolve():
        return False
    if not seed_path.is_file():
        logger.warning("Base seed introuvable : %s", seed_path)
        return False
    target_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = target_path.with_name(target_path.name + ".tmp")
    try:
        shutil.copy2(seed_path, temporary)
        os.replace(temporary, target_path)
    finally:
        if temporary.exists():
            temporary.unlink(missing_ok=True)
    logger.info("Base seed copiée vers %s", target_path)
    return True


def prepare_runtime(data_root: Path | str | None = None) -> RuntimePaths:
    """Prépare les dossiers utilisateur et exporte les variables de config.

    Cette fonction doit être appelée avant l'import de :mod:`config` : le
    module lit ``FREECELL_DATA_DIR``, ``FREECELL_DB_PATH`` et
    ``FREECELL_LOG_PATH`` à son chargement.
    """
    paths = runtime_paths(data_root)
    paths.data_dir.mkdir(parents=True, exist_ok=True)
    paths.webview_dir.mkdir(parents=True, exist_ok=True)
    ensure_seed_database(paths.seed_db, paths.db_path)
    os.environ["FREECELL_DATA_DIR"] = str(paths.data_dir)
    os.environ["FREECELL_DB_PATH"] = str(paths.db_path)
    os.environ["FREECELL_LOG_PATH"] = str(paths.log_path)
    os.environ.setdefault("FREECELL_HOST", "127.0.0.1")
    return paths


def _load_create_app() -> Callable[..., Any]:
    """Importe la fabrique Flask sans déclencher l'application globale."""
    os.environ["FREECELL_SKIP_GLOBAL_APP"] = "1"
    from app import create_app

    return create_app


class FlaskServerThread:
    """Serveur Werkzeug lié à ``127.0.0.1`` dans un thread démon.

    ``port=0`` laisse le système choisir un port libre. Le port réellement
    attribué est disponible via :attr:`port` après construction.
    """

    def __init__(self, application: Any, *, host: str = "127.0.0.1", port: int = 0) -> None:
        if host != "127.0.0.1":
            raise ValueError("Le mode bureau écoute uniquement sur 127.0.0.1.")
        from werkzeug.serving import make_server

        self.application = application
        self._server = make_server(host, port, application, threaded=True)
        self._thread: threading.Thread | None = None
        self._stopped = False

    @property
    def host(self) -> str:
        return "127.0.0.1"

    @property
    def port(self) -> int:
        return int(self._server.server_port)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.is_running:
            return
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="freecell-flask",
            daemon=True,
        )
        self._thread.start()
        logger.info("Serveur Flask démarré sur %s", self.base_url)

    def stop(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        if self._thread is not None and self._thread.is_alive():
            self._server.shutdown()
            self._thread.join(timeout=5)
        self._server.server_close()
        self._thread = None
        logger.info("Serveur Flask arrêté.")

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout=timeout)


def shutdown_application(application: Any) -> None:
    """Arrête le service de jeu et le travailleur de fond, sans lever."""
    service = application.extensions.get("freecell_service")
    if service is not None:
        try:
            service.shutdown()
        except Exception:  # pragma: no cover - arrêt best-effort
            logger.exception("Erreur à l'arrêt du service")
    pool = application.extensions.get("freecell_pool")
    if pool is not None:
        try:
            pool.stop()
        except Exception:  # pragma: no cover - arrêt best-effort
            logger.exception("Erreur à l'arrêt du travailleur de donnes")


@dataclass
class DesktopRuntime:
    """Application Flask + serveur en thread + chemins utilisateur."""

    application: Any
    server: FlaskServerThread
    paths: RuntimePaths
    _stopped: bool = False
    _stop_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def create(
        cls,
        *,
        data_root: Path | str | None = None,
        start_pool: bool = True,
        create_app_fn: Callable[..., Any] | None = None,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> "DesktopRuntime":
        paths = prepare_runtime(data_root)
        create_app = create_app_fn or _load_create_app()
        if create_app_fn is None:
            application = create_app(start_pool=start_pool, seed_path=paths.seed_db)
        else:
            application = create_app(start_pool=start_pool)
        try:
            server = FlaskServerThread(application, host=host, port=port)
            server.start()
        except Exception:
            shutdown_application(application)
            raise
        return cls(application=application, server=server, paths=paths)

    @property
    def url(self) -> str:
        return self.server.base_url

    def stop(self) -> None:
        with self._stop_lock:
            if self._stopped:
                return
            self._stopped = True
        try:
            self.server.stop()
        finally:
            shutdown_application(self.application)


def webview2_available() -> bool:
    """Détecte le runtime WebView2 sur Windows.

    Sur les autres systèmes, pywebview utilise GTK/Qt/CEF : on ne bloque pas.
    """
    if os.name != "nt":
        return True

    try:
        import winreg

        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for prefix in ("", "WOW6432Node\\"):
                for key in _WEBVIEW2_CLIENT_KEYS:
                    path = rf"SOFTWARE\{prefix}Microsoft\EdgeUpdate\Clients\{key}"
                    try:
                        with winreg.OpenKey(hive, path) as handle:
                            version, _ = winreg.QueryValueEx(handle, "pv")
                    except OSError:
                        continue
                    if version and str(version) != "0":
                        return True
    except Exception:  # pragma: no cover - registre indisponible
        logger.exception("Lecture du registre WebView2 impossible")

    candidates = []
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(variable)
        if root:
            candidates.append(
                Path(root) / "Microsoft" / "EdgeWebView" / "Application" / "msedgewebview2.exe"
            )
    return any(candidate.is_file() for candidate in candidates)


def webview2_missing_message() -> str:
    return (
        "Microsoft Edge WebView2 est nécessaire pour afficher FreeCell Coach "
        "dans une fenêtre.\n\n"
        "Téléchargez le runtime gratuitement :\n"
        f"{WEBVIEW2_DOWNLOAD_URL}\n\n"
        "L'application va s'ouvrir dans votre navigateur par défaut. "
        "Après l'installation de WebView2, relancez FreeCell Coach pour "
        "retrouver la fenêtre native."
    )


def _windows_message_box(message: str, flags: int) -> int:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.MessageBoxW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_uint,
    ]
    user32.MessageBoxW.restype = ctypes.c_int
    return int(user32.MessageBoxW(None, message, WINDOW_TITLE, flags))


def show_webview2_missing_message() -> None:
    """Affiche un message clair, avec le lien Microsoft, puis continue."""
    message = webview2_missing_message()
    if os.name == "nt":
        try:
            result = _windows_message_box(
                message,
                0x00000004 | 0x00000030,  # MB_YESNO | MB_ICONWARNING
            )
            if result == _IDYES:
                webbrowser.open(WEBVIEW2_DOWNLOAD_URL)
            return
        except Exception:  # pragma: no cover - repli console
            logger.exception("Message WebView2 impossible")
    print(message)


def activate_existing_window(title: str = WINDOW_TITLE, timeout: float = 3.0) -> bool:
    """Restaure et met au premier plan la fenêtre déjà ouverte (Windows)."""
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.FindWindowW.restype = ctypes.c_void_p
        user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        user32.IsIconic.argtypes = [ctypes.c_void_p]
        user32.IsIconic.restype = ctypes.c_bool
        user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        user32.BringWindowToTop.argtypes = [ctypes.c_void_p]
        user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
        user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        user32.EnumWindows.argtypes = [enum_proc, ctypes.c_void_p]

        def find_window() -> int | None:
            found: list[int] = []

            def callback(handle: int, _lparam: int) -> bool:
                length = user32.GetWindowTextLengthW(handle)
                if length:
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(handle, buffer, length + 1)
                    if title.lower() in buffer.value.lower():
                        found.append(handle)
                        return False
                return True

            user32.EnumWindows(enum_proc(callback), 0)
            return found[0] if found else None

        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            handle = user32.FindWindowW(None, title) or find_window()
            if handle:
                if user32.IsIconic(handle):
                    user32.ShowWindow(handle, 9)  # SW_RESTORE
                user32.ShowWindow(handle, 5)  # SW_SHOW
                user32.BringWindowToTop(handle)
                user32.SetForegroundWindow(handle)
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.15)
    except Exception:  # pragma: no cover - API Windows indisponible
        logger.exception("Activation de la fenêtre existante impossible")
        return False


class SingleInstance:
    """Verrou mono-instance : mutex nommé Windows, verrou de fichier ailleurs."""

    def __init__(self, name: str = MUTEX_NAME, *, lock_path: Path | str | None = None) -> None:
        self.name = name
        self.lock_path = Path(lock_path) if lock_path else default_appdata_root() / ".instance.lock"
        self._handle: Any = None
        self._lock_file: Any = None

    def acquire(self) -> bool:
        if os.name == "nt":
            return self._acquire_windows()
        return self._acquire_posix()

    def _acquire_windows(self) -> bool:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel32.CreateMutexW(None, False, self.name)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def _acquire_posix(self) -> bool:
        import fcntl

        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        handle = self.lock_path.open("a+")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self._lock_file = handle
        return True

    def release(self) -> None:
        if self._handle is not None:
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
                kernel32.CloseHandle(self._handle)
            except Exception:  # pragma: no cover
                pass
            self._handle = None
        if self._lock_file is not None:
            try:
                import fcntl

                fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            except Exception:  # pragma: no cover
                pass
            self._lock_file.close()
            self._lock_file = None


def open_window(runtime: DesktopRuntime) -> int:
    """Ouvre la fenêtre pywebview et bloque jusqu'à sa fermeture."""
    import webview

    window = webview.create_window(
        WINDOW_TITLE,
        runtime.url,
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        resizable=True,
        min_size=WINDOW_MIN_SIZE,
        background_color="#0b3d2e",
        text_select=True,
    )

    def on_loaded() -> None:
        try:
            window.set_title(WINDOW_TITLE)
        except Exception:  # pragma: no cover - dépend du moteur graphique
            logger.exception("Titre de fenêtre non modifiable")

    def on_closed() -> None:
        runtime.stop()

    window.events.loaded += on_loaded
    window.events.closed += on_closed
    webview.start(
        icon=str(runtime.paths.icon) if runtime.paths.icon else None,
        debug=False,
        private_mode=False,
        storage_path=str(runtime.paths.webview_dir),
    )
    return 0


def _run_browser_control_window(url: str) -> None:
    """Petite fenêtre de contrôle quand WebView2 est absent.

    Elle permet de rouvrir l'onglet et surtout de quitter proprement le
    serveur, y compris depuis l'exécutable sans console.
    """
    import tkinter as tk

    root = tk.Tk()
    root.title(f"{WINDOW_TITLE} — navigateur")
    root.geometry("480x190")
    root.resizable(False, False)
    root.protocol("WM_DELETE_WINDOW", root.destroy)

    message = tk.Label(
        root,
        text=(
            "FreeCell Coach est ouvert dans votre navigateur par défaut.\n"
            "Fermez cette fenêtre pour arrêter le serveur local."
        ),
        justify="left",
        anchor="w",
        wraplength=440,
    )
    message.pack(fill="x", padx=16, pady=(16, 8))

    buttons = tk.Frame(root)
    buttons.pack(fill="x", padx=16, pady=8)
    tk.Button(buttons, text="Ouvrir dans le navigateur", command=lambda: webbrowser.open(url)).pack(
        side="left"
    )
    tk.Button(buttons, text="Quitter", command=root.destroy).pack(side="right")
    root.mainloop()


def run_browser_fallback(runtime: DesktopRuntime, *, open_browser: bool = True) -> int:
    """Ouvre l'application dans le navigateur et maintient le serveur actif."""
    if open_browser:
        webbrowser.open(runtime.url)
    logger.info("Mode navigateur : %s", runtime.url)
    try:
        try:
            _run_browser_control_window(runtime.url)
        except Exception:  # pragma: no cover - Tkinter indisponible
            logger.exception("Fenêtre de contrôle navigateur indisponible")
            while runtime.server.is_running:
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        runtime.stop()
    return 0


def _show_startup_error(error: Exception) -> None:
    message = f"Impossible de démarrer FreeCell Coach :\n\n{error}"
    logger.exception("Échec du démarrage : %s", error)
    if os.name == "nt":
        try:
            _windows_message_box(message, 0x10)  # MB_ICONERROR
            return
        except Exception:  # pragma: no cover
            pass
    print(message)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FreeCell Coach en fenêtre native.")
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Ouvrir directement dans le navigateur par défaut.",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Dossier de données (défaut : %%APPDATA%%\\FreeCellCoach).",
    )
    args = parser.parse_args(argv)

    instance = SingleInstance()
    if not instance.acquire():
        if not activate_existing_window():
            logger.info("Une autre instance est déjà ouverte.")
        return 0

    runtime: DesktopRuntime | None = None
    try:
        if not args.browser and not webview2_available():
            show_webview2_missing_message()
            args.browser = True
        runtime = DesktopRuntime.create(data_root=args.data_dir)
        if args.browser:
            return run_browser_fallback(runtime)
        return open_window(runtime)
    except KeyboardInterrupt:
        return 0
    except Exception as exc:  # pragma: no cover - dépend de l'environnement graphique
        _show_startup_error(exc)
        return 1
    finally:
        if runtime is not None:
            runtime.stop()
        instance.release()


if __name__ == "__main__":
    raise SystemExit(main())

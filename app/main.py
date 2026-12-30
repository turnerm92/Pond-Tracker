from __future__ import annotations

import os

from nicegui import app, ui

from app.config import APP_HOST, APP_PORT, MEDIA_KOI_DIR
from app.db import init_db

# Import page modules so their @ui.page routes register with NiceGUI
from app.pages import dashboard, help as help_page, koi, maintenance, trends, water_test  # noqa: F401


def configure_app() -> None:
    """Initialize SQLite schema and mount static local media directory."""
    init_db()
    MEDIA_KOI_DIR.mkdir(parents=True, exist_ok=True)
    app.add_static_files("/media/koi", str(MEDIA_KOI_DIR))


def main() -> None:
    configure_app()
    storage_secret = os.getenv("POND_STORAGE_SECRET", "koi-pond-tracker-local-only")
    ui.run(
        host=APP_HOST,
        port=APP_PORT,
        title="Koi Pond Tracker",
        favicon="🐟",
        reload=False,
        show=False,
        storage_secret=storage_secret,
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()

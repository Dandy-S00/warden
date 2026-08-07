"""
Entry point: `python -m warden` or the installed `warden` console script.
"""
import logging
import sys
from pathlib import Path


def _data_dir() -> Path:
    """~/.local/share/warden, created on first run."""
    home = Path.home()
    data_dir = home / ".local" / "share" / "warden"
    (data_dir / "plugins").mkdir(parents=True, exist_ok=True)
    return data_dir


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Import here (not at module top) so `--help`-style failures or missing
    # GTK bindings don't blow up before logging is configured.
    from .ui.app import WardenApp

    app = WardenApp(data_dir=_data_dir())
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())

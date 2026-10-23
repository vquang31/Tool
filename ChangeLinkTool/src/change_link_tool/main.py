from __future__ import annotations

import logging
import sys

from change_link_tool.settings import configure_logging


def main() -> int:
    """Start the desktop application without coupling the core to Qt."""
    configure_logging()
    try:
        from PySide6.QtWidgets import QApplication

        from change_link_tool.ui.main_window import MainWindow
    except ImportError:
        logging.getLogger(__name__).exception("PySide6 is required to start the desktop UI")
        return 2

    app = QApplication(sys.argv)
    window = MainWindow()
    if "--smoke-test" in sys.argv:
        from change_link_tool.ui.batch_window import BatchWindow

        batch_window = BatchWindow(window)
        app.processEvents()
        batch_window.close()
        window.close()
        return 0
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())

"""
Organix - Main Application Entrypoint
"""

from __future__ import annotations

import sys
from organix.ui.app import run_app


def main():
    try:
        run_app()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()

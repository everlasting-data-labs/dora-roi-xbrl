"""Module execution entrypoint (`python -m dora_roi_xbrl`)."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())

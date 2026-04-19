from __future__ import annotations

import time

import requests

HEAVY_IMPORT_DELAY_SECONDS = 0.2

# Keep the import alive so Python does not optimize it away.
REQUESTS_VERSION = requests.__version__
time.sleep(HEAVY_IMPORT_DELAY_SECONDS)

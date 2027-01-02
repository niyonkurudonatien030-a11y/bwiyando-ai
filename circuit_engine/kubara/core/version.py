"""Single source of truth for the release version, read by the API, the UI and the report."""
from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_FALLBACK = "0.17.0"


def version() -> str:
    """Read ``package.json`` so the JS client, the Python API and the docs cannot disagree.

    v0.5 shipped with README saying 0.3.0, package.json saying 0.5.0 and the API saying 0.5.0;
    the version drift is why a single reader now exists and a test asserts the agreement.
    """
    try:
        with open(os.path.join(ROOT, "package.json"), encoding="utf-8") as handle:
            match = re.search(r'"version"\s*:\s*"([^"]+)"', handle.read())
        if match:
            return match.group(1)
    except OSError:
        pass
    return _FALLBACK


def engine_id() -> str:
    return f"kubara-native/{version()}"

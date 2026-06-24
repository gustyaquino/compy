from __future__ import annotations

import hashlib
import logging
import os
from datetime import datetime

log = logging.getLogger(__name__)


def get_file_info(file_path: str, encoding: str = "utf-8") -> dict:
    """Read a file and return its status, sha256 hash (12 chars), size, modified time, and lines."""
    if not os.path.exists(file_path):
        return {"status": "MISSING", "hash": None, "size": None, "modified": None, "lines": None}
    try:
        stat = os.stat(file_path)
        size = stat.st_size
        modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")

        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(4096), b""):
                sha256.update(block)
        file_hash = sha256.hexdigest()[:12]

        with open(file_path, "r", encoding=encoding, errors="replace") as f:
            lines = f.readlines()

        return {"status": "OK", "hash": file_hash, "size": size, "modified": modified, "lines": lines}
    except Exception as exc:
        log.warning("Could not read %s: %s", file_path, exc)
        return {"status": "UNREADABLE", "hash": None, "size": None, "modified": None, "lines": None}

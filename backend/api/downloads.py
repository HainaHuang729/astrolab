"""Shared attachment filename encoding for browser and native downloads."""

import re
from urllib.parse import quote


def attachment_headers(filename: str) -> dict[str, str]:
    filename = re.sub(r"[\\/\x00-\x1f\x7f]", "_", filename)
    fallback = re.sub(r'[^\x20-\x7e]|"', "_", filename)
    disposition = f'attachment; filename="{fallback}"'
    if fallback != filename:
        disposition += f"; filename*=UTF-8''{quote(filename, safe='')}"
    return {"Content-Disposition": disposition}

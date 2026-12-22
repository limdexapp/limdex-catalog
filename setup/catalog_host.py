"""Windows native host for non-secret Catalog exports."""
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
import time
from uuid import uuid4

NAME = "app.limdex.catalog.export"
LIMIT = 1024 * 1024
FILTER = re.compile(r"rcf_(?:native_btn_filter-button-[\w-]{1,80}|native_txt_filter-[\w-]{1,64}|"
                    r"premium_(?:min|max)|custom_[a-z_-]{1,40}_(?:min|max)|deleted_items|drop_enabled|drop_cfg)", re.ASCII)


def catalog_dir():
    return Path(os.environ["LOCALAPPDATA"]) / "Limdex" / "Catalog"


def read_json(path):
    with path.open("rb") as source:
        raw = source.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Catalog file is too large")
    return json.loads(raw)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(data, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if len(encoded) > LIMIT:
        raise ValueError("Catalog file is too large")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(encoded)
            output.flush()
            os.fsync(output.fileno())
        except BaseException:
            output.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def valid_id(value):
    return type(value) is int and 0 < value <= 9007199254740991


def validate(filters):
    if not isinstance(filters, dict) or len(filters) > 200:
        raise ValueError("Invalid filter count")
    for key, val in filters.items():
        if not FILTER.fullmatch(key) or not isinstance(val, str):
            raise ValueError("Invalid filter")
        if key == "rcf_deleted_items":
            deleted = json.loads(val)
            if not isinstance(deleted, list) or not all(re.fullmatch(r"[0-9]{1,16}", str(i)) for i in deleted):
                raise ValueError("Invalid exclusions")
        elif key == "rcf_drop_cfg":
            cfg = json.loads(val)
            if not isinstance(cfg, dict) or set(cfg) != {"max_value_threshold", "whitelist", "price_ranges"}:
                raise ValueError("Invalid drop rules")
            numbers = [cfg["max_value_threshold"]]
            bands = cfg["price_ranges"]
            if not isinstance(bands, list) or len(bands) > 3 or not isinstance(cfg["whitelist"], list):
                raise ValueError("Invalid ranges")
            for band in bands:
                if not isinstance(band, dict) or set(band) != {"low", "high", "tol"}:
                    raise ValueError("Invalid range")
                numbers.extend(band.values())
            if not all(type(n) in (int, float) and 0 <= n < 1e16 for n in numbers) or not all(map(valid_id, cfg["whitelist"])):
                raise ValueError("Invalid drop value")
        elif not re.fullmatch(r"true|false|[-+.\d,]{0,32}", val, re.ASCII):
            raise ValueError("Invalid setting")


def metadata(folder):
    try:
        exported = read_json(folder / "export.json")
        revision = exported["revision"]
        if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{32}", revision):
            return None
        return {"revision": revision, "saved_at": exported["saved_at"], "count": len(exported["ids"])}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None


def note_failure(folder, revision, code):
    try:
        write_json(folder / "attempt.json", {"revision": revision, "code": code})
    except (OSError, ValueError):
        pass


def handle(message, folder):
    if message == {"action": "ping"}:
        write_json(folder / "connection.json", {"checked_at": int(time.time()), "protocol": 1})
        return {"ok": True, "protocol": 1, "latest": metadata(folder)}
    latest = metadata(folder)
    revision = latest["revision"] if latest else None
    try:
        if not isinstance(message, dict) or set(message) != {"action", "ids", "filters"} or message["action"] != "stage":
            raise ValueError("Unsupported operation")
        ids = message["ids"]
        if not isinstance(ids, list) or not 1 <= len(ids) <= 50000 or not all(map(valid_id, ids)):
            raise ValueError("Invalid item IDs")
        validate(message["filters"])
    except (ValueError, TypeError, RecursionError):
        note_failure(folder, revision, "INVALID_EXPORT")
        return {"ok": False, "code": "INVALID_EXPORT", "latest": latest}
    unique = list(dict.fromkeys(ids))
    snapshot = {"ids": unique, "filters": message["filters"], "saved_at": int(time.time()), "revision": uuid4().hex}
    try:
        write_json(folder / "export.json", snapshot)
    except (OSError, ValueError):
        note_failure(folder, revision, "SAVE_FAILED")
        return {"ok": False, "code": "SAVE_FAILED", "latest": latest}
    try:
        write_json(folder / "connection.json", {"checked_at": snapshot["saved_at"], "protocol": 1})
    except OSError:
        pass
    return {"ok": True, "count": len(unique), "saved_at": snapshot["saved_at"]}


def serve(source, sink, folder):
    try:
        size, = struct.unpack("<I", source.read(4))
        if not 0 < size <= LIMIT:
            raise ValueError("Invalid request length")
        raw = source.read(size)
        if len(raw) != size:
            raise ValueError("Incomplete request")
        result = handle(json.loads(raw), folder)
    except (ValueError, OSError, struct.error, RecursionError) as error:
        result = {"ok": False, "code": "HOST_UNAVAILABLE" if isinstance(error, OSError) else "INVALID_REQUEST"}
    response = json.dumps(result, separators=(",", ":")).encode("ascii")
    sink.write(struct.pack("<I", len(response)) + response)
    sink.flush()


if __name__ == "__main__":
    serve(sys.stdin.buffer, sys.stdout.buffer, catalog_dir())

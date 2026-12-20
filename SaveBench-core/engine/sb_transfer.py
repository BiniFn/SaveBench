# SaveBench - Copyright (C) 2026 SaveBench contributors - GNU GPL v3; see LICENSE.
"""Local transfer helpers for SaveBench.

Provides offline title lookup, safe save-ZIP preflight, first-run readiness
checks, read-only GarlicTransfer library browsing, offline PS5 error lookup,
privacy-clean transfer history with retry guidance, text redaction, diagnostic
ZIP export, optional DDP discovery, and a clean HTTP dispatch contract for
``engine/sb_api.py``.

All file inspection stays local and read-only. Worker keys, pairing files,
account IDs, personal paths, and save contents are never included in readiness
results, history responses, or diagnostic exports.
"""
from __future__ import annotations

import base64
import binascii
import csv
import errno
import io
import json
import os
import platform as platform_mod
import re
import select
import shutil
import socket
import struct
import subprocess
import threading
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    psutil = None

try:
    from . import gtatitles as _gtatitles  # type: ignore
except Exception:
    try:
        import gtatitles as _gtatitles  # type: ignore
    except Exception:  # pragma: no cover
        _gtatitles = None

ROOT = Path(getattr(__import__("sys"), "_MEIPASS", None) or Path(__file__).resolve().parent.parent)
STATIC_TITLES_DIR = ROOT / "static_titles"

MAX_ZIP_BYTES = 64 * 1024 * 1024
MAX_ZIP_ENTRIES = 1000
MAX_INSPECT_UNCOMPRESSED_BYTES = 8 * 1024 * 1024 * 1024  # matches GarlicTransfer dt_export_zip.py
WARN_UNCOMPRESSED_BYTES = 512 * 1024 * 1024
MAX_SINGLE_HEADER_READ = 0x860
MAX_MARKER_BYTES = 4 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200.0
MIN_RATIO_CHECK_BYTES = 1024 * 1024
MAX_DIAGNOSTIC_LOG_BYTES = 2 * 1024 * 1024

MARKER_NAME = "_export_info.json"
MANIFEST_NAME = "_export_manifest.json"
PAYLOAD_PREFIX = "payload/"
PFS_MAGIC = b"pfsSKKey"
CLUTTER_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
TITLE_RE = re.compile(r"(?:PPSA|CUSA)[0-9]{5}")
STRICT_TITLE_RE = re.compile(r"^(?:PPSA|CUSA)[0-9]{5}$")
HEX_ACCOUNT_RE = re.compile(r"^[0-9a-fA-F]{1,16}$")
TEMP_FILE_RE = re.compile(r"(?:\.backup(?:[-.]|$)|\.bak(?:[-.]|$)|\.(?:part|tmp|temp)(?:[-.]|$))", re.IGNORECASE)
VIRTUAL_NIC_RE = re.compile(
    r"(vEthernet|Hyper-V|VirtualBox|VMware|VMnet|WSL|Tailscale|ZeroTier|WireGuard|"
    r"OpenVPN|NordLynx|ProtonVPN|Mullvad|Hamachi|TAP-|\btap\d|\btun\d|utun|docker|"
    r"br-|virbr|vboxnet|ham\d)",
    re.IGNORECASE,
)
DEFAULT_PORTS = (1004, 1005, 1006)
DEFAULT_GTA6_TITLES = tuple(getattr(_gtatitles, "KNOWN", ("PPSA01547", "PPSA38500", "PPSA29660")))
EXPECTED_WORKER_KEY_REVISION = 2
MIB = 1024 * 1024
SIZE_BUCKETS = {
    "all": (0, None),
    "small": (0, MIB),
    "medium": (MIB, 100 * MIB),
    "large": (100 * MIB, None),
}
SETTING_KEYS = (
    "uiLanguage",
    "uiLayout",
    "youtubeMode",
    "useRemoteOracle",
    "rememberPairing",
    "preferIpv6",
    "hardware",
    "sourcePort",
    "dataPort",
    "discoveryPort",
    "jbFirmwareLimit",
)
DDP_SRCH = b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030000\n"
UDP_RESET_ERRORS = {errno.ECONNRESET, 10054}

# ---------------------------------------------------------------------------
# PS5 error table ported from GarlicTransfer v0.4.30 electron/ps5_errors.js
# ---------------------------------------------------------------------------
ERROR_LOOKUP_BASE = "https://garlicsaves.com/tools/error-lookup"
PS5_LOOKUP_RE = re.compile(r"^[A-Z][A-Z0-9]-\d{5,6}(?:-\d)?$")
PS5_SCREEN_RE = re.compile(r"\b((?:CE|NW|WS|SU|NP|E1|WC|WV)-\d{5,6}-\d)\b")
PS5_RESULT_RE = re.compile(
    r"(?:client rejected Data Transfer with result|power request failed with result)\s+(0x[0-9a-f]+)"
    r"|hardware mismatch\s+\((0x17)\)",
    re.IGNORECASE,
)
FREE_QUEUE_CLOSED_RE = re.compile(
    r"\bsuspend(?:ed|s)?\b|until further notice|"
    r"free (?:queue|tier|jobs|submissions)[^.]{0,40}\b(?:paused|disabled|unavailable|not available|stopped)\b|"
    r"(?:priority|supporters?|paid|subscribers?)(?: members)? only|"
    r"only (?:for )?(?:priority|supporters?|paid|subscribers?)",
    re.IGNORECASE,
)
FREE_QUEUE_DAILY_LIMIT_RE = re.compile(
    r"\b(?:daily|per[- ]day|today|24 ?h(?:ours)?)\b[^\n]{0,60}\b(?:limit|quota|jobs?)\b|"
    r"\b(?:limit|quota)\b[^\n]{0,60}\b(?:daily|per[- ]day|today|24 ?h(?:ours)?)\b",
    re.IGNORECASE,
)

PS5_RESULT_ERRORS: dict[str, dict[str, Any]] = {
    "0x11": {
        "code": "Data Transfer result 0x11",
        "key": "0x11",
        "category": "data-transfer",
        "title": "PS5 user not found",
        "onPs5": "",
        "description": (
            'The PS5 answered "Request User is not exist": none of its users matches '
            "the PSN account ID or the pairing that was sent."
        ),
        "steps": [
            "Enter the decimal PSN account ID of a user signed in on this PS5, or pair this PS5 again.",
            "If you used a saved pairing, it may belong to another PSN user of this PS5.",
        ],
        "lookupUrl": "",
    },
    "0x17": {
        "code": "Data Transfer result 0x17",
        "key": "0x17",
        "category": "data-transfer",
        "title": "Hardware mismatch",
        "onPs5": "",
        "description": "The PS5 refused the client hardware ID of the request.",
        "steps": [
            "In Settings -> Advanced connection settings, set Client hardware ID to 1, 2 or 3, then try again."
        ],
        "lookupUrl": "",
    },
}

PS5_KNOWN_SCENARIOS: list[dict[str, Any]] = [
    {
        "code": "NW-102264",
        "key": "NW-102264",
        "category": "screen-code",
        "title": "The PS5 stopped Data Transfer after the power button step",
        "onPs5": "Can't transfer data. (NW-102264-...)",
        "description": (
            "The PS5 accepted the power button step, then closed the connection before "
            "asking for any save (connection closed after 0/24 bytes)."
        ),
        "steps": [
            "Allow GarlicTransfer through this PC's firewall and keep PC and PS5 on the same LAN without a VPN or guest Wi-Fi.",
            "Re-sign the save for the Account ID of the PS5 user you send it to: a save re-signed for another account is refused.",
            "On the PS5, press OK, go back to the home screen, open Data Transfer again, then retry.",
        ],
        "lookupUrl": f"{ERROR_LOOKUP_BASE}?q=NW-102264&platform=all",
    },
    {
        "code": "CE-112069-9",
        "key": "CE-112069-9",
        "category": "screen-code",
        "title": "PS5 could not complete Data Transfer pairing or handshake",
        "onPs5": "Can't transfer data. (CE-112069-9)",
        "description": (
            "The PS5 reached Data Transfer but dropped before finishing pairing or session setup."
        ),
        "steps": [
            "Confirm both devices are on the same home LAN (no VPN or guest Wi-Fi) and allow SaveBench / GarlicTransfer through the firewall.",
            "On macOS, ensure Local Network access is granted, then retry pairing from the PS5 Data Transfer screen.",
        ],
        "lookupUrl": f"{ERROR_LOOKUP_BASE}?q=CE-112069-9&platform=all",
    },
    {
        "code": "CE-112025-1",
        "key": "CE-112025-1",
        "category": "screen-code",
        "title": "PS5 Data Transfer connection interrupted",
        "onPs5": "Can't transfer data. (CE-112025-1)",
        "description": (
            "The connection dropped mid-transfer or the console timed out waiting for the source host."
        ),
        "steps": [
            "Use wired Ethernet when possible and disable sleep/low-power mode during transfer.",
            "Check that ports UDP 1006, TCP 1004, and TCP 1005 are free in Readiness Check before retrying.",
        ],
        "lookupUrl": f"{ERROR_LOOKUP_BASE}?q=CE-112025-1&platform=all",
    },
    {
        "code": "CE-120064-3",
        "key": "CE-120064-3",
        "category": "screen-code",
        "title": "Save could not be accepted during import",
        "onPs5": "Something went wrong. (CE-120064-3)",
        "description": (
            "The PS5 refused a save archive due to mismatched account ID, title ID, or corrupted archive data."
        ),
        "steps": [
            "Run ZIP Preflight to confirm the exact PPSA/CUSA title ID and required companion files.",
            "Verify the save was resigned for the destination PSN account before uploading.",
        ],
        "lookupUrl": f"{ERROR_LOOKUP_BASE}?q=CE-120064-3&platform=all",
    },
]

# ---------------------------------------------------------------------------
# Private text redaction ported from GarlicTransfer electron/private_text.js
# ---------------------------------------------------------------------------
_COMMON_NAMES = frozenset(
    {"ps5", "ps4", "user", "console", "garlictransfer", "localfolder", "playstation", "savebench"}
)
_REDACT_PATTERNS = [
    # Key/value secrets and bearer tokens first so full credential values are redacted
    r"(?i:\b(?:worker[-_ ]?key|device[-_ ]?code|api[-_ ]?key|access[-_ ]?token|refresh[-_ ]?token|authorization)\s*[:=]\s*(?:bearer\s+)?[^\s\"'&,;]+)",
    r"(?i:\bbearer\s+[A-Za-z0-9._~+/=-]{8,})",
    r"(?i:\b(?:sk|gt|sb|wk)_[A-Za-z0-9_-]{12,}\b)",
    # Windows paths (C:\Users\name\...)
    r"[A-Za-z]:[\\/][^\s\"'<>|]*",
    # UNC paths (\\server\share\...)
    r"\\\\[^\s\"'<>|]+",
    # POSIX / tilde paths (/home/name/..., ~/...)
    r"(?<![\w.:/~-])(?:~|/)(?:[\w.~ -]*[\w~-])?(?:/[^\s\"'<>|/]+)+/?",
    # IPv4 (+ optional :port)
    r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?\b",
    # IPv6 compressed / link-local
    r"\b[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4})*::(?:[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4})*)?\b",
    # Full 8-group IPv6
    r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b",
    # Email addresses
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    # 12-hex or 16-hex console/account IDs containing at least one digit
    r"\b(?=[0-9A-Fa-f]*\d)(?:[0-9A-Fa-f]{16}|[0-9A-Fa-f]{12})\b",
]
_BASE_REDACT_RE = re.compile("(?:" + "|".join(_REDACT_PATTERNS) + ")", re.UNICODE)

# ---------------------------------------------------------------------------
# Cached title database
# ---------------------------------------------------------------------------
_TITLE_LOCK = threading.Lock()
_TITLE_CACHE: dict[str, dict[str, dict[str, str]]] | None = None
_TITLE_LIST: list[dict[str, str]] | None = None


def _normalize_title_id(value: str | None) -> str:
    raw = str(value or "").strip().upper()
    if raw.endswith("_00"):
        raw = raw[:-3]
    return raw


def _load_titles_locked() -> tuple[dict[str, dict[str, dict[str, str]]], list[dict[str, str]]]:
    global _TITLE_CACHE, _TITLE_LIST
    if _TITLE_CACHE is not None and _TITLE_LIST is not None:
        return _TITLE_CACHE, _TITLE_LIST

    by_id: dict[str, dict[str, dict[str, str]]] = {}
    items: list[dict[str, str]] = []
    for platform_name, filename in (("ps5", "PS5_Titles.tsv"), ("ps4", "PS4_Titles.tsv")):
        tsv_path = STATIC_TITLES_DIR / filename
        if not tsv_path.is_file():
            continue
        try:
            with tsv_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
                reader = csv.DictReader(handle, delimiter="\t")
                for row in reader:
                    raw_id = (row.get("titleId") or "").strip()
                    title_id = _normalize_title_id(raw_id)
                    if not title_id:
                        continue
                    record = {
                        "titleId": title_id,
                        "rawTitleId": raw_id.upper(),
                        "name": (row.get("name") or "").strip(),
                        "contentId": (row.get("contentId") or "").strip(),
                        "region": (row.get("region") or "").strip(),
                        "publisherId": (row.get("publisherId") or "").strip(),
                        "platform": platform_name,
                    }
                    by_id.setdefault(title_id, {})[platform_name] = record
                    items.append(record)
        except OSError:
            continue

    _TITLE_CACHE = by_id
    _TITLE_LIST = items
    return by_id, items


def _ensure_titles() -> tuple[dict[str, dict[str, dict[str, str]]], list[dict[str, str]]]:
    if _TITLE_CACHE is not None and _TITLE_LIST is not None:
        return _TITLE_CACHE, _TITLE_LIST
    with _TITLE_LOCK:
        return _load_titles_locked()


def lookup_title(title_id: str | None) -> dict[str, str] | None:
    """Look up a PS4/PS5 title ID (e.g. ``PPSA01547`` or ``CUSA00001_00``)."""
    norm = _normalize_title_id(title_id)
    if not norm:
        return None
    by_id, _ = _ensure_titles()
    hits = by_id.get(norm)
    if not hits:
        return None
    chosen = hits.get("ps5") if norm.startswith("PPSA") else hits.get("ps4")
    if chosen is None:
        chosen = next(iter(hits.values()))
    return dict(chosen)


def search_titles(query: str, platform: str | None = None, limit: int = 25) -> list[dict[str, str]]:
    """Search PS4/PS5 titles by title ID, name, or content ID."""
    q = str(query or "").strip().lower()
    plat = str(platform or "").strip().lower()
    if plat in ("", "all"):
        plat = ""
    try:
        cap = max(1, min(int(limit), 200))
    except (TypeError, ValueError, OverflowError):
        cap = 25
    if not q:
        return []

    _, items = _ensure_titles()
    q_norm = _normalize_title_id(q).lower()
    scored: list[tuple[int, str, dict[str, str]]] = []
    for item in items:
        if plat and item["platform"] != plat:
            continue
        tid = item["titleId"].lower()
        name = item["name"].lower()
        cid = item["contentId"].lower()
        if q_norm and tid == q_norm:
            rank = 0
        elif q_norm and tid.startswith(q_norm):
            rank = 1
        elif name.startswith(q):
            rank = 2
        elif q in tid or q in name or (cid and q in cid):
            rank = 3
        else:
            continue
        scored.append((rank, item["titleId"], item))

    scored.sort(key=lambda row: (row[0], row[1]))
    return [dict(row[2]) for row in scored[:cap]]


# ---------------------------------------------------------------------------
# Platform paths and config.ini helpers (never return secrets)
# ---------------------------------------------------------------------------
def default_gt_data_dir() -> Path:
    """Default per-OS GarlicTransfer userData directory."""
    if os.sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "garlic-transfer"
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "garlic-transfer"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "garlic-transfer"


def _parse_ini_file(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    if not path or not path.is_file() or path.is_symlink():
        return result
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return result
    for line in text.splitlines():
        trimmed = line.strip()
        if not trimmed or trimmed.startswith((";", "#")):
            continue
        if "=" not in trimmed:
            continue
        key, value = trimmed.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def _find_gt_config(gt_data_dir: Path | None, gt_root: Path | None = None) -> tuple[Path | None, dict[str, str]]:
    candidates: list[Path] = []
    if gt_data_dir is not None:
        candidates.append(Path(gt_data_dir) / "config.ini")
    if gt_root is not None:
        candidates.append(Path(gt_root) / "config.ini")
    for candidate in candidates:
        if candidate.is_file() and not candidate.is_symlink():
            return candidate, _parse_ini_file(candidate)
    return None, {}


def _mask_account_label(account_id: str) -> str:
    clean = re.sub(r"[^0-9a-zA-Z]", "", str(account_id or ""))
    if not clean:
        return "unknown"
    if len(clean) <= 4:
        return "****"
    return f"····{clean[-4:]}"


# ---------------------------------------------------------------------------
# Save ZIP preflight
# ---------------------------------------------------------------------------
def _is_clutter(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    leaf = parts[-1].lower()
    return parts[0] == "__MACOSX" or leaf in CLUTTER_NAMES or leaf.startswith("._")


def _safe_relative_name(name: str) -> str:
    relative = name[len(PAYLOAD_PREFIX) :] if name.startswith(PAYLOAD_PREFIX) else name
    parts = relative.replace("\\", "/").split("/")
    if (
        not relative
        or "\x00" in relative
        or relative.startswith(("/", "\\"))
        or ":" in parts[0]
        or any(part in (".", "..") for part in parts)
        or not parts[-1]
    ):
        raise ValueError(f"Unsafe archive path: {name!r}")
    return parts[-1]


def _title_from_text(texts: list[str]) -> str:
    for text in texts:
        match = TITLE_RE.search(str(text or "").upper())
        if match:
            return match.group(0)
    return ""


def _parse_sfo_title_id(raw: bytes) -> str:
    """Minimal bounded parser for PS4/PS5 param.sfo TITLE_ID."""
    if len(raw) < 20 or raw[:4] != b"\x00PSF":
        return ""
    try:
        key_table_offset, data_table_offset, entry_count = struct.unpack_from("<III", raw, 8)
    except struct.error:
        return ""
    if entry_count > 512 or key_table_offset > len(raw) or data_table_offset > len(raw):
        return ""
    for idx in range(entry_count):
        base = 20 + idx * 16
        if base + 16 > len(raw):
            break
        key_off, data_fmt, data_len, data_max, data_off = struct.unpack_from("<HHIII", raw, base)
        k_start = key_table_offset + key_off
        if k_start >= data_table_offset or k_start >= len(raw):
            continue
        k_end = raw.find(b"\x00", k_start, min(data_table_offset, len(raw)))
        if k_end < 0:
            continue
        key = raw[k_start:k_end].decode("ascii", errors="ignore")
        if key != "TITLE_ID":
            continue
        d_start = data_table_offset + data_off
        d_end = min(d_start + min(data_len, data_max, 64), len(raw))
        if d_start >= len(raw) or data_fmt not in (0x0004, 0x0204):
            return ""
        val = raw[d_start:d_end].split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip().upper()
        return _title_from_text([val])
    return ""


def _companion_candidates(leaf: str) -> set[str]:
    low = leaf.lower()
    stem = low[6:] if low.startswith("sdimg_") else low
    return {f"{low}.bin", f"{stem}.bin"}


def _summarize_account_meta(manifest: dict[str, Any] | None, marker: dict[str, Any] | None) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "hasAccountMetadata": False,
        "accountLabel": "",
        "hasEntryId": False,
        "hasUserName": False,
        "titleIdSource": "",
    }
    if isinstance(marker, dict):
        if marker.get("entry_id") is not None:
            meta["hasEntryId"] = True
        if isinstance(marker.get("title_id"), str) and _title_from_text([marker["title_id"]]):
            meta["titleIdSource"] = MARKER_NAME
    if isinstance(manifest, dict):
        for key in ("accountId", "account_id", "userId", "user_id", "owner"):
            val = manifest.get(key)
            if val is not None and str(val).strip():
                meta["hasAccountMetadata"] = True
                meta["accountLabel"] = _mask_account_label(str(val))
                break
        if any(manifest.get(k) for k in ("userName", "user_name", "accountName")):
            meta["hasUserName"] = True
            meta["hasAccountMetadata"] = True
        if manifest.get("entryId") is not None or manifest.get("entry_id") is not None or manifest.get("id") is not None:
            meta["hasEntryId"] = True
    return meta


def _safe_read_entry_bytes(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    """Read up to ``limit`` bytes from a ZIP member without expanding past the cap."""
    with zf.open(info, "r") as stream:
        return stream.read(limit)


def preflight_zip_bytes(raw: bytes, filename: str = "save.zip") -> dict[str, Any]:
    """Safely inspect save ZIP bytes without extracting them to disk."""
    safe_name = os.path.basename(str(filename or "save.zip").replace("\\", "/")) or "save.zip"
    result: dict[str, Any] = {
        "ok": False,
        "filename": safe_name,
        "archiveBytes": len(raw) if isinstance(raw, (bytes, bytearray, memoryview)) else 0,
        "fileCount": 0,
        "totalUncompressedBytes": 0,
        "files": [],
        "ignoredClutter": 0,
        "hasExportMarker": False,
        "hasExportManifest": False,
        "titleId": "",
        "titleInfo": None,
        "platform": "unknown",
        "hasSdimg": False,
        "hasSealedKey": False,
        "hasPs5Image": False,
        "hasGta6Marker": False,
        "gta6Editable": False,
        "accountMeta": _summarize_account_meta(None, None),
        "missingFields": [],
        "warnings": [],
        "errors": [],
    }
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        result["errors"].append("Invalid archive payload.")
        return result
    size = len(raw)
    if size <= 0:
        result["errors"].append("The ZIP file is empty.")
        return result
    if size > MAX_ZIP_BYTES:
        result["errors"].append(f"The ZIP file exceeds the {MAX_ZIP_BYTES // MIB} MiB limit.")
        return result

    try:
        zf_ctx = zipfile.ZipFile(io.BytesIO(raw), "r")
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        result["errors"].append(f"Not a valid ZIP archive: {exc}")
        return result

    with zf_ctx as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            result["errors"].append(f"Archive contains too many entries ({len(infos)} > {MAX_ZIP_ENTRIES}).")
            return result

        names = [info.filename for info in infos]
        has_payload_prefix = any(name.startswith(PAYLOAD_PREFIX) for name in names)

        marker_data: dict[str, Any] | None = None
        manifest_data: dict[str, Any] | None = None
        for info in infos:
            if info.filename == MARKER_NAME and not info.is_dir():
                result["hasExportMarker"] = True
                if info.file_size <= MAX_MARKER_BYTES:
                    try:
                        parsed = json.loads(_safe_read_entry_bytes(zf, info, MAX_MARKER_BYTES).decode("utf-8"))
                        if isinstance(parsed, dict):
                            marker_data = parsed
                    except Exception:
                        result["warnings"].append("Could not parse _export_info.json metadata.")
                else:
                    result["warnings"].append("_export_info.json exceeds safe inspection size.")
            elif info.filename == MANIFEST_NAME and not info.is_dir():
                result["hasExportManifest"] = True
                if info.file_size <= MAX_MARKER_BYTES:
                    try:
                        parsed = json.loads(_safe_read_entry_bytes(zf, info, MAX_MARKER_BYTES).decode("utf-8"))
                        if isinstance(parsed, dict):
                            manifest_data = parsed
                    except Exception:
                        result["warnings"].append("Could not parse _export_manifest.json metadata.")
                else:
                    result["warnings"].append("_export_manifest.json exceeds safe inspection size.")

        total_uncompressed = 0
        seen_names: set[str] = set()
        kept_raw_names: list[str] = []
        sfo_title = ""
        platforms_detected: set[str] = set()
        ps4_images: list[str] = []
        bin_names: set[str] = set()
        files_out: list[dict[str, Any]] = []
        bomb_flagged = False

        for info in infos:
            raw_entry_name = info.filename
            if info.is_dir() or raw_entry_name.endswith("/"):
                continue
            if _is_clutter(raw_entry_name):
                result["ignoredClutter"] += 1
                continue
            if raw_entry_name in (MARKER_NAME, MANIFEST_NAME):
                continue
            if has_payload_prefix and not raw_entry_name.startswith(PAYLOAD_PREFIX):
                continue

            # Reject path traversal/absolute/drive-letter paths even before anything else
            try:
                leaf = _safe_relative_name(raw_entry_name)
            except ValueError as exc:
                result["errors"].append(str(exc))
                continue

            # Reject zip-bomb ratios on suspiciously compressed entries
            comp_size = max(1, int(info.compress_size))
            uncomp_size = max(0, int(info.file_size))
            ratio = uncomp_size / comp_size
            if uncomp_size >= MIN_RATIO_CHECK_BYTES and ratio > MAX_COMPRESSION_RATIO:
                bomb_flagged = True
                result["errors"].append(f"Suspicious compression ratio ({ratio:.0f}x) for {leaf!r}.")
                continue

            total_uncompressed += uncomp_size
            if total_uncompressed > MAX_INSPECT_UNCOMPRESSED_BYTES:
                bomb_flagged = True
                result["errors"].append("The ZIP expands beyond the 8 GiB extraction limit.")
                break

            folded = leaf.casefold()
            if folded in seen_names:
                result["errors"].append(f"Duplicate save filename in archive: {leaf!r} (keep one save per ZIP).")
                continue
            seen_names.add(folded)
            kept_raw_names.append(raw_entry_name)

            is_sdimg = leaf.lower().startswith("sdimg_")
            is_bin = leaf.lower().endswith(".bin")
            has_sealed_key = False
            has_ps5_magic = False
            is_ps4_header = False
            has_jsav = False
            has_sarc = "SAVEDATASARC" in leaf.upper()

            header = b""
            if uncomp_size > 0 and ratio <= MAX_COMPRESSION_RATIO:
                try:
                    header = _safe_read_entry_bytes(zf, info, MAX_SINGLE_HEADER_READ)
                except Exception:
                    result["warnings"].append(f"Could not read header bytes for {leaf!r}.")

            if is_bin and uncomp_size == 96 and header[:8] == PFS_MAGIC:
                has_sealed_key = True
                result["hasSealedKey"] = True
            elif len(header) >= 0x808 and header[0x800:0x808] == PFS_MAGIC:
                has_ps5_magic = True
                result["hasPs5Image"] = True
                platforms_detected.add("ps5")
            elif len(header) >= 1 and header[0] == 1 and not is_bin and leaf.lower() != "param.sfo":
                is_ps4_header = True
                ps4_images.append(leaf)
                platforms_detected.add("ps4")

            if header[:4] == b"JSAV":
                has_jsav = True
            if has_sarc or has_jsav:
                result["hasGta6Marker"] = True
            if is_sdimg:
                result["hasSdimg"] = True
            if is_bin:
                bin_names.add(leaf.lower())

            if leaf.lower() == "param.sfo" and not sfo_title and uncomp_size <= 256 * 1024:
                try:
                    sfo_bytes = _safe_read_entry_bytes(zf, info, 256 * 1024)
                    sfo_title = _parse_sfo_title_id(sfo_bytes)
                except Exception:
                    pass

            files_out.append(
                {
                    "name": leaf,
                    "size": uncomp_size,
                    "compressedSize": int(info.compress_size),
                    "isSdimg": is_sdimg,
                    "isCompanionBin": is_bin,
                    "hasSealedKey": has_sealed_key,
                    "hasPs5Magic": has_ps5_magic,
                    "isPs4Image": is_ps4_header,
                    "hasJsav": has_jsav,
                    "hasSavedatasarc": has_sarc,
                }
            )

        if bomb_flagged:
            result["totalUncompressedBytes"] = total_uncompressed
            result["files"] = files_out
            result["fileCount"] = len(files_out)
            return result

        if total_uncompressed > WARN_UNCOMPRESSED_BYTES:
            result["warnings"].append(
                f"Large uncompressed archive ({total_uncompressed / MIB:.1f} MiB)."
            )

        result["files"] = files_out
        result["fileCount"] = len(files_out)
        result["totalUncompressedBytes"] = total_uncompressed

        if not files_out and not result["errors"]:
            result["errors"].append("The ZIP contained no save files.")
            result["missingFields"].append("save_files")

        # Title ID detection priority: _export_info.json -> _export_manifest.json -> param.sfo -> paths -> archive filename
        account_meta = _summarize_account_meta(manifest_data, marker_data)
        marker_title = _title_from_text([str((marker_data or {}).get("title_id") or "")])
        manifest_title = _title_from_text(
            [
                str((manifest_data or {}).get("titleId") or ""),
                str((manifest_data or {}).get("title_id") or ""),
                str((manifest_data or {}).get("title") or ""),
            ]
        )
        path_title = _title_from_text(kept_raw_names)
        archive_title = _title_from_text([safe_name])

        if marker_title:
            title_id = marker_title
            account_meta["titleIdSource"] = MARKER_NAME
        elif manifest_title:
            title_id = manifest_title
            account_meta["titleIdSource"] = MANIFEST_NAME
        elif sfo_title:
            title_id = sfo_title
            account_meta["titleIdSource"] = "param.sfo"
        elif path_title:
            title_id = path_title
            account_meta["titleIdSource"] = "filename"
        elif archive_title:
            title_id = archive_title
            account_meta["titleIdSource"] = "archive_name"
        else:
            title_id = ""

        result["titleId"] = title_id
        result["accountMeta"] = account_meta
        result["titleInfo"] = lookup_title(title_id) if title_id else None

        if title_id.startswith("PPSA"):
            platforms_detected.add("ps5")
        elif title_id.startswith("CUSA"):
            platforms_detected.add("ps4")

        if len(platforms_detected) > 1:
            result["platform"] = "mixed"
            result["warnings"].append("Archive appears to mix PS4 and PS5 save indicators.")
        elif platforms_detected:
            result["platform"] = next(iter(platforms_detected))
        else:
            result["platform"] = "unknown"

        # Missing fields & PS4 companion check
        if not title_id:
            result["missingFields"].append("title_id")
            result["warnings"].append("No PPSA/CUSA title ID detected; you will need to enter it manually.")

        if result["platform"] == "ps4" or ps4_images:
            missing_bins: list[str] = []
            for img in ps4_images:
                if not (_companion_candidates(img) & bin_names):
                    missing_bins.append(img)
            if missing_bins:
                result["missingFields"].append("ps4_bin_companion")
                result["warnings"].append(
                    f"Missing matching .bin companion file for PS4 save image(s): {', '.join(missing_bins[:5])}."
                )
            elif not ps4_images and result["hasSealedKey"] and not result["hasSdimg"]:
                result["missingFields"].append("ps4_save_image")
                result["warnings"].append("Archive has a sealed .bin companion key but no encrypted save image.")

        if result["hasSealedKey"] and not any(f["isPs4Image"] or f["isSdimg"] for f in files_out):
            if "ps4_save_image" not in result["missingFields"]:
                result["missingFields"].append("ps4_save_image")
                result["warnings"].append("Found a 96-byte pfsSKKey .bin file without a matching save image.")

        result["gta6Editable"] = bool(
            title_id in DEFAULT_GTA6_TITLES or result["hasGta6Marker"]
        )
        result["ok"] = not result["errors"]
        return result


def preflight_zip_path(path: Path | str) -> dict[str, Any]:
    """Safely inspect a local ZIP file path (rejects symlinks and >64 MiB)."""
    target = Path(path)
    try:
        info = os.lstat(target)
    except OSError as exc:
        return {
            "ok": False,
            "filename": target.name,
            "archiveBytes": 0,
            "fileCount": 0,
            "totalUncompressedBytes": 0,
            "files": [],
            "ignoredClutter": 0,
            "hasExportMarker": False,
            "hasExportManifest": False,
            "titleId": "",
            "titleInfo": None,
            "platform": "unknown",
            "hasSdimg": False,
            "hasSealedKey": False,
            "hasPs5Image": False,
            "hasGta6Marker": False,
            "gta6Editable": False,
            "accountMeta": _summarize_account_meta(None, None),
            "missingFields": ["archive"],
            "warnings": [],
            "errors": [f"Cannot inspect archive: {exc}"],
        }
    if not os.path.stat.S_ISREG(info.st_mode):
        return {
            **preflight_zip_bytes(b"", filename=target.name),
            "errors": ["Only regular ZIP files can be inspected (symlinks and folders are rejected)."],
        }
    if info.st_size > MAX_ZIP_BYTES:
        return {
            "ok": False,
            "filename": target.name,
            "archiveBytes": info.st_size,
            "fileCount": 0,
            "totalUncompressedBytes": 0,
            "files": [],
            "ignoredClutter": 0,
            "hasExportMarker": False,
            "hasExportManifest": False,
            "titleId": "",
            "titleInfo": None,
            "platform": "unknown",
            "hasSdimg": False,
            "hasSealedKey": False,
            "hasPs5Image": False,
            "hasGta6Marker": False,
            "gta6Editable": False,
            "accountMeta": _summarize_account_meta(None, None),
            "missingFields": [],
            "warnings": [],
            "errors": [f"The ZIP file exceeds the {MAX_ZIP_BYTES // MIB} MiB limit."],
        }
    if target.suffix.lower() != ".zip":
        return {
            "ok": False,
            "filename": target.name,
            "archiveBytes": info.st_size,
            "fileCount": 0,
            "totalUncompressedBytes": 0,
            "files": [],
            "ignoredClutter": 0,
            "hasExportMarker": False,
            "hasExportManifest": False,
            "titleId": "",
            "titleInfo": None,
            "platform": "unknown",
            "hasSdimg": False,
            "hasSealedKey": False,
            "hasPs5Image": False,
            "hasGta6Marker": False,
            "gta6Editable": False,
            "accountMeta": _summarize_account_meta(None, None),
            "missingFields": [],
            "warnings": [],
            "errors": ["Selected file must have a .zip extension."],
        }
    try:
        raw = target.read_bytes()
    except OSError as exc:
        return {
            **preflight_zip_bytes(b"", filename=target.name),
            "errors": [f"Could not read archive: {exc}"],
        }
    return preflight_zip_bytes(raw, filename=target.name)


# ---------------------------------------------------------------------------
# First-run readiness checks
# ---------------------------------------------------------------------------
def _command_version(binary: str | None) -> str:
    if not binary:
        return ""
    try:
        proc = subprocess.run(
            [binary, "--version"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0].strip()[:80] if out else ""
    except Exception:
        return ""


def _probe_port(port: int, protocol: str) -> str:
    """Return 'free', 'busy', or 'denied' for a local port."""
    sock_type = socket.SOCK_DGRAM if protocol == "udp" else socket.SOCK_STREAM
    sock = socket.socket(socket.AF_INET, sock_type)
    try:
        if protocol == "tcp":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        sock.bind(("0.0.0.0", int(port)))
        return "free"
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            return "busy"
        if exc.errno in (errno.EACCES, errno.EPERM):
            return "denied"
        return "busy"
    finally:
        sock.close()


def _detect_ipv4_interfaces() -> list[dict[str, Any]]:
    interfaces: list[dict[str, Any]] = []
    if psutil is not None:
        try:
            for name, addrs in psutil.net_if_addrs().items():
                for addr in addrs:
                    if addr.family == socket.AF_INET and addr.address and not addr.address.startswith("127."):
                        interfaces.append(
                            {
                                "name": name,
                                "family": "IPv4",
                                "isVirtual": bool(VIRTUAL_NIC_RE.search(name)),
                                "isLinkLocal": addr.address.startswith("169.254."),
                                "isChromeOs": addr.address.startswith("100.115.92."),
                            }
                        )
            return interfaces
        except Exception:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = str(info[4][0])
            if not ip.startswith("127."):
                interfaces.append(
                    {
                        "name": "primary",
                        "family": "IPv4",
                        "isVirtual": False,
                        "isLinkLocal": ip.startswith("169.254."),
                        "isChromeOs": ip.startswith("100.115.92."),
                    }
                )
    except OSError:
        pass
    return interfaces


def _is_writable_dir(target: Path) -> bool:
    probe = Path(target)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    if not probe.exists() or not probe.is_dir():
        return False
    return os.access(probe, os.W_OK | os.X_OK)


def _check_pairing_present(gt_data_dir: Path | None) -> tuple[bool, int]:
    if gt_data_dir is None:
        return False, 0
    pairings_dir = Path(gt_data_dir) / "pairings"
    if not pairings_dir.is_dir() or pairings_dir.is_symlink():
        return False, 0
    count = 0
    try:
        for child in pairings_dir.iterdir():
            if child.is_symlink() or not child.is_dir():
                continue
            marker = child / "pairing-prefix.bin"
            if marker.is_file() and not marker.is_symlink():
                count += 1
    except OSError:
        return False, 0
    return count > 0, count


def check_readiness(
    data_dir: Path | str,
    gt_root: Path | str,
    gt_data_dir: Path | str | None = None,
    ports: tuple[int, ...] = DEFAULT_PORTS,
) -> dict[str, Any]:
    """Run read-only prerequisite checks before launching GarlicTransfer."""
    data_path = Path(data_dir)
    gt_path = Path(gt_root)
    gt_user_dir = Path(gt_data_dir) if gt_data_dir is not None else default_gt_data_dir()
    checks: list[dict[str, str]] = []

    # Python runtime + GarlicTransfer venv
    py_ver = f"{os.sys.version_info.major}.{os.sys.version_info.minor}.{os.sys.version_info.micro}"
    py_ok = os.sys.version_info >= (3, 10)
    checks.append(
        {
            "id": "python",
            "status": "ok" if py_ok else "fail",
            "title": f"Python {py_ver}",
            "detail": "Python 3.10+ is available." if py_ok else "GarlicTransfer needs Python 3.10 or newer.",
            "fix": "" if py_ok else "Install Python 3.10 or newer and relaunch SaveBench.",
        }
    )
    venv_python = gt_path / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    venv_ok = venv_python.is_file() and not venv_python.is_symlink()
    checks.append(
        {
            "id": "gt_venv",
            "status": "ok" if venv_ok else "warn",
            "title": "GarlicTransfer Python environment",
            "detail": "Virtual environment is installed." if venv_ok else "Not initialized yet (.venv missing).",
            "fix": "" if venv_ok else "Run ./run-garlictransfer.sh once to create .venv and install dependencies.",
        }
    )

    # Node, npm, and Electron binary
    node_bin = shutil.which("node")
    npm_bin = shutil.which("npm")
    node_ver = _command_version(node_bin)
    npm_ver = _command_version(npm_bin)
    checks.append(
        {
            "id": "node",
            "status": "ok" if node_bin else "fail",
            "title": f"Node.js {node_ver}" if node_ver else "Node.js",
            "detail": "Node.js is available." if node_bin else "Node.js was not found on PATH.",
            "fix": "" if node_bin else "Install Node.js LTS (including npm) and relaunch.",
        }
    )
    checks.append(
        {
            "id": "npm",
            "status": "ok" if npm_bin else "fail",
            "title": f"npm {npm_ver}" if npm_ver else "npm",
            "detail": "npm is available." if npm_bin else "npm was not found on PATH.",
            "fix": "" if npm_bin else "Install Node.js LTS so npm is available on PATH.",
        }
    )
    electron_bin = gt_path / (
        "node_modules/.bin/electron.cmd" if os.name == "nt" else "node_modules/.bin/electron"
    )
    electron_ok = electron_bin.exists()
    checks.append(
        {
            "id": "electron",
            "status": "ok" if electron_ok else "warn",
            "title": "GarlicTransfer Electron runtime",
            "detail": "node_modules/.bin/electron is present." if electron_ok else "Electron dependencies are not installed yet.",
            "fix": "" if electron_ok else "Run `npm ci` inside GarlicTransfer-upstream (or run ./run-garlictransfer.sh).",
        }
    )

    # Port availability (TCP 1004/1005, UDP 1006)
    port_results: list[dict[str, Any]] = []
    busy_ports: list[str] = []
    denied_ports: list[str] = []
    for port in ports:
        proto = "udp" if int(port) == 1006 else "tcp"
        state = _probe_port(int(port), proto)
        label = f"{proto.upper()} {int(port)}"
        port_results.append({"port": int(port), "protocol": proto, "state": state})
        if state == "busy":
            busy_ports.append(label)
        elif state == "denied":
            denied_ports.append(label)
    if busy_ports:
        checks.append(
            {
                "id": "ports",
                "status": "fail",
                "title": f"Ports in use: {', '.join(busy_ports)}",
                "detail": "Another program is already bound to a required transfer port.",
                "fix": "Close any running GarlicTransfer instance or service using those ports, then re-check.",
            }
        )
    elif denied_ports:
        checks.append(
            {
                "id": "ports",
                "status": "info",
                "title": f"Ports need permission: {', '.join(denied_ports)}",
                "detail": "The OS denied binding a privileged port (<1024) without elevation.",
                "fix": "GarlicTransfer will request elevation or guide you when starting a live transfer.",
            }
        )
    else:
        checked = ", ".join(f"{p['protocol'].upper()} {p['port']}" for p in port_results)
        checks.append(
            {
                "id": "ports",
                "status": "ok",
                "title": "Transfer ports free",
                "detail": f"Ports available: {checked}" if checked else "No ports requested.",
                "fix": "",
            }
        )

    # Network interfaces (no raw IPs returned!)
    ifaces = _detect_ipv4_interfaces()
    real_ifaces = [i for i in ifaces if not i["isVirtual"] and not i["isLinkLocal"]]
    virtual_ifaces = [i for i in ifaces if i["isVirtual"] and not i["isLinkLocal"]]
    if any(i["isChromeOs"] for i in ifaces):
        checks.append(
            {
                "id": "network",
                "status": "fail",
                "title": "ChromeOS Linux container detected",
                "detail": "Containerized Linux cannot receive PS5 Data Transfer directly on the LAN.",
                "fix": "Use macOS or Windows on the same LAN as the PS5, or configure port forwarding for TCP 1004-1005 and UDP 1006.",
            }
        )
    elif not real_ifaces and not virtual_ifaces:
        checks.append(
            {
                "id": "network",
                "status": "fail",
                "title": "No active IPv4 network",
                "detail": "No non-loopback IPv4 interface was detected.",
                "fix": "Connect this computer to the same home router (Wi-Fi or Ethernet) as the PS5.",
            }
        )
    elif virtual_ifaces:
        names = ", ".join(sorted({i["name"] for i in virtual_ifaces}))
        checks.append(
            {
                "id": "network",
                "status": "warn",
                "title": "VPN or virtual network adapter active",
                "detail": f"Detected virtual interface(s): {names}.",
                "fix": "Pause VPN software during PS5 discovery and transfers if the console is not found.",
            }
        )
    else:
        names = ", ".join(sorted({i["name"] for i in real_ifaces}))
        checks.append(
            {
                "id": "network",
                "status": "ok",
                "title": "IPv4 network ready",
                "detail": f"Active interface(s): {names}.",
                "fix": "",
            }
        )

    # Writable storage
    storage_ok = _is_writable_dir(data_path)
    checks.append(
        {
            "id": "storage",
            "status": "ok" if storage_ok else "fail",
            "title": "SaveBench data folder writable",
            "detail": "Data directory is writable." if storage_ok else "Cannot write to SaveBench data directory.",
            "fix": "" if storage_ok else "Check folder permissions for SaveBench's data directory.",
        }
    )

    # Pairing presence (boolean/count only — NEVER read or return pairing contents)
    has_pairing, pairing_count = _check_pairing_present(gt_user_dir)
    checks.append(
        {
            "id": "pairing",
            "status": "ok" if has_pairing else "info",
            "title": "PS5 pairing",
            "detail": (
                f"{pairing_count} saved pairing(s) detected."
                if has_pairing
                else "No saved PS5 pairing found yet."
            ),
            "fix": "" if has_pairing else "Open GarlicTransfer to pair with your PS5 on first transfer.",
        }
    )

    # GarlicTransfer workerKey presence (bool only — NEVER read or return key value)
    cfg_path, cfg = _find_gt_config(gt_user_dir, gt_path)
    worker_rev = 0
    try:
        worker_rev = int(cfg.get("workerKeyRevision") or 0)
    except ValueError:
        worker_rev = 0
    has_worker_key = bool(cfg.get("workerKey")) and worker_rev == EXPECTED_WORKER_KEY_REVISION
    use_remote = cfg.get("useRemoteOracle", "true").lower() != "false"
    if not use_remote:
        checks.append(
            {
                "id": "worker_key",
                "status": "ok",
                "title": "Oracle mode: local worker",
                "detail": "Configured to use a local jailbroken PS5 oracle.",
                "fix": "",
            }
        )
    elif has_worker_key:
        checks.append(
            {
                "id": "worker_key",
                "status": "ok",
                "title": "GarlicSaves authorization",
                "detail": "Worker key is configured (value never inspected or exported).",
                "fix": "",
            }
        )
    else:
        checks.append(
            {
                "id": "worker_key",
                "status": "warn",
                "title": "GarlicSaves authorization missing",
                "detail": (
                    "No current GarlicSaves worker key is configured."
                    if cfg_path
                    else "GarlicTransfer has not saved a config.ini yet."
                ),
                "fix": "Open GarlicTransfer -> Settings -> Authorize installation (or switch to local worker mode).",
            }
        )

    has_fail = any(c["status"] == "fail" for c in checks)
    has_warn = any(c["status"] == "warn" for c in checks)
    return {
        "ready": not has_fail,
        "status": "fail" if has_fail else ("warn" if has_warn else "ok"),
        "checks": checks,
        "ports": port_results,
        "hasPairing": has_pairing,
        "pairingCount": pairing_count,
        "hasWorkerKey": has_worker_key,
        "useRemoteOracle": use_remote,
        "pythonVersion": py_ver,
        "nodeAvailable": bool(node_bin),
        "npmAvailable": bool(npm_bin),
        "electronInstalled": electron_ok,
        "venvInstalled": venv_ok,
    }


# ---------------------------------------------------------------------------
# Read-only library browser
# ---------------------------------------------------------------------------
def _safe_is_symlink(path: Path) -> bool:
    try:
        return path.is_symlink()
    except OSError:
        return True


def _inspect_save_dir(directory: Path, root: Path, source: str, account_label: str, title_id: str) -> dict[str, Any] | None:
    if _safe_is_symlink(directory) or not directory.is_dir():
        return None
    try:
        resolved_root = root.resolve()
        resolved_dir = directory.resolve()
        resolved_dir.relative_to(resolved_root)
    except Exception:
        return None

    total_bytes = 0
    file_count = 0
    newest_mtime = 0.0
    gta6_marker = False
    sample_names: list[str] = []

    stack = [directory]
    visited_dirs = 0
    while stack and visited_dirs < 256:
        cur = stack.pop()
        visited_dirs += 1
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            if _safe_is_symlink(entry):
                continue
            name = entry.name
            if name.startswith(".") or TEMP_FILE_RE.search(name):
                continue
            if entry.is_dir():
                if len(stack) < 256:
                    stack.append(entry)
                continue
            if not entry.is_file():
                continue
            try:
                st = os.lstat(entry)
            except OSError:
                continue
            if not os.path.stat.S_ISREG(st.st_mode):
                continue
            file_count += 1
            total_bytes += int(st.st_size)
            if st.st_mtime > newest_mtime:
                newest_mtime = float(st.st_mtime)
            if len(sample_names) < 8:
                sample_names.append(name)
            if not gta6_marker:
                if "SAVEDATASARC" in name.upper():
                    gta6_marker = True
                elif st.st_size >= 4:
                    try:
                        with entry.open("rb") as fh:
                            if fh.read(4) == b"JSAV":
                                gta6_marker = True
                    except OSError:
                        pass

    if file_count == 0:
        return None

    norm_title = _normalize_title_id(title_id)
    title_info = lookup_title(norm_title) if norm_title else None
    if norm_title.startswith("PPSA"):
        plat = "ps5"
    elif norm_title.startswith("CUSA"):
        plat = "ps4"
    else:
        plat = "other"

    gta6_editable = bool(norm_title in DEFAULT_GTA6_TITLES or gta6_marker)
    rel_key = directory.relative_to(root).as_posix()
    modified_iso = (
        datetime.fromtimestamp(newest_mtime, tz=timezone.utc).isoformat().replace("+00:00", "Z")
        if newest_mtime > 0
        else ""
    )
    return {
        "id": f"{source}:{rel_key}",
        "source": source,
        "accountLabel": account_label,
        "titleId": norm_title,
        "titleName": (title_info or {}).get("name") or norm_title or directory.name,
        "region": (title_info or {}).get("region") or "",
        "platform": plat,
        "sizeBytes": total_bytes,
        "fileCount": file_count,
        "modifiedAt": modified_iso,
        "modifiedEpoch": round(newest_mtime, 3),
        "sampleFiles": sample_names,
        "gta6Editable": gta6_editable,
    }


def browse_library(
    gt_data_dir: Path | str | None = None,
    savebench_data_dir: Path | str | None = None,
    platform: str = "all",
    size_bucket: str = "all",
    sort: str = "newest",
    query: str = "",
) -> dict[str, Any]:
    """Read-only browse of GarlicTransfer's configured Saves/ and LocalFolder/."""
    gt_user_dir = Path(gt_data_dir) if gt_data_dir is not None else default_gt_data_dir()
    _, cfg = _find_gt_config(gt_user_dir)
    configured_output = (cfg.get("output") or "").strip()

    storage_root: Path | None = None
    if configured_output:
        candidate = Path(configured_output).expanduser()
        if candidate.is_dir() and not _safe_is_symlink(candidate):
            storage_root = candidate
    elif savebench_data_dir is not None:
        fallback = Path(savebench_data_dir) / "downloads"
        if fallback.is_dir() and not _safe_is_symlink(fallback):
            storage_root = fallback

    if storage_root is None:
        return {
            "configured": bool(configured_output),
            "rootPresent": False,
            "total": 0,
            "items": [],
            "counts": {"ps5": 0, "ps4": 0, "other": 0, "gta6Editable": 0},
            "note": (
                "GarlicTransfer save storage is not configured yet."
                if not configured_output
                else "Configured GarlicTransfer save storage folder does not exist."
            ),
        }

    items: list[dict[str, Any]] = []

    # Scan Saves/<accountId>/<titleId>/
    saves_dir = storage_root / "Saves"
    if saves_dir.is_dir() and not _safe_is_symlink(saves_dir):
        try:
            for account_dir in sorted(saves_dir.iterdir(), key=lambda p: p.name.lower()):
                if _safe_is_symlink(account_dir) or not account_dir.is_dir() or account_dir.name.startswith("."):
                    continue
                acct_label = _mask_account_label(account_dir.name)
                try:
                    for title_dir in sorted(account_dir.iterdir(), key=lambda p: p.name.lower()):
                        if _safe_is_symlink(title_dir) or not title_dir.is_dir() or title_dir.name.startswith("."):
                            continue
                        detected = _title_from_text([title_dir.name]) or title_dir.name
                        record = _inspect_save_dir(title_dir, storage_root, "saves", acct_label, detected)
                        if record is not None:
                            items.append(record)
                except OSError:
                    continue
        except OSError:
            pass

    # Scan LocalFolder/
    local_dir = storage_root / "LocalFolder"
    if local_dir.is_dir() and not _safe_is_symlink(local_dir):
        try:
            for child in sorted(local_dir.iterdir(), key=lambda p: p.name.lower()):
                if _safe_is_symlink(child) or child.name.startswith(".") or TEMP_FILE_RE.search(child.name):
                    continue
                if child.is_dir():
                    detected = _title_from_text([child.name])
                    record = _inspect_save_dir(child, storage_root, "localfolder", "local", detected)
                    if record is not None:
                        items.append(record)
                elif child.is_file():
                    try:
                        st = os.lstat(child)
                    except OSError:
                        continue
                    if not os.path.stat.S_ISREG(st.st_mode):
                        continue
                    detected = _title_from_text([child.name])
                    info = lookup_title(detected) if detected else None
                    plat = "ps5" if detected.startswith("PPSA") else ("ps4" if detected.startswith("CUSA") else "other")
                    gta6 = bool(detected in DEFAULT_GTA6_TITLES or "SAVEDATASARC" in child.name.upper())
                    items.append(
                        {
                            "id": f"localfolder:{child.relative_to(storage_root).as_posix()}",
                            "source": "localfolder",
                            "accountLabel": "local",
                            "titleId": detected,
                            "titleName": (info or {}).get("name") or child.name,
                            "region": (info or {}).get("region") or "",
                            "platform": plat,
                            "sizeBytes": int(st.st_size),
                            "fileCount": 1,
                            "modifiedAt": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
                            .isoformat()
                            .replace("+00:00", "Z"),
                            "modifiedEpoch": round(float(st.st_mtime), 3),
                            "sampleFiles": [child.name],
                            "gta6Editable": gta6,
                        }
                    )
        except OSError:
            pass

    counts = {
        "ps5": sum(1 for i in items if i["platform"] == "ps5"),
        "ps4": sum(1 for i in items if i["platform"] == "ps4"),
        "other": sum(1 for i in items if i["platform"] == "other"),
        "gta6Editable": sum(1 for i in items if i["gta6Editable"]),
    }

    plat_filter = str(platform or "all").strip().lower()
    if plat_filter not in ("all", "ps5", "ps4", "other"):
        plat_filter = "all"
    size_filter = str(size_bucket or "all").strip().lower()
    if size_filter not in SIZE_BUCKETS:
        size_filter = "all"
    min_b, max_b = SIZE_BUCKETS[size_filter]
    q = str(query or "").strip().lower()

    filtered = []
    for item in items:
        if plat_filter != "all" and item["platform"] != plat_filter:
            continue
        if item["sizeBytes"] < min_b:
            continue
        if max_b is not None and item["sizeBytes"] >= max_b:
            continue
        if q:
            haystack = " ".join(
                [
                    item["titleId"],
                    item["titleName"],
                    item["accountLabel"],
                    " ".join(item["sampleFiles"]),
                ]
            ).lower()
            if q not in haystack:
                continue
        filtered.append(item)

    sort_key = str(sort or "newest").strip().lower()
    if sort_key == "oldest":
        filtered.sort(key=lambda i: (i["modifiedEpoch"] or float("inf"), i["titleName"].lower()))
    elif sort_key == "name":
        filtered.sort(key=lambda i: (i["titleName"].lower(), i["titleId"]))
    elif sort_key == "largest":
        filtered.sort(key=lambda i: (-i["sizeBytes"], i["titleName"].lower()))
    else:
        filtered.sort(key=lambda i: (-i["modifiedEpoch"], i["titleName"].lower()))

    return {
        "configured": bool(configured_output),
        "rootPresent": True,
        "total": len(filtered),
        "items": filtered,
        "counts": counts,
        "note": "",
    }


# ---------------------------------------------------------------------------
# Offline PS5 error lookup
# ---------------------------------------------------------------------------
def _error_lookup_url(code: str) -> str:
    value = str(code or "").strip().upper()
    if PS5_LOOKUP_RE.fullmatch(value):
        return f"{ERROR_LOOKUP_BASE}?q={value}&platform=all"
    return ""


def _all_known_errors() -> list[dict[str, Any]]:
    return [dict(v, steps=list(v["steps"])) for v in PS5_RESULT_ERRORS.values()] + [
        dict(v, steps=list(v["steps"])) for v in PS5_KNOWN_SCENARIOS
    ]


def lookup_ps5_error(query: str = "") -> dict[str, Any]:
    """Search offline PS5 / Data Transfer error explanations."""
    q = str(query or "").strip()
    known = _all_known_errors()
    if not q:
        return {
            "query": "",
            "lookupBaseUrl": ERROR_LOOKUP_BASE,
            "matches": known,
            "lookupUrl": "",
        }

    q_up = q.upper()
    q_low = q.lower()
    matches: list[dict[str, Any]] = []
    for entry in known:
        haystack = " ".join(
            [
                entry["code"],
                entry.get("key", ""),
                entry["title"],
                entry["description"],
                " ".join(entry.get("steps", [])),
            ]
        ).lower()
        if q_low in haystack or q_up == entry.get("key", "").upper():
            matches.append(entry)

    direct_url = _error_lookup_url(q_up)
    if direct_url and not any(m["code"].upper() == q_up for m in matches):
        matches.append(
            {
                "code": q_up,
                "key": q_up,
                "category": "screen-code",
                "title": "Error code from the PS5",
                "onPs5": q_up,
                "description": (
                    f"{q_up} is the code shown by the PS5. SaveBench has no offline "
                    "entry for this specific code."
                ),
                "steps": [
                    "Open the GarlicSaves error lookup link below for details on this code.",
                    "Export a redacted diagnostic bundle if the issue keeps happening.",
                ],
                "lookupUrl": direct_url,
            }
        )

    return {
        "query": q,
        "lookupBaseUrl": ERROR_LOOKUP_BASE,
        "matches": matches,
        "lookupUrl": direct_url,
    }


def _match_error_from_message(message: str) -> dict[str, Any] | None:
    text = str(message or "")
    if not text:
        return None
    m = PS5_RESULT_RE.search(text)
    if m:
        hex_code = (m.group(1) or m.group(2) or "").lower()
        if hex_code in PS5_RESULT_ERRORS:
            entry = PS5_RESULT_ERRORS[hex_code]
            return dict(entry, steps=list(entry["steps"]))
        return {
            "code": f"Data Transfer result {hex_code}",
            "key": hex_code,
            "category": "data-transfer",
            "title": "Data Transfer refused",
            "onPs5": "",
            "description": f"The PS5 refused the Data Transfer request with result {hex_code}.",
            "steps": ["Return the PS5 to its home screen, then try again."],
            "lookupUrl": "",
        }
    if "power button step" in text.lower() or "nw-102264" in text.lower():
        return dict(PS5_KNOWN_SCENARIOS[0], steps=list(PS5_KNOWN_SCENARIOS[0]["steps"]))
    sm = PS5_SCREEN_RE.search(text)
    if sm:
        code = sm.group(1)
        return lookup_ps5_error(code)["matches"][0]
    return None


# ---------------------------------------------------------------------------
# Transfer history + safe retry guidance
# ---------------------------------------------------------------------------
def _queue_summary(queue_stats: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(queue_stats, dict) or not queue_stats:
        return {"state": "unknown", "freeQueued": None, "workersOnline": None, "cooldown": False, "reopenIn": None}
    if queue_stats.get("error"):
        return {"state": "unknown", "freeQueued": None, "workersOnline": None, "cooldown": False, "reopenIn": None}
    closed = queue_stats.get("freeQueueClosed")
    free_queued = queue_stats.get("freeQueued")
    workers = queue_stats.get("workersOnline")
    cooldown = bool(queue_stats.get("cooldown"))
    reopen_in = queue_stats.get("reopenIn")
    if closed is True:
        state = "closed" if free_queued == 0 else "full"
    elif closed is False or isinstance(free_queued, int):
        state = "cooldown" if cooldown else "open"
    else:
        state = "cooldown" if cooldown else "unknown"
    return {
        "state": state,
        "freeQueued": free_queued if isinstance(free_queued, int) and not isinstance(free_queued, bool) else None,
        "workersOnline": workers if isinstance(workers, int) and not isinstance(workers, bool) else None,
        "cooldown": cooldown,
        "reopenIn": reopen_in if isinstance(reopen_in, (int, float, str)) else None,
    }


def _retry_guidance(outcome: str, message: str, queue: dict[str, Any]) -> dict[str, Any]:
    msg = str(message or "")
    matched = _match_error_from_message(msg)
    if outcome == "done":
        return {"safeToRetry": False, "reason": "completed", "advice": "Transfer completed; no retry needed.", "errorCode": ""}
    if FREE_QUEUE_CLOSED_RE.search(msg) or queue.get("state") == "closed":
        return {
            "safeToRetry": False,
            "reason": "free_queue_closed",
            "advice": (
                "The GarlicSaves free queue is currently closed. Wait for it to reopen, "
                "or use a Priority Queue subscription or a jailbroken PS5 local oracle."
            ),
            "errorCode": "",
        }
    if FREE_QUEUE_DAILY_LIMIT_RE.search(msg):
        return {
            "safeToRetry": False,
            "reason": "daily_limit",
            "advice": (
                "Daily free-queue quota reached. Retry tomorrow or use a Priority Queue "
                "subscription or a local jailbroken PS5 oracle."
            ),
            "errorCode": "",
        }
    if queue.get("state") in ("full", "cooldown"):
        wait_hint = f" (reopen estimate: {queue['reopenIn']})" if queue.get("reopenIn") else ""
        return {
            "safeToRetry": False,
            "reason": queue["state"],
            "advice": f"Queue is temporarily {queue['state']}{wait_hint}. Wait before retrying.",
            "errorCode": "",
        }
    if matched:
        return {
            "safeToRetry": matched["key"] != "0x11",
            "reason": matched["category"],
            "advice": " ".join(matched["steps"]),
            "errorCode": matched["code"],
        }
    if outcome == "stopped":
        return {
            "safeToRetry": True,
            "reason": "stopped",
            "advice": "Transfer was stopped before completion. Return the PS5 to Data Transfer and retry when ready.",
            "errorCode": "",
        }
    return {
        "safeToRetry": True,
        "reason": "interrupted",
        "advice": "Check that PC and PS5 remain on the same LAN with ports TCP 1004-1005 and UDP 1006 open, then retry.",
        "errorCode": "",
    }


def read_transfer_history(
    gt_data_dir: Path | str | None = None,
    queue_stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Read GarlicTransfer's privacy-clean transfer-history.json with safe retry guidance."""
    gt_user_dir = Path(gt_data_dir) if gt_data_dir is not None else default_gt_data_dir()
    history_file = gt_user_dir / "transfer-history.json"
    queue = _queue_summary(queue_stats)

    raw_entries: list[dict[str, Any]] = []
    available = False
    if history_file.is_file() and not _safe_is_symlink(history_file):
        try:
            payload = json.loads(history_file.read_text(encoding="utf-8", errors="replace"))
            if isinstance(payload, dict) and isinstance(payload.get("entries"), list):
                raw_entries = [e for e in payload["entries"] if isinstance(e, dict)]
                available = True
        except Exception:
            available = False

    sanitized: list[dict[str, Any]] = []
    done_count = 0
    error_count = 0
    stopped_count = 0
    total_bytes = 0
    for entry in raw_entries[:200]:
        kind = "upload" if entry.get("kind") == "upload" else "download"
        outcome = entry.get("outcome") if entry.get("outcome") in ("done", "error", "stopped") else "done"
        raw_message = str(entry.get("message") or "")
        if outcome == "done":
            done_count += 1
            last_stage = "completed"
        elif outcome == "stopped":
            stopped_count += 1
            last_stage = "stopped"
        else:
            error_count += 1
            last_stage = "power_step_failed" if "power" in raw_message.lower() else "failed"

        byte_count = entry.get("bytes")
        clean_bytes = int(byte_count) if isinstance(byte_count, (int, float)) and byte_count >= 0 else 0
        total_bytes += clean_bytes
        seconds = entry.get("seconds")
        clean_seconds = max(0, int(round(seconds))) if isinstance(seconds, (int, float)) else 0
        count = entry.get("count")
        clean_count = max(0, int(count)) if isinstance(count, (int, float)) else 0
        names = [
            redact_text(str(n))[:120]
            for n in (entry.get("names") if isinstance(entry.get("names"), list) else [])[:50]
            if str(n).strip()
        ]
        guidance = _retry_guidance(outcome, raw_message, queue)
        sanitized.append(
            {
                "kind": kind,
                "outcome": outcome,
                "started": str(entry.get("started") or "")[:40],
                "finished": str(entry.get("finished") or "")[:40],
                "seconds": clean_seconds,
                "count": clean_count,
                "bytes": clean_bytes,
                "names": names,
                "message": redact_text(raw_message)[:200],
                "lastCompletedStage": last_stage,
                "retryGuidance": guidance,
            }
        )

    latest_guidance = sanitized[0]["retryGuidance"] if sanitized else _retry_guidance("stopped", "", queue)
    return {
        "available": available,
        "entries": sanitized,
        "totals": {
            "total": len(sanitized),
            "done": done_count,
            "error": error_count,
            "stopped": stopped_count,
            "bytes": total_bytes,
        },
        "queueState": queue,
        "retryGuidance": latest_guidance,
        "note": "" if available else "No GarlicTransfer history file found yet.",
    }


# ---------------------------------------------------------------------------
# Redaction & Diagnostic ZIP export
# ---------------------------------------------------------------------------
def redact_text(text: str, extra_names: list[str] | None = None, mask: str = "[hidden]") -> str:
    """Redact personal paths, IPs, emails, 12/16-hex IDs, worker keys/tokens, and optional names."""
    value = str(text or "")
    if not value:
        return ""
    pattern = _BASE_REDACT_RE
    if extra_names:
        filtered = sorted(
            {
                str(n).strip()
                for n in extra_names
                if len(str(n).strip()) >= 3 and str(n).strip().lower() not in _COMMON_NAMES
            },
            key=len,
            reverse=True,
        )
        if filtered:
            extras = [rf"(?<![\w]){re.escape(name)}(?![\w])" for name in filtered]
            pattern = re.compile("(?:" + "|".join(_REDACT_PATTERNS + extras) + ")", re.UNICODE)
    return pattern.sub(mask, value)


def _redact_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        return [_redact_obj(item) for item in obj]
    if isinstance(obj, dict):
        return {str(k): _redact_obj(v) for k, v in obj.items()}
    return obj


def _sanitized_settings(cfg: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in SETTING_KEYS:
        if key not in cfg:
            continue
        raw = cfg[key]
        if key in ("youtubeMode", "useRemoteOracle", "rememberPairing"):
            out[key] = raw.lower() == "true"
        elif key in ("hardware", "sourcePort", "dataPort", "discoveryPort"):
            try:
                out[key] = int(raw)
            except ValueError:
                out[key] = redact_text(raw)
        else:
            out[key] = redact_text(raw)
    return out


def build_diagnostic_zip(
    data_dir: Path | str,
    gt_data_dir: Path | str | None = None,
    queue_stats: dict[str, Any] | None = None,
    app_version: str = "",
    gt_root: Path | str | None = None,
) -> bytes:
    """Build a privacy-clean diagnostic ZIP (NO saves, keys, account IDs, or personal paths)."""
    data_path = Path(data_dir)
    gt_user_dir = Path(gt_data_dir) if gt_data_dir is not None else default_gt_data_dir()
    gt_path = Path(gt_root) if gt_root is not None else (ROOT.parent / "GarlicTransfer-upstream")
    _, cfg = _find_gt_config(gt_user_dir, gt_path)

    # Extra known names from config (never emit raw values anywhere)
    extra_names = [
        cfg.get("userName", ""),
        cfg.get("authorizedUser", ""),
        cfg.get("uploadDisplayName", ""),
        cfg.get("installationId", ""),
        cfg.get("workerKey", ""),
        cfg.get("userId", ""),
    ]

    readiness = _redact_obj(check_readiness(data_path, gt_path, gt_user_dir))
    history = _redact_obj(read_transfer_history(gt_user_dir, queue_stats))
    queue = _redact_obj(_queue_summary(queue_stats))
    safe_settings = _sanitized_settings(cfg)
    now = datetime.now(timezone.utc)

    report_lines = [
        "SaveBench diagnostic report",
        f"Created: {now.isoformat().replace('+00:00', 'Z')}",
        f"App version: {app_version or 'unknown'}",
        "",
        "[System]",
        f"OS: {platform_mod.system()} {platform_mod.release()} ({platform_mod.machine()})",
        f"Python: {platform_mod.python_version()}",
        "",
        "[Readiness]",
        f"Ready: {'yes' if readiness.get('ready') else 'no'} (status: {readiness.get('status')})",
        *[f"- {c['id']}: {c['status']} — {c['title']}" for c in readiness.get("checks", [])],
        "",
        "[GarlicTransfer Settings (allowlisted)]",
        *([f"{k}: {json.dumps(v)}" for k, v in safe_settings.items()] or ["(no config.ini settings present)"]),
        "",
        "[Queue Summary]",
        f"State: {queue.get('state')}, freeQueued: {queue.get('freeQueued')}, workersOnline: {queue.get('workersOnline')}",
        "",
        "[Transfer History Summary]",
        (
            f"Available: {'yes' if history.get('available') else 'no'}, "
            f"total: {history['totals']['total']}, done: {history['totals']['done']}, "
            f"error: {history['totals']['error']}, stopped: {history['totals']['stopped']}"
        ),
        "",
        "[Privacy Guarantee]",
        "No save files, worker keys, pairing files, account IDs, console IDs, IP addresses, emails, or personal paths are included.",
    ]
    report_text = redact_text("\n".join(report_lines), extra_names=extra_names) + "\n"
    readiness_json = redact_text(json.dumps(readiness, indent=2) + "\n", extra_names=extra_names)
    history_json = redact_text(json.dumps(history, indent=2) + "\n", extra_names=extra_names)
    queue_json = redact_text(json.dumps(queue, indent=2) + "\n", extra_names=extra_names)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("report.txt", report_text.encode("utf-8"))
        zf.writestr("readiness.json", readiness_json.encode("utf-8"))
        zf.writestr("history.json", history_json.encode("utf-8"))
        zf.writestr("queue.json", queue_json.encode("utf-8"))
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Optional read-only DDP PS5 discovery
# ---------------------------------------------------------------------------
def _parse_ddp_response(response: bytes, address: tuple[str, int]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in response.splitlines():
        if b":" in line:
            key, value = line.split(b":", 1)
            fields[key.decode("utf-8", errors="ignore").strip()] = value.decode("utf-8", errors="ignore").strip()
    return {
        "host": address[0],
        "name": fields.get("host-name", "PS5"),
        "type": fields.get("host-type", "PS5"),
        "hostId": fields.get("host-id", ""),
        "firmware": fields.get("system-version", "unknown"),
        "requestPort": fields.get("host-request-port", ""),
        "network": fields.get("host-network", ""),
    }


def discover_ps5(timeout: float = 2.0, port: int = 1006) -> dict[str, Any]:
    """Optional read-only DDP SRCH discovery on the local LAN."""
    try:
        dur = max(0.2, min(float(timeout), 5.0))
    except (TypeError, ValueError):
        dur = 2.0
    consoles: dict[str, dict[str, str]] = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setblocking(False)
        sock.sendto(DDP_SRCH, ("255.255.255.255", int(port)))
        deadline = time.monotonic() + dur
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            readable, _, _ = select.select([sock], [], [], min(0.2, remaining))
            if not readable:
                continue
            while time.monotonic() < deadline:
                try:
                    data, addr = sock.recvfrom(4096)
                except BlockingIOError:
                    break
                except OSError as exc:
                    if exc.errno not in UDP_RESET_ERRORS and getattr(exc, "winerror", None) != 10054:
                        raise
                    break
                if data.startswith(b"HTTP/1.1"):
                    consoles[addr[0]] = _parse_ddp_response(data, addr)
    except OSError as exc:
        return {
            "consoles": list(consoles.values()),
            "error": redact_text(str(exc)),
            "hint": "Allow Local Network / UDP 1006 broadcast access and ensure PC and PS5 share the same LAN.",
        }
    finally:
        sock.close()

    return {
        "consoles": list(consoles.values()),
        "error": "",
        "hint": "" if consoles else "No PS5 responded. Make sure the console is awake on the same router without a VPN.",
    }


# ---------------------------------------------------------------------------
# Request dispatcher for engine/sb_api.py
# ---------------------------------------------------------------------------
def _q(query: dict[str, Any] | None, key: str, default: str = "") -> str:
    if not isinstance(query, dict) or key not in query:
        return default
    val = query[key]
    if isinstance(val, (list, tuple)):
        return str(val[0]) if val else default
    return str(val) if val is not None else default


def _parse_json_body(body: bytes | dict[str, Any]) -> dict[str, Any]:
    if isinstance(body, dict):
        return body
    if not body:
        return {}
    return json.loads(bytes(body).decode("utf-8"))


def handle_request(
    method: str,
    subpath: str,
    query: dict[str, Any] | None = None,
    body: bytes | dict[str, Any] = b"",
    ctx: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any] | tuple[bytes, str, str]]:
    """Dispatch transfer API requests mounted by ``engine/sb_api.py``.

    Supported subpaths:
      - ``GET  titles``             (?id=... or ?q=...&platform=all|ps4|ps5&limit=25)
      - ``POST preflight``          (raw ZIP bytes, or JSON {dataBase64, filename})
      - ``GET  readiness``          (optional ?ports=1004,1005,1006)
      - ``GET  library``            (?platform=all&size=all&sort=newest&q=)
      - ``GET  errors``             (?q=...)
      - ``GET  history``            (reads transfer-history.json + retry guidance)
      - ``POST|GET discover``       (?timeout=2.0)
      - ``POST|GET diagnostics/export`` (returns (zip_bytes, 'application/zip', filename))
    """
    m = str(method or "GET").upper()
    route = str(subpath or "").strip("/")
    c = ctx if isinstance(ctx, dict) else {}
    data_dir = Path(c.get("data_dir") or (ROOT / "data"))
    gt_root = Path(c.get("gt_root") or (ROOT.parent / "GarlicTransfer-upstream"))
    gt_data_dir = Path(c["gt_data_dir"]) if c.get("gt_data_dir") is not None else default_gt_data_dir()
    queue_stats = c.get("queue_stats") if isinstance(c.get("queue_stats"), dict) else None
    app_version = str(c.get("app_version") or "")

    try:
        if route == "titles":
            if m != "GET":
                return 405, {"error": f"Method {m} not allowed for titles"}
            title_id = _q(query, "id")
            if title_id:
                hit = lookup_title(title_id)
                return (200, {"title": hit}) if hit else (404, {"error": f"Title not found: {title_id}", "title": None})
            q = _q(query, "q")
            plat = _q(query, "platform", "all")
            limit = int(_q(query, "limit", "25") or "25")
            results = search_titles(q, platform=plat, limit=limit)
            return 200, {"query": q, "platform": plat, "count": len(results), "results": results}

        if route == "preflight":
            if m != "POST":
                return 405, {"error": f"Method {m} not allowed for preflight"}
            if isinstance(body, dict):
                if body.get("dataBase64"):
                    raw = base64.b64decode(str(body["dataBase64"]), validate=True)
                    fname = str(body.get("filename") or _q(query, "filename", "save.zip"))
                    return 200, preflight_zip_bytes(raw, filename=fname)
                if body.get("path") and c.get("allow_local_path"):
                    return 200, preflight_zip_path(Path(str(body["path"])))
                return 400, {"error": "Provide raw ZIP bytes or JSON {dataBase64, filename}."}
            raw_bytes = bytes(body or b"")
            if raw_bytes.startswith(b"{") and not raw_bytes.startswith(b"PK"):
                parsed = _parse_json_body(raw_bytes)
                if parsed.get("dataBase64"):
                    raw = base64.b64decode(str(parsed["dataBase64"]), validate=True)
                    fname = str(parsed.get("filename") or _q(query, "filename", "save.zip"))
                    return 200, preflight_zip_bytes(raw, filename=fname)
                if parsed.get("path") and c.get("allow_local_path"):
                    return 200, preflight_zip_path(Path(str(parsed["path"])))
                return 400, {"error": "Provide raw ZIP bytes or JSON {dataBase64, filename}."}
            fname = str(c.get("filename") or _q(query, "filename", "save.zip"))
            return 200, preflight_zip_bytes(raw_bytes, filename=fname)

        if route == "readiness":
            if m != "GET":
                return 405, {"error": f"Method {m} not allowed for readiness"}
            ports_arg = _q(query, "ports")
            if ports_arg:
                parsed_ports = tuple(int(p.strip()) for p in ports_arg.split(",") if p.strip())
                if any(p <= 0 or p > 65535 for p in parsed_ports):
                    return 400, {"error": "Ports must be between 1 and 65535."}
            else:
                parsed_ports = tuple(c.get("ports") or DEFAULT_PORTS)
            return 200, check_readiness(data_dir, gt_root, gt_data_dir=gt_data_dir, ports=parsed_ports)

        if route == "library":
            if m != "GET":
                return 405, {"error": f"Method {m} not allowed for library"}
            plat = _q(query, "platform", "all")
            size_bucket = _q(query, "size") or _q(query, "size_bucket", "all")
            sort = _q(query, "sort", "newest")
            q = _q(query, "q")
            return 200, browse_library(
                gt_data_dir=gt_data_dir,
                savebench_data_dir=data_dir,
                platform=plat,
                size_bucket=size_bucket,
                sort=sort,
                query=q,
            )

        if route == "errors":
            if m != "GET":
                return 405, {"error": f"Method {m} not allowed for errors"}
            return 200, lookup_ps5_error(_q(query, "q"))

        if route == "history":
            if m != "GET":
                return 405, {"error": f"Method {m} not allowed for history"}
            return 200, read_transfer_history(gt_data_dir=gt_data_dir, queue_stats=queue_stats)

        if route == "discover":
            if m not in ("GET", "POST"):
                return 405, {"error": f"Method {m} not allowed for discover"}
            timeout = float(_q(query, "timeout", "2.0") or "2.0")
            if m == "POST" and body:
                parsed = _parse_json_body(body)
                if "timeout" in parsed:
                    timeout = float(parsed["timeout"])
            return 200, discover_ps5(timeout=timeout)

        if route == "diagnostics/export":
            if m not in ("GET", "POST"):
                return 405, {"error": f"Method {m} not allowed for diagnostics/export"}
            zip_bytes = build_diagnostic_zip(
                data_dir=data_dir,
                gt_data_dir=gt_data_dir,
                queue_stats=queue_stats,
                app_version=app_version,
                gt_root=gt_path,
            )
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H-%M")
            return 200, (zip_bytes, "application/zip", f"SaveBench-diagnostics-{stamp}.zip")

        return 404, {"error": f"Unknown transfer endpoint: {route}"}
    except (ValueError, json.JSONDecodeError, binascii.Error) as exc:
        return 400, {"error": str(exc)}

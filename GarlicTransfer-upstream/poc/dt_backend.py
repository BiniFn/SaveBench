#!/usr/bin/env python3
import hashlib
import ipaddress
import json
import os
import re
import socket
import sqlite3
import struct
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

import psutil

from poc.dt_layout import metadata_file, profile_root, manifest_paths, root_manifest, existing_payload, user_registry_file
from poc.dt_download import ACCOUNT_REGISTRY, DtChannel, discovery_versions, download_entry, download_metadata, launch_console, read_user_registry
from poc.dt_metadata import optional_save_identity
from poc.dt_ppr_power import CAPTURED_BODY

# The legacy captured identity carries its own console's account hash and host ID,
# so only that console can ever accept it.  Derived from the template rather than
# hardcoded so the two cannot drift apart.
LEGACY_BODY_HOST_ID = CAPTURED_BODY[32:38].hex().upper()


def emit(kind, **values):
    print(json.dumps({"type": kind, **values}), flush=True)


def registry_text(value):
    text = value.rstrip(b"\0")
    return bool(text) and all(0x20 <= byte < 0x7F for byte in text)


def save_user_registry(data, output, user_ids=None):
    if user_ids is None:
        with closing(sqlite3.connect(metadata_file(output))) as db:
            user_ids = [row[0] for row in db.execute("SELECT user_id FROM user_info_tbl ORDER BY user_id")]
    values = {}
    problem = None
    data.sock.settimeout(15)
    try:
        for user_id in user_ids:
            for key, value_type, size in ACCOUNT_REGISTRY:
                value = read_user_registry(data, user_id, key, value_type, size)
                if value is not None and registry_text(value):
                    values.setdefault(f"{user_id:08x}", {})[f"{key:#x}"] = value.hex()
    except Exception as exc:
        problem = type(exc).__name__
    finally:
        data.sock.settimeout(310)
    path = user_registry_file(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(values, indent=2) + "\n")
    for key, _, _ in ACCOUNT_REGISTRY:
        found = sum(f"{key:#x}" in keys for keys in values.values())
        emit("log", message=f"Account registry value {key:#x}: the PS5 gave it for {found} of {len(user_ids)} users"
                            + (f" ({problem})" if problem else ""))


def entry_kind(path, target_type):
    if target_type == 3:
        return "save"
    if target_type == 1 and path.startswith("/user/app/"):
        return "app"
    if target_type == 0:
        return "profile"
    if target_type == 2:
        return "media"
    return "other"


# Function = IPv6 Policy
def native_ipv6_disabled():
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters",
                            0, winreg.KEY_QUERY_VALUE) as key:
            value, _ = winreg.QueryValueEx(key, "DisabledComponents")
    except FileNotFoundError:
        return False
    if not isinstance(value, int):
        raise ValueError("Windows IPv6 policy is unreadable")
    return bool(value & 0x10)


# Function = Transfer Network
def resolve_transfer_network(options):
    resolved = dict(options)
    if options.get("preferIpv6") != "auto":
        return resolved
    resolved["preferIpv6"] = False
    try:
        client = str(options.get("clientHost", ""))
        address = ipaddress.ip_address(client.split("%", 1)[0])
        if address.version == 6:
            resolved["preferIpv6"] = True
        else:
            if native_ipv6_disabled():
                emit("log", message="Automatic channel: IPv6 is disabled in Windows; using IPv4.")
                return resolved
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect((client, 1004))
                local = ipaddress.ip_address(probe.getsockname()[0])
            stats = psutil.net_if_stats()
            for name, addresses in psutil.net_if_addrs().items():
                if not any(item.family == socket.AF_INET
                           and ipaddress.ip_address(item.address.split("%", 1)[0]) == local
                           for item in addresses):
                    continue
                if not getattr(stats.get(name), "isup", False):
                    emit("log", message=f"Automatic channel: adapter {name} is not active; using IPv4.")
                    return resolved
                for item in addresses:
                    if item.family != socket.AF_INET6:
                        continue
                    value, _, zone = item.address.partition("%")
                    if not ipaddress.ip_address(value).is_link_local:
                        continue
                    try:
                        index = int(zone) if zone.isdigit() else socket.if_nametoindex(name)
                    except (AttributeError, OSError, ValueError):
                        continue
                    if not 0 < index <= 0xffffffff:
                        continue
                    try:
                        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as ipv6_probe:
                            ipv6_probe.bind((value, 0, 0, index))
                    except OSError:
                        continue
                    resolved.update(preferIpv6=True, interface=str(index))
                    emit("log", message=f"Automatic channel: IPv6 is available on {name}.")
                    break
                if not resolved["preferIpv6"]:
                    emit("log", message=f"Automatic channel: IPv6 is unavailable on {name}; using IPv4.")
                break
            else:
                emit("log", message="Automatic channel: the PS5 adapter could not be identified; using IPv4.")
    except (OSError, ValueError, AttributeError, RuntimeError, ImportError, psutil.Error) as error:
        resolved["preferIpv6"] = False
        emit("log", message=f"Automatic channel: adapter detection failed; using IPv4. {error}")
    if resolved["preferIpv6"]:
        resolved.update(skipLaunch=False, skipPower=False)
    return resolved


def channel_host(client, interface, response, prefer_ipv6=False):
    if ":" in client:
        return client
    if prefer_ipv6:
        for line in response.splitlines():
            if line.startswith(b"host-address:"):
                address = ipaddress.IPv6Address(bytes.fromhex(line.split(b":", 1)[1].decode()))
                if address.ipv4_mapped:
                    return client
                if not address.is_link_local:
                    return address.compressed
                scope = str(interface or "").strip()
                if not scope:
                    return client
                if not scope.isdigit():
                    try:
                        scope = str(socket.if_nametoindex(scope))
                    except (AttributeError, OSError):
                        return client
                if int(scope) <= 0:
                    return client
                return f"{address.compressed}%{scope}"
    return client


DATA_PORT_WAIT_SECONDS = 120


def open_data_channel(host, client, oracle_host, oracle_port, protocol_version,
                      wait_seconds=DATA_PORT_WAIT_SECONDS):
    """Open the 1005 data channel after Data Transfer approval.

    A 14.23 console accepted the command channel on its link-local IPv6
    address but only listened for the data channel on IPv4, and the data
    port can still be closed while the console shows "Preparing". Try the
    selected channel host first, then the IPv4 address, until the port opens.
    """
    candidates = [host] if host == client else [host, client]
    deadline = time.monotonic() + wait_seconds
    while True:
        for candidate in candidates:
            try:
                channel = DtChannel(candidate, 1005, oracle_host, oracle_port, version=protocol_version)
            except ConnectionRefusedError:
                continue
            if candidate != host:
                emit("log", message="Data channel refused over IPv6; using IPv4.")
            return channel
        if time.monotonic() >= deadline:
            raise ConnectionRefusedError(f"data port 1005 refused on {', '.join(candidates)}")
        emit("log", message="Data port not open yet; retrying.")
        time.sleep(2)


def discovery_host_id(response):
    for line in response.splitlines():
        if line.startswith(b"host-id:"):
            return line.split(b":", 1)[1].decode().strip()
    return None


def hardware_id(options, response):
    requested = int(options.get("hardware", 0))
    if requested:
        return requested
    host_id = discovery_host_id(response)
    if host_id:
        # Per-console hardware IDs observed so far.  The captured template's own
        # console needs 2; note that a 14.22 shellcore only accepts 1 or 3, so 2
        # implies the 13.60 check is looser than the 14.x one.
        return 2 if host_id == LEGACY_BODY_HOST_ID else 3
    return 3


def power_request_prefix(account_id, metadata_path=None, prefix_path=None):
    """Hash the console owner's 8-byte PSN account ID for the 0x91 request.

    The UI sends a decimal string because JavaScript numbers cannot represent
    every 64-bit account ID exactly. A prior per-console metadata database can
    supply the same ID as a 16-character big-endian hex UUID.
    """
    if account_id is not None and str(account_id).strip():
        value = str(account_id).strip()
        if not re.fullmatch(r"[0-9]+", value):
            raise ValueError("accountId must be an unsigned decimal PSN account ID")
        number = int(value, 10)
        if not 0 <= number < 1 << 64:
            raise ValueError("accountId is outside the unsigned 64-bit range")
        raw = number.to_bytes(8, "big")
    elif prefix_path:
        with Path(prefix_path).open("rb") as stream:
            prefix = stream.read(33)
        if len(prefix) != 32:
            raise ValueError("paired power-request prefix must be exactly 32 bytes")
        return prefix
    elif metadata_path is not None and metadata_path.is_file():
        from poc.dt_console_manifest import is_console_manifest, load_console_manifest
        if is_console_manifest(metadata_path):
            document = load_console_manifest(metadata_path)
            rows = [(profile.get("userInfo", {}).get("uuid"),) for profile in document["users"].values()
                    if profile.get("userInfo", {}).get("target_owner") == 1
                    and profile.get("userInfo", {}).get("online_user") == 1]
            rows = list(dict.fromkeys(rows))
        else:
            with closing(sqlite3.connect(metadata_path)) as db:
                rows = db.execute(
                    "SELECT DISTINCT uuid FROM user_info_tbl "
                    "WHERE target_owner = 1 AND online_user = 1"
                ).fetchall()
        if len(rows) != 1 or not isinstance(rows[0][0], str) or not re.fullmatch(r"[0-9a-fA-F]{16}", rows[0][0]):
            raise ValueError("metadata.db needs exactly one online target owner with a 16-digit UUID")
        raw = bytes.fromhex(rows[0][0])
    else:
        return None
    return hashlib.sha256(raw).digest()


def build_power_request_body(firmware_version, hardware, host_id_hex, prefix):
    body = bytearray(CAPTURED_BODY)
    if prefix is not None:
        if len(prefix) != 32:
            raise ValueError("power request prefix must be 32 bytes")
        body[:32] = prefix
    if host_id_hex and len(host_id_hex) == 12:
        body[32:38] = bytes.fromhex(host_id_hex)
    struct.pack_into("<I", body, 44, hardware)
    # Observed in console-generated 14.22+ requests; older templates use 0x282.
    if firmware_version >= 0x14220000:
        struct.pack_into("<I", body, 48, 0x284)
    struct.pack_into("<I", body, 76, firmware_version)
    struct.pack_into("<I", body, 84, firmware_version)
    return bytes(body)


def disconnect_console(command):
    emit("log", message="Sending DisconnectPS5; the console will reboot")
    sub = command.request(0x94, struct.pack("<Q", 0))
    try:
        result, _ = command.response(0x94, sub)
    except (EOFError, ConnectionResetError):
        result = 0
    if result != 0:
        raise RuntimeError(f"DisconnectPS5 failed with result {result:#x}")


def index_downloaded_manifests(output):
    """Build downloaded-save index."""
    from poc.dt_console_manifest import is_console_manifest, manifest_inventory
    if is_console_manifest(output):
        return {optional_save_identity(item["path"]) for entry in manifest_inventory(output)["entries"]
                for item in entry["files"]}
    combined = {}
    downloaded = set()
    for manifest_path in manifest_paths(output):
        if not manifest_path.parent.name.isdigit():
            continue
        try:
            entry_id = int(manifest_path.parent.name)
            manifest = json.loads(manifest_path.read_text())
            entry = manifest.get(str(entry_id), {})
            files = entry.get("files", manifest.get("files", []))
            final_header = entry.get("final_header")
            if not files or not final_header:
                continue
            if not all(item.get("header") and existing_payload(output, entry_id, item) is not None
                       for item in files):
                continue
            combined[str(entry_id)] = {"files": files, "final_header": final_header}
            identity = optional_save_identity(files[0]["path"])
            if identity is not None:
                downloaded.add(identity)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    combined_path = root_manifest(output, for_write=True)
    combined_path.parent.mkdir(parents=True, exist_ok=True)
    combined_path.write_text(json.dumps(combined, indent=2) + "\n")
    return downloaded


# Function = Download Session
def download(options):
    if not options.get("consoleManifest"):
        return download_session(options)
    from poc.dt_console_manifest import CONSOLE
    console_id = str(options.get("hostId", "")).strip().upper()
    if not CONSOLE.fullmatch(console_id) or not options.get("libraryRoot"):
        raise ValueError("Choose a console with a valid Console ID and a library folder.")
    root = Path(options["libraryRoot"]).expanduser()
    handle = root / "Transfer-Metadata" / console_id
    session_root = os.environ.get("DT_DOWNLOAD_SESSION_ROOT") or None
    if session_root:
        session_root = Path(session_root)
        if not session_root.is_absolute() or session_root.is_symlink() or not session_root.is_dir():
            raise ValueError("The download session folder is unavailable.")
    with tempfile.TemporaryDirectory(prefix="garlic-download-", dir=session_root) as temporary:
        configured = {**options, "output": temporary, "_consoleHandle": str(handle)}
        return download_session(configured)


# Function = Download Mapping
def console_download_ids(handle, rows):
    from poc.dt_console_manifest import load_console_manifest, manifest_inventory, stable_save_id
    document = load_console_manifest(handle)
    completed = {entry["id"] for entry in manifest_inventory(handle)["entries"]}
    result = {}
    for entry_id, source_path, _, target_type in rows:
        if target_type != 3:
            continue
        parts = source_path.strip("/").split("/")
        if len(parts) < 5 or parts[3] not in ("savedata", "savedata_prospero"):
            continue
        account_id = document["users"].get(parts[2].lower(), {}).get("accountId")
        if not account_id:
            continue
        stable_id = stable_save_id(account_id, parts[4].upper(), parts[3])
        if stable_id in completed:
            result[entry_id] = stable_id
    return result


# Function = Console Download
def download_session(options):
    options = resolve_transfer_network(options)
    oracle_host = options["oracleHost"]
    oracle_port = int(options.get("oraclePort", 9022))
    client = options["clientHost"]
    output = Path(options["output"]).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    manifest_handle = Path(options["_consoleHandle"]) if options.get("_consoleHandle") else None

    emit("status", step=1, message="Discovering the client console.")
    skip_launch = options.get("skipLaunch", False) and not options.get("preferIpv6", False)
    response = launch_console(client, skip_launch=skip_launch)
    if manifest_handle is not None and (discovery_host_id(response) or "").upper() != manifest_handle.name:
        raise RuntimeError("Selected console identity changed; discover the PS5 again.")
    host = channel_host(client, options["interface"], response, options.get("preferIpv6", False))
    if options.get("preferIpv6", False) and ":" not in client and host == client:
        emit("log", message="IPv6 channel unavailable for this console or interface; using IPv4.")
    protocol_version, firmware_version = discovery_versions(response)
    if options.get("approvalPrefixPath"):
        expected_host_id = str(options.get("hostId", ""))
        expected_version = str(options.get("systemVersion", ""))
        actual_host_id = discovery_host_id(response)
        if (not actual_host_id or actual_host_id.lower() != expected_host_id.lower()
                or f"{firmware_version:08x}" != expected_version.lower()):
            raise RuntimeError("Selected console identity changed; discover and pair it again")
    emit("log", message=f"Encrypted channel: {host}")
    emit("log", message=f"Protocol version: {protocol_version:#x}; body firmware: {firmware_version:#x}")

    command = None
    data = None
    try:
        if options.get("skipPower", False):
            emit("log", message="Reusing Data Transfer approval; no power request needed")
        else:
            emit("status", step=2, message="Approving Data Transfer. Press the CLIENT power button if asked.")
            # The account hash is SHA-256 of the owner's 8-byte PSN account ID and is
            # firmware-independent: shellcore's GetExistedAuthAccount compares it the
            # same way on 13.60 and 14.22, and answers 0x11 "Request User is not
            # exist." when it matches nobody.  So compute it for every firmware, not
            # only 14.22 - otherwise every other console silently falls back to the
            # captured template's account and is rejected with 0x11.
            prior_profile = manifest_handle / "manifest.json" if manifest_handle is not None else metadata_file(output)
            prefix = power_request_prefix(options.get("accountId"), prior_profile,
                                          options.get("approvalPrefixPath"))
            host_id_hex = discovery_host_id(response)
            if prefix is None and (host_id_hex or "").upper() != LEGACY_BODY_HOST_ID:
                raise RuntimeError(
                    "this console needs its owner's PSN account ID for the first browse: the "
                    f"legacy captured identity belongs to {LEGACY_BODY_HOST_ID}, not to "
                    f"{host_id_hex}. Enter the decimal account ID, select a PS4 USB backup, "
                    "or pair through the PS5 Data Transfer menu."
                )
            if prefix is not None:
                source = ("PSN account ID" if str(options.get("accountId", "")).strip() else
                          "paired console" if options.get("approvalPrefixPath") else "prior metadata")
                emit("log", message=f"Power request identity: {source}")
            else:
                emit("log", message="Power request identity: legacy captured template "
                                    f"(only accepted by {LEGACY_BODY_HOST_ID})")
            hardware = hardware_id(options, response)
            emit("log", message=f"Power request hardware ID: {hardware}")
            body = build_power_request_body(
                firmware_version, hardware, host_id_hex, prefix,
            )
            command = DtChannel(host, 1004, oracle_host, oracle_port, version=protocol_version)
            sub = command.request(0x91, body)
            result, _ = command.response(0x91, sub)
            if result == 33:
                emit("powerRequired", message="Press power button until it beeps and release")
                emit("status", step=2, message="Briefly press the CLIENT console power button now.")
                result, _ = command.response(0x91, sub)
            if result == 0x17:
                raise RuntimeError(
                    "client rejected Data Transfer with a hardware mismatch (0x17). "
                    f"Power request used hardware ID {hardware}; set Client hardware ID manually to 1, 2, or 3 to match the target."
                )
            if result != 0:
                message, stored_pairing_refused = approval_rejection(result, prefix, options)
                if stored_pairing_refused:
                    # Let the app forget this pairing and pair again.
                    emit("pairingRejected", result=result,
                         message="The PS5 refused the saved pairing.")
                raise RuntimeError(message)

        emit("status", step=3, message="Downloading save metadata.")
        data = open_data_channel(host, client, oracle_host, oracle_port, protocol_version)
        download_metadata(data, output)
        with closing(sqlite3.connect(metadata_file(output))) as db:
            rows = db.execute(
                "SELECT id, path, actual_size, target_type FROM dir_entry_info_tbl ORDER BY id"
            ).fetchall()
            users = [
                {
                    "id": f"{user_id:08x}",
                    "name": user_name or login_id or online_id or f"{user_id:08x}",
                }
                for user_id, user_name, login_id, online_id in db.execute(
                    "SELECT user_id, user_name, login_id, online_id FROM user_info_tbl ORDER BY user_name"
                )
            ]
            user_ids = [row[0] for row in db.execute("SELECT user_id FROM user_info_tbl ORDER BY user_id")]
        save_user_registry(data, output, user_ids)
        library_ids = {}
        if manifest_handle is not None:
            from poc.dt_console_manifest import capture_console_manifest, manifest_users
            capture_console_manifest(manifest_handle, metadata_file(output),
                                     json.loads(user_registry_file(output).read_text()))
            users = manifest_users(manifest_handle)
            library_ids = console_download_ids(manifest_handle, rows)
        downloaded_ids = index_downloaded_manifests(manifest_handle or output)
        entries = []
        for entry_id, path, size, target_type in rows:
            parts = path.strip("/").split("/")
            kind = entry_kind(path, target_type)
            entries.append({
                "id": entry_id,
                "title": Path(path.rstrip("/")).name,
                "kind": kind,
                "owner": parts[2] if kind == "save" and len(parts) > 2 else "console",
                "size": size,
                "downloaded": kind == "save" and (entry_id in library_ids if manifest_handle is not None
                                                     else optional_save_identity(path, is_directory=True) in downloaded_ids),
                **({"libraryEntryId": library_ids[entry_id]} if entry_id in library_ids else {}),
            })
        emit("entries", entries=entries, users=users)
        if options.get("metadataOnly"):
            disconnected = command is not None
            if command is not None:
                disconnect_console(command)
            emit(
                "done",
                message=(f"Metadata ready in {manifest_handle or output}; found {len(library_ids) if manifest_handle is not None else len(downloaded_ids)} previously downloaded saves. "
                         + ("Console is rebooting." if disconnected else "Existing Data Transfer approval remains active.")),
                metadataOnly=True,
                consoleDisconnected=disconnected,
                users=users,
            )
            return

        def select_rows(entry_ids):
            requested_ids = {int(value) for value in entry_ids}
            available_ids = {row[0] for row in rows}
            missing_ids = requested_ids - available_ids
            if missing_ids:
                raise RuntimeError(f"save entries are not present on this console: {sorted(missing_ids)}")
            selected_rows = [row for row in rows if row[0] in requested_ids]
            if not selected_rows:
                raise RuntimeError("select at least one save entry to download")
            return selected_rows

        def download_rows(selected_rows):
            # Function = File Progress
            def file_progress(progress):
                emit("file-progress", **progress)

            for index, (entry_id, path, _, target_type) in enumerate(selected_rows, 1):
                emit("status", step=4, message=f"Downloading entry {entry_id} ({index}/{len(selected_rows)}).",
                     progress={"entryId": entry_id, "current": index, "total": len(selected_rows)})
                if manifest_handle is not None and entry_kind(path, target_type) == "save":
                    from poc.dt_console_manifest import publish_save
                    with tempfile.TemporaryDirectory(prefix="save-", dir=output) as save_stage:
                        download_entry(data, entry_id, save_stage, on_progress=file_progress)
                        publish_save(manifest_handle, save_stage, entry_id,
                                     on_warning=lambda message: emit("log", message=f"[cleanup] {message}"))
                elif manifest_handle is not None:
                    import shutil
                    from poc.dt_console_manifest import library_root
                    legacy_output = library_root(manifest_handle) / manifest_handle.name
                    legacy_metadata = metadata_file(legacy_output, for_write=True)
                    legacy_metadata.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(metadata_file(output), legacy_metadata)
                    shutil.copyfile(user_registry_file(output), user_registry_file(legacy_output))
                    download_entry(data, entry_id, legacy_output, package_only=path.startswith("/user/app/"), on_progress=file_progress)
                    index_downloaded_manifests(legacy_output)
                else:
                    download_entry(data, entry_id, output, package_only=path.startswith("/user/app/"), on_progress=file_progress)
            index_downloaded_manifests(manifest_handle or output)

        if options.get("waitForSelection"):
            emit("ready", message="Select saves to download on the open Data Transfer session", users=users)
            for line in sys.stdin:
                if not line.strip():
                    continue
                request = json.loads(line)
                if request.get("action") == "finish":
                    if command is None:
                        raise RuntimeError("the Data Transfer command channel is not open")
                    disconnect_console(command)
                    emit("done", message="Disconnect sent. The console is rebooting.")
                    return
                selected_rows = select_rows(request.get("entryIds", []))
                download_rows(selected_rows)
                downloaded_ids = index_downloaded_manifests(manifest_handle or output)
                library_ids = console_download_ids(manifest_handle, rows) if manifest_handle is not None else {}
                for entry in entries:
                    source_path = next(row[1] for row in rows if row[0] == entry["id"])
                    entry["downloaded"] = entry["id"] in library_ids if manifest_handle is not None else (
                        optional_save_identity(source_path, is_directory=True) in downloaded_ids)
                    if entry["id"] in library_ids:
                        entry["libraryEntryId"] = library_ids[entry["id"]]
                emit(
                    "downloaded",
                    message=f"Downloaded {len(selected_rows)} selected entries to {manifest_handle or output}",
                    destination=str(manifest_handle or output),
                    users=users,
                    entryIds=[row[0] for row in selected_rows],
                )
                emit("entries", entries=entries, users=users)
                emit("ready", message="Select more saves or close the download session", users=users)
            return

        selected_rows = select_rows(options.get("entryIds", []))
        download_rows(selected_rows)
        emit(
            "done",
            message=f"Downloaded {len(selected_rows)} selected entries to {manifest_handle or output}",
            destination=str(manifest_handle or output),
            users=users,
            entryIds=[row[0] for row in selected_rows],
        )
    finally:
        if data is not None:
            data.close()
        if command is not None:
            command.close()


def list_users(path):
    from poc.dt_console_manifest import is_console_manifest, manifest_users
    if is_console_manifest(path):
        emit("users", users=manifest_users(path))
        return
    with closing(sqlite3.connect(path)) as db:
        users = [
            {
                "id": f"{user_id:08x}",
                "name": user_name or login_id or online_id or f"{user_id:08x}",
            }
            for user_id, user_name, login_id, online_id in db.execute(
                "SELECT user_id, user_name, login_id, online_id FROM user_info_tbl ORDER BY user_name"
            )
        ]
    emit("users", users=users)


def list_inventory(path):
    """Read upload inventory."""
    from poc.dt_console_manifest import is_console_manifest, manifest_inventory
    if is_console_manifest(path):
        emit("inventory", **manifest_inventory(path))
        return
    metadata_path = Path(path).expanduser().resolve()
    if not metadata_path.is_file() or metadata_path.stat().st_size == 0:
        raise ValueError(f"Metadata missing or empty: {metadata_path}. Browse console saves again.")
    with closing(sqlite3.connect(metadata_path.as_uri() + "?mode=ro", uri=True)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"dir_entry_info_tbl", "user_info_tbl"}.issubset(tables):
            raise ValueError(f"Invalid transfer metadata: {metadata_path}. Browse console saves again.")
        rows = db.execute(
            "SELECT id, path, actual_size, target_type FROM dir_entry_info_tbl ORDER BY id"
        ).fetchall()
        users = [
            {
                "id": f"{user_id:08x}",
                "name": user_name or login_id or online_id or f"{user_id:08x}",
            }
            for user_id, user_name, login_id, online_id in db.execute(
                "SELECT user_id, user_name, login_id, online_id FROM user_info_tbl ORDER BY user_name"
            )
        ]
    downloaded_ids = index_downloaded_manifests(profile_root(Path(path).parent))
    entries = []
    for entry_id, save_path, size, target_type in rows:
        parts = save_path.strip("/").split("/")
        kind = entry_kind(save_path, target_type)
        entries.append({
            "id": entry_id,
            "title": Path(save_path.rstrip("/")).name,
            "kind": kind,
            "owner": parts[2] if kind == "save" and len(parts) > 2 else "console",
            "size": size,
            "downloaded": kind == "save" and optional_save_identity(save_path, is_directory=True) in downloaded_ids,
        })
    emit("inventory", entries=entries, users=users)


def uses_stored_pairing(options):
    """True when the approval identity comes only from a saved pairing."""
    return bool(options.get("approvalPrefixPath")) and not str(options.get("accountId", "")).strip()


def approval_rejection(result, prefix, options):
    """Explain a refused Data Transfer approval.

    Returns (message, stored_pairing_refused). The second value is True when
    the refused identity came from a saved pairing, so the app can forget it.
    """
    hint = ""
    stored = uses_stored_pairing(options) and prefix is not None
    if result == 0x11:
        # shellcore ProcessPwrReqPS5: GetExistedAuthAccount hashed every
        # user registered on the console and none matched the 32 bytes we
        # sent, so it reports 17 = "Request User is not exist."
        if prefix is None:
            hint = (" The captured template's account is not a user on this"
                    " console; enter its owner's decimal PSN account ID.")
        elif stored:
            hint = (" Stored pairing may be for a different PSN user;"
                    " pair this PS5 again.")
        else:
            hint = (" Check that the decimal PSN account ID belongs to a user"
                    " logged in on this console.")
    elif stored:
        hint = " The saved pairing was not accepted; pair this PS5 again."
    return f"client rejected Data Transfer with result {result:#x}.{hint}", stored


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "users":
        list_users(sys.argv[2])
        return
    if len(sys.argv) == 3 and sys.argv[1] == "inventory":
        list_inventory(sys.argv[2])
        return
    if len(sys.argv) != 3 or sys.argv[1] != "download":
        raise SystemExit("usage: python3 -m poc.dt_backend download '<options-json>'")
    options = json.loads(sys.stdin.readline() if sys.argv[2] == "-" else sys.argv[2])
    try:
        download(options)
    except Exception as exc:
        emit("error", message=f"{type(exc).__name__}: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()

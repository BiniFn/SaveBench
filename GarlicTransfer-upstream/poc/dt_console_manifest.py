"""Console profiles and the permanent raw-save library."""
import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
import struct
import tempfile
import time
from contextlib import closing
from pathlib import Path, PurePosixPath

FORMAT = "garlic-console-manifest"
VERSION = 2
ACCOUNT = re.compile(r"[0-9a-f]{16}")
USER = re.compile(r"[0-9a-f]{8}")
TITLE = re.compile(r"(?:PPSA|CUSA)[0-9]{5}")
CONSOLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
SAVE_PATH = re.compile(r"^/user/home/([0-9a-fA-F]{8})/(savedata_prospero|savedata)/((?:PPSA|CUSA)[0-9]{5})/(.*)$")
SAVE_EXTENSIONS = {"", ".bin", ".img", ".save", ".dat"}
# Games name their saves as they like ("unsupported encrypted save filename"
# came back for Phasmophobia, ".txt", ".json"...). A name is a save unless it
# is clearly something else: pictures, documents, archives, programs, backup
# or temporary copies, and files the system adds to folders.
NOT_SAVE_EXTENSIONS = {
    ".md", ".html", ".htm", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico",
    ".zip", ".7z", ".rar", ".gz", ".tar", ".exe", ".dll", ".lnk", ".url", ".ds_store",
    ".py", ".js", ".bat", ".ps1", ".sh",
}
# Files the system or GarlicTransfer itself keep next to the saves.
SYSTEM_FILES = {
    "desktop.ini", "thumbs.db", ".ds_store", "manifest.json",
    "metadata.db", "metadata.db-journal", "metadata.db-wal", "metadata.db-shm",
}


# Function = Console Path
def manifest_file(handle):
    path = Path(handle).expanduser()
    return path if path.name == "manifest.json" else path / "manifest.json"


# Function = Library Root
def library_root(handle):
    directory = manifest_file(handle).parent
    if directory.parent.name != "Transfer-Metadata" or not CONSOLE.fullmatch(directory.name):
        raise ValueError("Choose a console manifest under Transfer-Metadata/<ConsoleID>.")
    return directory.parent.parent


# Function = Console Manifest
def is_console_manifest(handle):
    path = manifest_file(handle)
    if path.parent.parent.name != "Transfer-Metadata" or not path.is_file():
        return False
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(document, dict) and document.get("format") == FORMAT
    except (OSError, ValueError):
        return False


# Function = Profile Validation
def validate_console_manifest(handle, document):
    path = manifest_file(handle)
    library_root(path)
    if (not isinstance(document, dict) or document.get("format") != FORMAT
            or type(document.get("version")) is not int or document.get("version") not in (1, VERSION)):
        raise ValueError("Unsupported console manifest format or version.")
    if str(document.get("consoleId", "")).upper() != path.parent.name.upper():
        raise ValueError("Console manifest ID does not match its folder.")
    if not isinstance(document.get("users"), dict):
        raise ValueError("Console manifest is missing its users.")
    if not isinstance(document.get("deviceInfo"), list):
        raise ValueError("Console manifest is missing its device information.")
    return {"format": FORMAT, "version": VERSION, "consoleId": document["consoleId"],
            "deviceInfo": document["deviceInfo"], "users": document["users"]}


# Function = Profile Reading
def load_console_manifest(handle):
    path = manifest_file(handle)
    library_root(path)
    return validate_console_manifest(path, json.loads(path.read_text(encoding="utf-8")))


# Function = Profile Writing
def write_console_manifest(handle, document):
    document = validate_console_manifest(handle, document)
    path = manifest_file(handle)
    root = library_root(path)
    root.mkdir(parents=True, exist_ok=True)
    for candidate in (root / "Transfer-Metadata", path.parent, path):
        if candidate.is_symlink():
            raise ValueError("Console profile paths cannot be symbolic links.")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".manifest-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(4):
            try:
                os.replace(temporary, path)
                break
            except PermissionError:
                if attempt == 3:
                    raise
                time.sleep(0.025 * (attempt + 1))
    finally:
        Path(temporary).unlink(missing_ok=True)


# Function = Account Identity
def account_identity(user):
    uuid = user.get("uuid")
    if isinstance(uuid, str) and ACCOUNT.fullmatch(uuid.lower()) and int(uuid, 16):
        return uuid.lower()
    value = user.get("account_id")
    if isinstance(value, int) or isinstance(value, str) and value.isdecimal():
        number = int(value)
        if -(1 << 63) <= number < 0:
            number += 1 << 64
        if 0 < number < 1 << 64:
            return f"{number:016x}"
    return None


# Function = Profile Capture
def capture_console_manifest(handle, metadata_db, registry=None):
    path = manifest_file(handle)
    library_root(path)
    previous = load_console_manifest(handle) if path.exists() else None
    with closing(sqlite3.connect(metadata_db)) as db:
        db.row_factory = sqlite3.Row
        user_rows = [dict(row) for row in db.execute("SELECT * FROM user_info_tbl")]
        device_rows = [dict(row) for row in db.execute("SELECT * FROM device_info_tbl")]
    users = {}
    for row in user_rows:
        user_id = f"{int(row['user_id']):08x}"
        if not USER.fullmatch(user_id):
            raise ValueError("The console returned an invalid local user ID.")
        account_id = account_identity(row)
        if isinstance(row.get("account_id"), int):
            row["account_id"] = str(row["account_id"])
        old = (previous or {}).get("users", {}).get(user_id, {})
        cached_registry = old.get("registry", {}) if old.get("accountId") == account_id else {}
        users[user_id] = {
            "userId": user_id,
            "accountId": account_id,
            "userInfo": row,
            "registry": dict((registry or {}).get(user_id) or cached_registry),
        }
    document = {
        "format": FORMAT, "version": VERSION, "consoleId": path.parent.name.upper(),
        "deviceInfo": device_rows, "users": users,
    }
    write_console_manifest(handle, document)
    return document


# Function = Profile Users
def manifest_users(handle, document=None):
    users = (document if document is not None else load_console_manifest(handle))["users"]
    result = []
    for user_id, profile in users.items():
        if not USER.fullmatch(user_id) or not isinstance(profile, dict):
            raise ValueError("Invalid user in console manifest.")
        info = profile.get("userInfo", {})
        account_id = profile.get("accountId")
        if account_id is not None and (not isinstance(account_id, str) or not ACCOUNT.fullmatch(account_id)):
            raise ValueError("Invalid account in console manifest.")
        result.append({"id": user_id, "name": info.get("user_name") or info.get("login_id")
                       or info.get("online_id") or user_id, "accountId": account_id})
    return sorted(result, key=lambda user: (user["name"], user["id"]))


# Function = Save Identity
def stable_save_id(account_id, title_id, save_type):
    key = f"{account_id}:{title_id}:{save_type}".encode("ascii")
    return int.from_bytes(hashlib.sha256(key).digest()[:4], "little") & 0x7fffffff or 1


# Function = Safe Save Name
# A file name the PS5 can send in a save and every system can write: no
# folder separators, control or Windows-reserved characters, no name made of
# dots, no trailing dot or space.
def safe_save_name(name):
    return (isinstance(name, str) and 0 < len(name) <= 200 and name not in (".", "..")
            and not re.search(r'[\\/:*?"<>|\x00-\x1f]', name) and not name.endswith((".", " ")))


# Function = Ready File Name
def ready_file_name(name):
    if not safe_save_name(name):
        return False
    lower = name.lower()
    if lower.startswith(".") or lower in SYSTEM_FILES:
        return False
    if re.search(r"(?:\.backup(?:[-.]|$)|\.bak(?:[-.]|$)|\.(?:part|tmp|temp)(?:[-.]|$))", lower):
        return False
    # ".txt" is a save name too (stray_note() keeps real text files out).
    return lower.startswith("sdimg_") or PurePosixPath(lower).suffix not in NOT_SAVE_EXTENSIONS


# Function = Stray Note
def stray_note(name, siblings):
    """A ".txt" in a save folder that is not a save: neither a PS5 image
    ("sdimg_....txt") nor a PS4 save with its "<name>.bin" sealed key."""
    lower = str(name).lower()
    if not lower.endswith(".txt") or lower.startswith("sdimg_"):
        return False
    return f"{lower}.bin" not in {str(item).lower() for item in siblings}


# Function = Ready Saves
def ready_save_records(handle, document=None, only_id=None, warnings=None):
    from poc.dt_storage import scan_storage
    document = document if document is not None else load_console_manifest(handle)
    root = library_root(handle)
    if not (root / "Saves").is_dir():
        return {}
    accounts = {}
    for user_id, profile in document["users"].items():
        if not USER.fullmatch(user_id) or not isinstance(profile, dict):
            continue
        account_id = profile.get("accountId")
        if isinstance(account_id, str) and ACCOUNT.fullmatch(account_id) and int(account_id, 16):
            accounts.setdefault(account_id, []).append(user_id)
    groups, skipped = scan_storage(root)
    if warnings is not None:
        warnings.extend(skipped)
    result = {}
    for group in groups:
        users = accounts.get(group["accountId"], [])
        if len(users) != 1:
            if len(users) > 1 and warnings is not None:
                warnings.append(f"account {group['accountId']}: more than one console user matches; ready saves were not assigned")
            continue
        entry_id = stable_save_id(group["accountId"], group["titleId"], group["saveType"])
        if only_id is not None and entry_id != int(only_id):
            continue
        record = {"id": entry_id, "userId": users[0], "accountId": group["accountId"],
                  "titleId": group["titleId"], "saveType": group["saveType"], "complete": True,
                  "files": [{"file": path.name, "relativePath": path.relative_to(root).as_posix(),
                             "size": path.stat().st_size, "sha256": ""} for path, _ in group["files"]]}
        previous = result.get(str(entry_id))
        if previous and any(previous[field] != record[field] for field in ("accountId", "titleId", "saveType")):
            raise ValueError("Ready saves have a conflicting library ID.")
        result[str(entry_id)] = record
    return result


# Function = Save Record
def save_record(handle, entry_id, document=None, discovered=None):
    document = document if document is not None else load_console_manifest(handle)
    key = str(int(entry_id))
    discovered = discovered if discovered is not None else ready_save_records(handle, document, only_id=entry_id)
    record = discovered.get(key)
    if not isinstance(record, dict) or record.get("complete") is not True or record.get("id") != int(entry_id):
        raise ValueError(f"Save {entry_id} is missing or incomplete in Save storage.")
    if not ACCOUNT.fullmatch(str(record.get("accountId", ""))) or not USER.fullmatch(str(record.get("userId", ""))):
        raise ValueError("Save account information is invalid.")
    if not TITLE.fullmatch(str(record.get("titleId", ""))) or record.get("saveType") not in ("savedata", "savedata_prospero"):
        raise ValueError("Save game information is invalid.")
    if not isinstance(record.get("files"), list) or not record["files"]:
        raise ValueError("The completed save contains no files.")
    if stable_save_id(record["accountId"], record["titleId"], record["saveType"]) != int(entry_id):
        raise ValueError("Save identity does not match its library entry.")
    return record


# Function = Save File
def save_file(handle, record, item):
    root = library_root(handle)
    relative = PurePosixPath(str(item.get("relativePath", "")))
    parts = relative.parts
    prefix = ("Saves", record["accountId"].lower(), record["titleId"].upper())
    filename = item.get("file")
    if (not isinstance(filename, str) or filename in ("", ".", "..") or any(c in filename for c in "\\/:")
            or relative.is_absolute() or len(parts) != 4
            or (parts[0], parts[1].lower(), parts[2].upper()) != prefix
            or any(part in ("", ".", "..") or "\\" in part or ":" in part for part in parts)
            or parts[-1] != filename):
        raise ValueError("Invalid save payload path in console manifest.")
    selected = root.joinpath(*parts)
    if root.is_symlink():
        raise ValueError("Save library root cannot be a symbolic link.")
    candidate = root
    for part in parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError("Save payload paths cannot be symbolic links.")
    if not selected.resolve().is_relative_to(root.resolve()) or not selected.is_file() or selected.stat().st_size <= 0:
        raise ValueError(f"Save payload is missing or empty: {filename}")
    return selected


# Function = Transfer Header
def transfer_header(entry_id, source_path="", size=0, final=False):
    header = bytearray(1304)
    encoded = source_path.encode("utf-8")
    if len(encoded) >= 1024:
        raise ValueError("Save path is too long for transfer.")
    struct.pack_into("<II", header, 0, 0x35504647, entry_id)
    struct.pack_into("<Q", header, 0x20, size)
    struct.pack_into("<Q", header, 0xF0, size)
    if final:
        header[274] = 1
    else:
        struct.pack_into("<H", header, 0x110, 0x8180)
        header[276:276 + len(encoded)] = encoded
    return header.hex()


# Function = Save Entry
def manifest_entry(handle, entry_id, document=None, discovered=None):
    record = save_record(handle, entry_id, document, discovered)
    files = []
    names = set()
    for item in record["files"]:
        selected = save_file(handle, record, item)
        name = item["file"]
        if name.casefold() in names:
            raise ValueError("The save contains duplicate filenames.")
        names.add(name.casefold())
        suffix = PurePosixPath(item["relativePath"]).parts[3:]
        source_path = f"/user/home/{record['userId']}/{record['saveType']}/{record['titleId']}/" + "/".join(suffix)
        details = selected.stat()
        size = details.st_size
        files.append({"file": name, "path": source_path, "size": size, "modifiedAt": details.st_mtime * 1000, "sha256": item.get("sha256", ""),
                      "relativePath": item["relativePath"], "header": transfer_header(int(entry_id), source_path, size)})
    return int(entry_id), {"files": files, "final_header": transfer_header(int(entry_id), final=True),
                           "accountId": record["accountId"], "localSource": "manifest"}


# Function = Library Listing
def manifest_inventory(handle):
    document = load_console_manifest(handle)
    entries, warnings = [], []
    discovered = ready_save_records(handle, document, warnings=warnings)
    entry_ids = set(discovered)
    for entry_id in sorted(entry_ids, key=lambda value: int(value) if str(value).isdigit() else -1):
        try:
            record = save_record(handle, entry_id, document, discovered)
            actual_id, entry = manifest_entry(handle, entry_id, document, discovered)
            entries.append({"id": actual_id, "owner": record["userId"], "accountId": record["accountId"],
                            "title": record["titleId"], "kind": "save", "downloaded": True,
                            "localSource": "manifest", "size": sum(item["size"] for item in entry["files"]),
                            "files": [{key: item[key] for key in ("file", "path", "size", "modifiedAt", "sha256", "relativePath")}
                                      for item in entry["files"]]})
        except (OSError, ValueError, KeyError, TypeError) as exc:
            warnings.append(f"entry {entry_id}: {exc}")
    return {"entries": entries, "users": manifest_users(handle, document), "warnings": warnings}


# Function = Folder Snapshot
def save_folder_snapshot(folder):
    try:
        details = folder.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(details.st_mode) or stat.S_ISLNK(details.st_mode):
        raise ValueError("The save destination is not a normal folder.")
    identity = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_size,
                              value.st_mtime_ns, value.st_ctime_ns)
    files = {}
    for selected in folder.iterdir():
        info = selected.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Existing save files cannot be linked, nested or special paths.")
        name = selected.name.casefold()
        if name in files:
            raise ValueError("The existing save folder has case-conflicting filenames.")
        files[name] = (selected.name, identity(info))
    return identity(details), files


# Function = Copy Save
def copy_download_file(source, target):
    shutil.copyfile(source, target, follow_symlinks=False)
    if target.is_symlink() or not target.is_file():
        raise ValueError("Save files cannot be linked or special paths.")
    with target.open("r+b") as stream:
        os.fsync(stream.fileno())
    shutil.copystat(source, target, follow_symlinks=False)


# Function = Save Cleanup
def cleanup_save_folder(folder, on_warning=None):
    # Function = Readonly Cleanup
    def readonly_cleanup(remove, selected, error):
        failure = error[1]
        if isinstance(failure, FileNotFoundError):
            return
        if os.name == "nt" and isinstance(failure, PermissionError):
            details = os.lstat(selected)
            if stat.S_ISREG(details.st_mode) and not details.st_mode & stat.S_IWRITE:
                os.chmod(selected, details.st_mode | stat.S_IWRITE)
                remove(selected)
                return
        raise failure

    for attempt in range(4):
        try:
            shutil.rmtree(folder, onerror=readonly_cleanup)
            return
        except FileNotFoundError:
            return
        except OSError as exc:
            if attempt < 3:
                time.sleep(0.025 * (attempt + 1))
                continue
            message = f"Could not remove temporary save folder {folder}: {exc}"
            if on_warning is not None:
                try:
                    on_warning(message)
                    return
                except Exception:
                    pass
            try:
                logging.getLogger(__name__).warning(message)
            except Exception:
                pass


# Function = Save Publishing
def publish_save(handle, staged_root, entry_id, *, on_warning=None):
    from poc.dt_layout import read_manifest_entry, existing_payload
    from poc.dt_storage import require_ps4_companions
    document = load_console_manifest(handle)
    _, entry = read_manifest_entry(staged_root, entry_id)
    files = entry["files"]
    if not files or not entry.get("final_header"):
        raise ValueError("The save download is incomplete.")
    final = bytes.fromhex(entry["final_header"])
    if len(final) != 1304 or final[274] != 1:
        raise ValueError("The save download has no completion record.")
    matches = [SAVE_PATH.fullmatch(item["path"]) for item in files]
    if not all(matches) or len({match.group(1, 2, 3) for match in matches}) != 1:
        raise ValueError("The download contains multiple save identities.")
    user_id, save_type, title_id = matches[0].group(1, 2, 3)
    user_id = user_id.lower()
    if (save_type == "savedata") != title_id.startswith("CUSA"):
        raise ValueError("The save type does not match its game ID.")
    account_id = document["users"].get(user_id, {}).get("accountId")
    if not isinstance(account_id, str) or not ACCOUNT.fullmatch(account_id) or int(account_id, 16) == 0:
        raise ValueError("The save owner has no verified PSN Account ID; download was not published.")
    stable_id = stable_save_id(account_id, title_id, save_type)
    root = library_root(handle)
    parent = root / "Saves" / account_id
    for directory in (root, root / "Saves", parent):
        if directory.is_symlink():
            raise ValueError("Save library paths cannot be symbolic links.")
    parent.mkdir(parents=True, exist_ok=True)
    destination = parent / title_id
    if destination.is_symlink() or destination.exists() and not destination.is_dir():
        raise ValueError("The save destination is not a normal folder.")
    previous = save_folder_snapshot(destination)
    temporary = Path(tempfile.mkdtemp(prefix=f".{title_id}-download-", dir=parent))
    backup = parent / (temporary.name + "-previous")
    try:
        names = set()
        incoming = []
        for item, match in zip(files, matches):
            name = item["file"]
            if not safe_save_name(name) or name.startswith("."):
                raise ValueError("The download contains an unsupported encrypted save filename.")
            if name.casefold() in names:
                raise ValueError("The download contains duplicate save filenames.")
            names.add(name.casefold())
            suffix = PurePosixPath(match[4])
            if suffix.is_absolute() or len(suffix.parts) != 1 or any(part in ("", ".", "..") or "\\" in part or ":" in part for part in suffix.parts) or suffix.name != name:
                raise ValueError("The download contains an invalid save path.")
            source = existing_payload(staged_root, entry_id, item)
            details = source.lstat() if source is not None else None
            if details is None or not stat.S_ISREG(details.st_mode) or details.st_size != int(item["size"]) or details.st_size <= 0:
                raise ValueError(f"The downloaded save file is missing or incomplete: {name}")
            incoming.append((source, name))
        require_ps4_companions(incoming, save_type)
        if previous is not None:
            for folded, (name, _) in previous[1].items():
                if folded not in names:
                    copy_download_file(destination / name, temporary / name)
        for source, name in incoming:
            copy_download_file(source, temporary / name)
        kept = [path.name for path in temporary.iterdir()]
        require_ps4_companions([(path, path.name) for path in temporary.iterdir()
                               if ready_file_name(path.name) and not stray_note(path.name, kept) and path.stat().st_size > 0], save_type)
        if save_folder_snapshot(destination) != previous:
            raise ValueError("The save folder changed during the download. Download it again.")
        if previous is not None:
            os.replace(destination, backup)
        try:
            if previous is not None:
                moved = save_folder_snapshot(backup)
                if moved is None or moved[0][:-1] != previous[0][:-1] or moved[1] != previous[1]:
                    raise ValueError("The save folder changed during the download. Download it again.")
            os.replace(temporary, destination)
        except BaseException:
            if backup.exists():
                os.replace(backup, destination)
            raise
        cleanup_save_folder(backup, on_warning)
        return stable_id
    finally:
        cleanup_save_folder(temporary, on_warning)


# Function = Manifest Commands
def main():
    parser = argparse.ArgumentParser(description="Read console profile manifests")
    parser.add_argument("command", choices=("users", "inventory"))
    parser.add_argument("manifest")
    parser.add_argument("--assets")
    args = parser.parse_args()
    if args.command == "users":
        result = {"users": manifest_users(args.manifest)}
    else:
        result = manifest_inventory(args.assets or args.manifest)
        result["users"] = manifest_users(args.manifest)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()

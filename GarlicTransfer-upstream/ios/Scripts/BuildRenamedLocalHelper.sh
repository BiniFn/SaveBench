#!/usr/bin/env bash
# Rebuild the pinned personal helper with one process-name-only source change.
# This does not use the experimental engine or the official volunteer payload.
set -euo pipefail
out="$(realpath -m "$1")"
mkdir -p "$out"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
ref=dad7aa1d01efaa408ffa85910e44985a1c5a0b11
git init -q "$tmp/upstream"
git -C "$tmp/upstream" fetch --depth=1 https://github.com/earthonion/GarlicTransfer.git "$ref"
test "$(git -C "$tmp/upstream" rev-parse FETCH_HEAD)" = "$ref"
git -C "$tmp/upstream" archive FETCH_HEAD poc/local_worker | tar -xf - -C "$tmp"
src="$tmp/poc/local_worker"
python3 - "$src/src/local_main.c" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
data = p.read_bytes()
old = b'sceKernelSetProcessName("GarlicWorker.elf")'
new = b'sceKernelSetProcessName("GarlicLocal.elf")'
if data.count(old) != 1:
    raise SystemExit("Expected exactly one upstream process-name anchor")
p.write_bytes(data.replace(old, new))
PY
rm -f "$src/garlic-local-worker.elf"
curl -fL --retry 3 https://github.com/ps5-payload-dev/sdk/releases/download/v0.50/ps5-payload-sdk.zip -o "$tmp/sdk.zip"
echo "2993a69e52fea04a32bf1753318fc60b3f918ab635bdf946870e7d1849557bb2  $tmp/sdk.zip" | sha256sum -c -
unzip -q "$tmp/sdk.zip" -d "$tmp/sdk"
sdk="$(find "$tmp/sdk" -name prospero-clang -type f | head -n 1)"
test -n "$sdk"
sdk="$(dirname "$(dirname "$sdk")")"
export LLVM_CONFIG="$(command -v llvm-config-19)"
test -x "$LLVM_CONFIG"
python3 -m unittest discover -s "$src/tests" -p 'test_native.py'
make -C "$src" -B PS5_PAYLOAD_SDK="$sdk"
file "$src/garlic-local-worker.elf"
llvm-readelf-19 -h "$src/garlic-local-worker.elf"
llvm-strings-19 "$src/garlic-local-worker.elf" > "$tmp/strings"
grep -Fx 'GarlicLocal.elf' "$tmp/strings"
if grep -Fx 'GarlicWorker.elf' "$tmp/strings"; then
    echo "Old personal process name remains in compiled helper" >&2
    exit 1
fi
cp "$src/garlic-local-worker.elf" "$out/"
cp "$src/LICENSE" "$out/garlic-local-worker-LICENSE.txt"
cat > "$out/garlic-local-worker-source.txt" <<EOF
Personal local helper, name-only rebuild of v1.6.6-local3.
Upstream: https://github.com/earthonion/GarlicTransfer/tree/$ref/poc/local_worker
Only source change: sceKernelSetProcessName("GarlicLocal.elf") in src/local_main.c.
SDK: ps5-payload-dev/sdk v0.50, SHA-256 verified by build script.
GPL-3.0; complete corresponding modified source is included in the CI helper artifact.
Upstream binary metadata is historical, not validation of this rebuilt binary.
No PS5 hardware verification is implied by cross-compilation.
EOF
cp "$out/garlic-local-worker-source.txt" "$src/GARLICTRANSFER-IOS-PROVENANCE.txt"
python3 - "$out" "$ref" <<'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
data = (root / "garlic-local-worker.elf").read_bytes()
assert data[:4] == b"\x7fELF" and 4096 <= len(data) <= 2 * 1024 * 1024
(root / "garlic-local-worker.json").write_text(json.dumps({
    "upstream_revision": sys.argv[2], "process_name": "GarlicLocal.elf",
    "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()
}, indent=2) + "\n")
PY
rm "$src/garlic-local-worker.elf"
tar -czf "$out/garlic-local-worker-source.tar.gz" -C "$tmp/poc" local_worker

#!/usr/bin/env bash
# Download the public Open Khipu Repository 2.1.0 release from Zenodo, verify its
# published MD5 and extract only the data files Kryvanta reads. Idempotent.
set -euo pipefail
cd "$(dirname "$0")/.."

URL="https://zenodo.org/records/18025748/files/open-khipu-repository-2.1.0.zip?download=1"
MD5="c741d4d3bbdeba531f547d10f85e2925"
DIR="data/raw/okr"
ZIP="$DIR/open-khipu-repository-2.1.0.zip"
OUT="$DIR/extracted"
FILES=(LICENSE README.md contributors data/khipu.db data/KH0002_0010/AS1-AS9.db data/okr-kh-numbers.csv)

mkdir -p "$DIR"
if [[ ! -f "$ZIP" ]] || [[ "$(md5sum "$ZIP" | cut -d' ' -f1)" != "$MD5" ]]; then
  echo "Downloading OKR 2.1.0 (79.8 MB) from Zenodo..."
  curl -sSfL --max-time 900 -o "$ZIP.part" "$URL"
  mv "$ZIP.part" "$ZIP"
fi
got="$(md5sum "$ZIP" | cut -d' ' -f1)"
if [[ "$got" != "$MD5" ]]; then
  echo "MD5 mismatch: expected $MD5, got $got" >&2
  exit 1
fi
# Refuse archives with absolute or parent-relative paths.
if unzip -Z1 "$ZIP" | grep -qE '(^/|\.\./)'; then
  echo "Unsafe paths in archive" >&2
  exit 1
fi
unzip -q -o "$ZIP" "${FILES[@]/#/open-khipu-repository-2.1.0/}" -d "$OUT"
( cd "$OUT/open-khipu-repository-2.1.0" && sha256sum "${FILES[@]}" ) > "$DIR/SHA256SUMS"
echo "OK: $OUT/open-khipu-repository-2.1.0 (checksums in $DIR/SHA256SUMS)"

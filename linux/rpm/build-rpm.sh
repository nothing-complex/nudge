#!/usr/bin/env bash
# Build the committed Linux branch on Rocky 8.10. The output includes a rebuildable source RPM.
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
out=$(realpath -m "${1:-$repo/dist/linux}")
top=$(mktemp -d)
trap 'rm -rf -- "$top"' EXIT
mkdir -p "$top"/{SOURCES,SPECS,BUILD,BUILDROOT,RPMS,SRPMS} "$out"

git -C "$repo" archive --prefix=nudge-element/ --format=tar.gz \
    -o "$top/SOURCES/nudge-element.tar.gz" HEAD -- \
    '*.py' LICENSE THIRD_PARTY_NOTICES.md docs/nudge-logo.png docs/nudge-logo.svg linux
# Use the same committed spec and lock file as the source archive.
tar -xzf "$top/SOURCES/nudge-element.tar.gz" -C "$top/SPECS" --strip-components=3 \
    nudge-element/linux/rpm/nudge-element.spec nudge-element/linux/rpm/runtime-libraries.txt
python3.12 -m pip --disable-pip-version-check download --only-binary=:all: --no-deps \
    --require-hashes -r "$top/SPECS/runtime-libraries.txt" -d "$top/SOURCES"
rpmbuild --define "_topdir $top" -ba "$top/SPECS/nudge-element.spec"
cp "$top"/RPMS/x86_64/*.rpm "$top"/SRPMS/*.src.rpm "$out/"

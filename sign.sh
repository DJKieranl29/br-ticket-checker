#!/bin/bash
# Signs the Mac app with our own certificate, so macOS sees every version as the same app and keeps its permissions.
# bash sign.sh "dist/Ticket checker.app"     needs MAC_CERT (a .p12 in base64) and MAC_CERT_PASS
set -euo pipefail
[ -n "${MAC_CERT:-}" ] || { echo "no certificate to sign with"; exit 1; }
work=$(mktemp -d); chain="$work/sign.keychain-db"; pass=$(uuidgen)
trap 'security delete-keychain "$chain" 2>/dev/null || true; rm -rf "$work"' EXIT
printf %s "$MAC_CERT" | base64 -D > "$work/cert.p12"
security create-keychain -p "$pass" "$chain"
security set-keychain-settings "$chain"
security unlock-keychain -p "$pass" "$chain"
security import "$work/cert.p12" -k "$chain" -P "$MAC_CERT_PASS" -T /usr/bin/codesign > /dev/null
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$pass" "$chain" > /dev/null
security list-keychains -d user -s "$chain" $(security list-keychains -d user | tr -d '"')
who=$(security find-identity -p codesigning "$chain" | awk '/[0-9A-F]{40}/{print $2; exit}')
codesign --force --deep --sign "$who" --keychain "$chain" "$1"
codesign --verify --deep --strict "$1"
codesign -d -r- "$1"

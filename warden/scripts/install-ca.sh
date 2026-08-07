#!/usr/bin/env bash
# Installs the mitmproxy-generated CA certificate into Fedora's system
# trust store, so intercepted HTTPS traffic doesn't trigger browser
# cert warnings. Run Warden at least once first so the CA exists.
set -euo pipefail

CA_CERT="${1:-$HOME/.mitmproxy/mitmproxy-ca-cert.pem}"

if [ ! -f "$CA_CERT" ]; then
    echo "CA cert not found at: $CA_CERT" >&2
    echo "Run Warden once first (it generates the CA on startup), then re-run this script." >&2
    exit 1
fi

echo "Installing $CA_CERT into the system trust store (requires sudo)..."
sudo trust anchor --store "$CA_CERT"
echo "Done. Verify with: trust list | grep -i mitmproxy"
echo
echo "To remove it later:"
echo "  sudo trust anchor --remove \"$CA_CERT\""

#!/usr/bin/env bash
set -euo pipefail

###########
# Will install cribl at /opt and assumes that it is installed there (For checks in the script later)
###########

# Check if script is executed with root permissions
if [[ $EUID -ne 0 ]]; then
  echo "Run as root: sudo $0" >&2
  exit 1
fi

# Check dependencies
for cmd in curl tar systemctl sha256sum mktemp; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing dependency: $cmd" >&2; exit 1; }
done

# Ensure user cribl exists
if ! id -u cribl >/dev/null 2>&1; then
  useradd --system --create-home --home-dir /home/cribl --shell /bin/bash cribl
fi

# Install cribl under "/opt" directory
cd /opt

# Stop existing instance when present
if [[ -x /opt/cribl/bin/cribl ]]; then
  /opt/cribl/bin/cribl stop || true
fi

# Download latest version of cribl and its sha256 checksum
URL="$(curl -fsSL https://cdn.cribl.io/dl/latest-x64)"
if [[ -z "${URL}" ]]; then
  echo "Failed to resolve download URL" >&2
  exit 1
fi

# Defining variables
ARCHIVE="$(mktemp -p /tmp cribl.XXXXXX.tar.gz)"
CHECKSUM_FILE="${ARCHIVE}.sha256"


# Automatic cleanup, regardless of whether the script succeeds or fails
cleanup() {
  rm -f "$ARCHIVE" "$CHECKSUM_FILE"
}
trap cleanup EXIT

# Downloading Cribl & SHA256 checksum
echo "Writing Cribl temporarily into temp folder"
curl -fsSL -o "$ARCHIVE" "$URL"
echo "Downloading SHA 256 checksum"
curl -fsSL -o "$CHECKSUM_FILE" "${URL}.sha256"

# Comparing SHA 256 checksum of the file and Cribl
echo "Comparing SHA256 checksums :)"
expected_hash="$(cut -d' ' -f1 "$CHECKSUM_FILE")"
actual_hash="$(sha256sum "$ARCHIVE" | cut -d' ' -f1)"

if [[ "$expected_hash" != "$actual_hash" ]]; then
    echo "ERROR: SHA256 verification failed." >&2
    exit 1
fi

echo "SHA256 checksums are the same"


# Extract after successful verification
tar -xzf "$ARCHIVE" -C /opt

# Change ownership to cribl user
chown -R cribl:cribl /opt/cribl

# Enable boot start with systemd
cd /opt/cribl/bin
./cribl boot-start enable -m systemd -u cribl

# Start cribl leader as cribl user
printf "\n###\nCribl - Start:\n"
sudo -u cribl bash -lc '/opt/cribl/bin/cribl start'
printf "###\n"

# Get exit code from the previous command (Start cribl instance)
exit_code=$?

# exit_code = 0 => successful
# exit_code != 0 => unsuccessful
if [[ $exit_code -eq 0 ]]; then
  echo "Cribl started successfully (exit code $exit_code)"
else
  echo "Cribl start failed (exit code $exit_code)"
  # Status and IP output
  printf "\n###\nCribl - Status:\n"
  sudo -u cribl bash -lc '/opt/cribl/bin/cribl status'
  printf "###\n"
fi

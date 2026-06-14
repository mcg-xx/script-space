#!/usr/bin/env bash

set -euo pipefail

# Stops + Uninstalls Cribl Stream from the system (Temp directory + User + Group + Systemd autostart)
# Creates a backup in '$HOME/cribl-backup-$(date +%Y%m%d-%H%M%S)'

#
# Check if script is executed with root permissions
#
if [[ $EUID -ne 0 ]]; then
    echo "Run as root: sudo $0" >&2
    exit 1
fi

#
# Check if arguments are present
#
if [[ $# -ne 2 ]]; then
    echo "Usage: <CRIBL_HOME> <CRIBL_PORT>"
    exit 1
fi

CRIBL_HOME="$1"
CRIBL_PORT="$2"

#
# Check for executable => Otherwise abort (Could use -e instead of -x)
#
if [[ -x "$CRIBL_HOME/bin/cribl" ]]; then
    echo "Executable found at '$CRIBL_HOME/bin/cribl'"
else
    echo "ERROR: executable '/bin/cribl' does not exist at: $CRIBL_HOME"
    exit 1
fi

echo "========================================"
echo "Cribl Stream Cleanup Script"
echo "CRIBL_HOME: $CRIBL_HOME"
echo "CRIBL_PORT: $CRIBL_PORT"
echo "========================================"

read -rp "This will remove Cribl Stream and associated files. Continue? [y/N] " CONFIRM
if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 0
fi

#
# Disable boot-start (optional)
#
if [[ -x "$CRIBL_HOME/bin/cribl" ]]; then
    echo "Disabling boot-start..."
    sudo "$CRIBL_HOME/bin/cribl" boot-start disable || true
else
    echo "WARNING: Cribl binary not found. Skipping boot-start disable."
fi

#
# Stop Cribl Stream - Variant 1 - Without systemd
#
if [[ -x "$CRIBL_HOME/bin/cribl" ]]; then
    echo "Stopping Cribl Stream... (without systemd)"
    sudo "$CRIBL_HOME/bin/cribl" stop || true
else
    echo "WARNING: Cribl binary not found. Skipping stop."
fi

#
# Stop Cribl Stream - Variant 2 - With systemd
#
if [[ -x "$CRIBL_HOME/bin/cribl" ]]; then
    echo "Stopping Cribl Stream... (systemd)"
    sudo systemctl stop cribl.service || true
else
    echo "WARNING: Cribl binary not found. Skipping stop."
fi

#
# Backup configuration/data
#
BACKUP_DIR="$HOME/cribl-backup-$(date +%Y%m%d-%H%M%S)"

echo "Backing up $CRIBL_HOME to $BACKUP_DIR..."
mkdir -p "$BACKUP_DIR"
cp -a "$CRIBL_HOME" "$BACKUP_DIR/" || {
    echo "WARNING: Backup failed."
}

echo "Backup stored at: $BACKUP_DIR"

#
# Delete cribl user
#
if id -u cribl >/dev/null 2>&1; then
    echo "Deleting user 'cribl'..."
    sudo userdel cribl || true
else
    echo "User 'cribl' does not exist."
fi

#
# Delete cribl group
#
if getent group cribl >/dev/null 2>&1; then
    echo "Deleting group 'cribl'..."
    sudo groupdel cribl || true
else
    echo "Group 'cribl' does not exist."
fi

#
# Remove installation directory
#
echo "Removing installation directory..."
sudo rm -rf "$CRIBL_HOME"

#
# Remove common local Cribl files
#
echo "Searching for Cribl-related local files..."

find /var/tmp -maxdepth 3 \( -name "*.dat" -o -iname "*cribl*" \) \
    -exec sudo rm -rf {} + 2>/dev/null || true

find /var/lib -maxdepth 3 -iname "*cribl*" \
    -exec sudo rm -rf {} + 2>/dev/null || true

find /var/log -maxdepth 3 -iname "*cribl*" \
    -exec sudo rm -rf {} + 2>/dev/null || true

#
# Remove leftover temp files
#
echo "Removing Cribl temporary files from /tmp..."
find /tmp -maxdepth 1 -type d -iname "cribl*" \
    -exec sudo rm -rf {} + 2>/dev/null || true

find /tmp -maxdepth 1 -type f -iname "cribl*" \
    -exec sudo rm -f {} + 2>/dev/null || true

#
# Make port free again
#
echo "Kills service on the port: $CRIBL_PORT"
sudo fuser -k $CRIBL_PORT/tcp || echo "Port not found! Check yourself"

#
# Final output
#
echo "========================================"
echo "Cribl cleanup completed."
echo "Backup location: $BACKUP_DIR"
echo "========================================"
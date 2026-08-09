#!/usr/bin/env bash

set -euo pipefail

#
# Removes Cribl Stream from the system.
# - Stops and disables the service
# - Removes the systemd unit
# - Deletes the cribl user/group
# - Removes installation and temporary files
# - OPTIONAL: Creates a backup in '/root/cribl-backup-$(date +%Y%m%d-%H%M%S)'
#

########################################
# Root check
########################################

if (( EUID != 0 )); then
    echo "Run as root:"
    echo "    sudo $0 [default|<CRIBL_HOME> <CRIBL_PORT>]"
    echo "Examples:"
    echo "    sudo $0 default (/opt/cribl/ 9000)"
    echo "    sudo $0 /opt/cribl/ 9252"
    exit 1
fi

########################################
# Defaults
########################################

DEFAULT_CRIBL_HOME="/opt/cribl"
DEFAULT_CRIBL_PORT="9000"

########################################
# Arguments
########################################

case "${1:-}" in
    default)
        if (( $# != 1 )); then
            echo "Usage:"
            echo "    sudo $0 [default|<CRIBL_HOME> <CRIBL_PORT>]"
            echo "Examples:"
            echo "    sudo $0 default (/opt/cribl/ 9000)"
            echo "    sudo $0 /opt/cribl/ 9252"
            exit 1
        fi

        CRIBL_HOME="$DEFAULT_CRIBL_HOME"
        CRIBL_PORT="$DEFAULT_CRIBL_PORT"
        ;;

    "")
        echo "Usage:"
        echo "    sudo $0 [default|<CRIBL_HOME> <CRIBL_PORT>]"
        echo "Examples:"
        echo "    sudo $0 default (/opt/cribl/ 9000)"
        echo "    sudo $0 /opt/cribl/ 9252"
        exit 1
        ;;

    *)
        if (( $# != 2 )); then
            echo "Usage:"
            echo "    sudo $0 [default|<CRIBL_HOME> <CRIBL_PORT>]"
            echo "Examples:"
            echo "    sudo $0 default (/opt/cribl/ 9000)"
            echo "    sudo $0 /opt/cribl/ 9252"
            exit 1
        fi

        CRIBL_HOME="${1%/}"
        CRIBL_PORT="$2"
        ;;
esac

########################################
# Verify installation
########################################

if [[ ! -x "$CRIBL_HOME/bin/cribl" ]]; then
    echo "Cribl executable not found:"
    echo "    $CRIBL_HOME/bin/cribl"
    exit 1
fi

echo "========================================"
echo "Cribl - Cleanup Script"
echo "CRIBL_HOME : $CRIBL_HOME"
echo "CRIBL_PORT : $CRIBL_PORT"
echo "========================================"

read -rp "Continue? [y/N] " CONFIRM

[[ "$CONFIRM" =~ ^[Yy]$ ]] || {
    echo "Aborted."
    exit 0
}

########################################
# Disable / stop service
########################################

if command -v systemctl >/dev/null 2>&1; then

    echo
    echo "Stopping systemd service..."

    systemctl stop cribl.service 2>/dev/null || true

    echo "Disabling service..."

    systemctl disable cribl.service 2>/dev/null || true

    SERVICE_FILE="$(systemctl show \
        -p FragmentPath \
        --value \
        cribl.service 2>/dev/null || true)"

    if [[ -n "$SERVICE_FILE" && -f "$SERVICE_FILE" ]]; then
        echo "Removing unit:"
        echo "    $SERVICE_FILE"

        rm -f "$SERVICE_FILE"
    fi

    systemctl daemon-reload || true
    systemctl reset-failed || true

fi

########################################
# Stop remaining Cribl processes
########################################

echo
echo "Stopping remaining Cribl processes..."

# pkill -f "$CRIBL_HOME" 2>/dev/null || true
pkill -u cribl 2>/dev/null || true

# Wait for all processes to be finished
while pgrep -u cribl >/dev/null 2>&1; do
    sleep 1
done

########################################
# Backup
########################################

BACKUP_DIR="/root/cribl-backup-$(date +%Y%m%d-%H%M%S)"

echo
read -rp "Create a backup of '$CRIBL_HOME' in '$BACKUP_DIR' before removal? [y/N] " DO_BACKUP

if [[ "$DO_BACKUP" =~ ^[Yy]$ ]]; then
    echo "Backing up installation..."

    install -d "$BACKUP_DIR"

    if cp -a "$CRIBL_HOME" "$BACKUP_DIR/"; then
        echo "Backup stored at:"
        echo "    $BACKUP_DIR"
    else
        echo "WARNING: Backup failed."
    fi

else
    echo "Skipping backup."
    BACKUP_DIR="BACKUP SKIPPED !!!"
fi

########################################
# Delete user/group
########################################

echo
echo "Removing user..."

if id cribl &>/dev/null; then
    userdel -r cribl 2>/dev/null || true
fi

echo "Removing group..."

if getent group cribl >/dev/null; then
    groupdel cribl 2>/dev/null || true
fi

########################################
# Remove installation
########################################

echo
echo "Removing installation..."

rm -rf "$CRIBL_HOME"

########################################
# Remove leftover files
########################################

echo
echo "Removing leftover files..."

find /var/tmp -maxdepth 3 \
    \( -iname "*cribl*" -o -name "*.dat" \) \
    -exec rm -rf {} + 2>/dev/null || true

find /var/lib -maxdepth 3 \
    -iname "*cribl*" \
    -exec rm -rf {} + 2>/dev/null || true

find /var/log -maxdepth 3 \
    -iname "*cribl*" \
    -exec rm -rf {} + 2>/dev/null || true

find /tmp -maxdepth 1 \
    -iname "cribl*" \
    -exec rm -rf {} + 2>/dev/null || true

########################################
# Kill anything still using the port
########################################

echo
echo "Releasing TCP port $CRIBL_PORT..."

fuser -k "${CRIBL_PORT}/tcp" 2>/dev/null || true

########################################
# Finished
########################################

echo
echo "========================================"
echo "Cribl cleanup completed."
echo
echo "Backup:"
echo "    $BACKUP_DIR"
echo "========================================"

#!/usr/bin/env bash

set -euo pipefail

# ------------------------------------------------------------
# Require root privileges
# ------------------------------------------------------------

if (( EUID != 0 )); then
    echo "Error: This script must be run as root."
    echo
    echo "Run it with:"
    echo "  sudo $0"
    exit 1
fi

# ------------------------------------------------------------
# Default values
# ------------------------------------------------------------

DEFAULT_IMAGE_PATH="/var/lib/libvirt/images"
DEFAULT_SUFFIX="qcow2"

DEFAULT_OSINFO="ubuntu24.04"
DEFAULT_VCPUS="6"
DEFAULT_MEMORY="6144"

# ------------------------------------------------------------
# Image configuration
# ------------------------------------------------------------

read -rp "Image path [${DEFAULT_IMAGE_PATH}/] (Press Enter = default): " IMAGE_PATH
IMAGE_PATH="${IMAGE_PATH:-$DEFAULT_IMAGE_PATH}"
IMAGE_PATH="${IMAGE_PATH%/}"

read -rp "Image suffix [${DEFAULT_SUFFIX}] (Press Enter = default): " IMAGE_SUFFIX
IMAGE_SUFFIX="${IMAGE_SUFFIX:-$DEFAULT_SUFFIX}"
IMAGE_SUFFIX="${IMAGE_SUFFIX#.}"

# ------------------------------------------------------------
# Validate image directory
# ------------------------------------------------------------

if [[ ! -d "$IMAGE_PATH" ]]; then
    echo "Error: Image directory does not exist:"
    echo "  $IMAGE_PATH"
    exit 1
fi

# ------------------------------------------------------------
# Show available machine images
# ------------------------------------------------------------

echo
echo "Available *.${IMAGE_SUFFIX} images in:"
echo "  ${IMAGE_PATH}"
echo

shopt -s nullglob
AVAILABLE_IMAGES=("${IMAGE_PATH}"/*."${IMAGE_SUFFIX}")
shopt -u nullglob

if (( ${#AVAILABLE_IMAGES[@]} == 0 )); then
    echo "No *.${IMAGE_SUFFIX} images found."
    exit 1
fi

for IMAGE in "${AVAILABLE_IMAGES[@]}"; do
    BASENAME="$(basename "$IMAGE")"
    MACHINE_NAME="${BASENAME%.${IMAGE_SUFFIX}}"
    echo "  - ${MACHINE_NAME}"
done

echo

# ------------------------------------------------------------
# Machine configuration
# ------------------------------------------------------------

read -rp "Machine to copy: " MACHINE_TO_COPY
read -rp "New machine name: " NEW_MACHINE

# Allow source machine with or without suffix
MACHINE_TO_COPY="${MACHINE_TO_COPY%.${IMAGE_SUFFIX}}"

if [[ -z "$MACHINE_TO_COPY" ]]; then
    echo "Error: Machine to copy must not be empty."
    exit 1
fi

if [[ -z "$NEW_MACHINE" ]]; then
    echo "Error: New machine name must not be empty."
    exit 1
fi

SOURCE_IMAGE="${IMAGE_PATH}/${MACHINE_TO_COPY}.${IMAGE_SUFFIX}"
TARGET_IMAGE="${IMAGE_PATH}/${NEW_MACHINE}.${IMAGE_SUFFIX}"

# ------------------------------------------------------------
# VM configuration
# ------------------------------------------------------------

echo
echo "VM configuration"
echo "Press Enter without entering a value to use the shown default."
echo

read -rp "OS info [${DEFAULT_OSINFO}] (Press Enter = default): " OSINFO
OSINFO="${OSINFO:-$DEFAULT_OSINFO}"

read -rp "vCPUs [${DEFAULT_VCPUS}] (Press Enter = default): " VCPUS
VCPUS="${VCPUS:-$DEFAULT_VCPUS}"

read -rp "Memory in MiB [${DEFAULT_MEMORY}] (Press Enter = default): " MEMORY
MEMORY="${MEMORY:-$DEFAULT_MEMORY}"

# ------------------------------------------------------------
# Validate values
# ------------------------------------------------------------

if [[ ! -f "$SOURCE_IMAGE" ]]; then
    echo "Error: Source image does not exist:"
    echo "  $SOURCE_IMAGE"
    exit 1
fi

if [[ -e "$TARGET_IMAGE" ]]; then
    echo "Error: Target image already exists:"
    echo "  $TARGET_IMAGE"
    exit 1
fi

if [[ ! "$VCPUS" =~ ^[1-9][0-9]*$ ]]; then
    echo "Error: vCPUs must be a positive integer."
    exit 1
fi

if [[ ! "$MEMORY" =~ ^[1-9][0-9]*$ ]]; then
    echo "Error: Memory must be a positive integer."
    exit 1
fi

# ------------------------------------------------------------
# Summary
# ------------------------------------------------------------

echo
echo "------------------------------------------------------------"
echo "Configuration"
echo "------------------------------------------------------------"
echo "Source machine : $MACHINE_TO_COPY"
echo "New machine    : $NEW_MACHINE"
echo
echo "Image path     : $IMAGE_PATH"
echo "Image suffix   : $IMAGE_SUFFIX"
echo "Source image   : $SOURCE_IMAGE"
echo "Target image   : $TARGET_IMAGE"
echo
echo "OS info        : $OSINFO"
echo "vCPUs          : $VCPUS"
echo "Memory         : ${MEMORY} MiB"
echo "------------------------------------------------------------"
echo

read -rp "Continue? [y/N]: " CONFIRM

if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 0
fi

# ------------------------------------------------------------
# Copy machine image
# ------------------------------------------------------------

echo
echo "Copying machine image..."

cp -- "$SOURCE_IMAGE" "$TARGET_IMAGE"

# ------------------------------------------------------------
# Prepare copied machine
# ------------------------------------------------------------

echo
echo "Preparing copied machine with virt-sysprep..."

virt-sysprep \
    --operations all,-user-account,-ssh-userdir \
    -a "$TARGET_IMAGE"

# ------------------------------------------------------------
# Create/import new VM
# ------------------------------------------------------------

echo
echo "Creating VM '$NEW_MACHINE'..."

virt-install \
    --connect=qemu:///system \
    --name "$NEW_MACHINE" \
    --memory "$MEMORY" \
    --osinfo="$OSINFO" \
    --vcpus="$VCPUS" \
    --disk "path=${TARGET_IMAGE},bus=virtio,size=45" \
    --graphics vnc \
    --network bridge=virbr0,model=virtio \
    --import

echo
echo "Done."

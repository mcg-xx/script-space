# VM cloning utility

`copy-vm.sh` interactively copies a Linux VM disk image, prepares the copy with
`virt-sysprep`, then imports and starts a new VM through system libvirt. It clones
one disk image, not the original VM's complete configuration.

## Prerequisites

- Linux with Bash, QEMU/KVM and a working system libvirt connection
  (`qemu:///system`).
- `virt-install` (usually the `virtinst` package) and `virt-sysprep`
  (`libguestfs-tools`/`guestfs-tools`, depending on distribution).
- An existing `virbr0` bridge, normally supplied by the active libvirt `default`
  network, plus enough host storage, RAM and CPU capacity for the clone.
- A fully shut-down source VM with a compatible, self-contained Linux disk image.
  Keep a backup and ensure no process is writing to the image.
- Root access through `sudo` or a root shell.

Example packages for Ubuntu:

```bash
sudo apt update
sudo apt install qemu-kvm libvirt-daemon-system libvirt-clients virtinst libguestfs-tools
```

See Ubuntu's [libvirt setup](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/)
and [virt-install guide](https://ubuntu.com/server/docs/how-to/virtualisation/virtual-machine-manager/).

## Usage

Save the script as `copy-vm.sh`, then run:

```bash
chmod +x copy-vm.sh
sudo ./copy-vm.sh
```

**Root is required by the script.** A non-root invocation exits immediately and
prints the suggested `sudo` command. Run it interactively; configuration is
entered at prompts.

## Prompts and defaults

Press **Enter** to accept each displayed default.

| Prompt | Default / expected input |
| --- | --- |
| Image path | `/var/lib/libvirt/images` |
| Image suffix | `qcow2`; `.qcow2` is also accepted |
| Machine to copy | Required; source basename with or without the selected suffix |
| New machine name | Required; new libvirt name and disk basename, without suffix |
| OS info | `ubuntu24.04` |
| vCPUs | `6` |
| Memory in MiB | `6144` (6 GiB) |
| Continue? `[y/N]` | Enter aborts; only a single `y` or `Y` continues |

After the path and suffix prompts, matching images are listed without their
suffix. Both images use the selected directory:
`<source>.<suffix>` → `<new-name>.<suffix>`. Use simple names without path separators.

## Safety checks

Before copying, the script checks root privileges, directory existence, matching
images, nonempty names, source-file existence, target-path absence, and positive
integer CPU/memory values. It displays the complete configuration for confirmation.
Validation failures exit with an error; cancellation exits successfully.

Verify source shutdown, available resources, bridge readiness and a unique
libvirt VM name yourself. These are not checked by the script. Command failures
stop execution through `set -euo pipefail`; partial images or a created VM may
remain and require manual inspection before retrying. There is no automatic rollback.

## Workflow

1. Copy the source image to the new target with `cp`; the source is retained.
2. Prepare only the copied image:

   ```bash
   virt-sysprep --operations all,-user-account,-ssh-userdir -a "$TARGET_IMAGE"
   ```

   Disabling `user-account` and `ssh-userdir` keeps accounts and users' `.ssh`
   directories. SSH host keys are still removed for regeneration on boot.
   **`all` also enables nondefault cleanup, including filesystem UUID changes
   that can prevent boot.** Other guest data/settings may be removed; review
   `virt-sysprep --list-operations` and test your template. See the
   [virt-sysprep manual](https://libguestfs.org/virt-sysprep.1.html#OPERATIONS).

3. Run `virt-install --import` with the selected name, OS info, CPU and memory.
   The script uses `qemu:///system`, a VirtIO disk, VNC graphics, and a VirtIO NIC
   on `virbr0`. Import uses the existing OS rather than installing one. The
   hard-coded `size=45` does **not** resize the existing copied disk. See the
   [virt-install manual](https://github.com/virt-manager/virt-manager/blob/main/man/virt-install.rst).

## Example session

Blank responses below mean pressing Enter. The configuration summary and tool
output are shortened.

```text
$ sudo ./copy-vm.sh
Image path [/var/lib/libvirt/images/] (Press Enter = default):
Image suffix [qcow2] (Press Enter = default):

Available *.qcow2 images in:
  /var/lib/libvirt/images

  - ubuntu-template

Machine to copy: ubuntu-template
New machine name: server03

VM configuration
Press Enter without entering a value to use the shown default.

OS info [ubuntu24.04] (Press Enter = default):
vCPUs [6] (Press Enter = default):
Memory in MiB [6144] (Press Enter = default):

[configuration summary]
Continue? [y/N]: y

Copying machine image...
Preparing copied machine with virt-sysprep...
Creating VM 'server03'...
[tool output]
Done.
```

## Notes

- Preserved accounts and SSH directories retain credentials and authorized keys. Review these, the guest hostname and network configuration after cloning.
- Adjust the script if another bridge, graphics type, firmware or multiple disks are needed. VM autostart on host boot is not enabled.
- `virt-install` may launch or wait for a console, depending on the environment. Manage the resulting VM with `virt-manager` or `sudo virsh --connect qemu:///system list --all`.

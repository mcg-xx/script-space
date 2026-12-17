<!-- TOC start -->

- [csv](#csv)
   * [Get last column with regex](#get-last-column-with-regex)
- [edr](#edr)
   * [Test EDR with EICAR file](#test-edr-with-eicar-file)
- [uv](#uv)
   * [Specific versions with multiline commands in python](#specific-versions-with-multiline-commands-in-python)
   * [Get cached python versions (Alias variant)](#get-cached-python-versions-alias-variant)
- [scp](#scp)
   * [Copy folder and sub-folders](#copy-folder-and-sub-folders)
- [ssh](#ssh)
   * [Local port forwarding (Background)](#local-port-forwarding-background)
   * [Reverse method](#reverse-method)
- [Linux/Unix](#linuxunix)
   * [Write stream of text to specific port (Connection testing SIEM)](#write-stream-of-text-to-specific-port-connection-testing-siem)
   * [Write stream of data in a background job (Connection testing SIEM)](#write-stream-of-data-in-a-background-job-connection-testing-siem)
   * [Find the path of a background process (Job)](#find-the-path-of-a-background-process-job)
   * [Fast creating directory and executable file inside](#fast-creating-directory-and-executable-file-inside)
      + [Parameter minus in command structure](#parameter-minus-in-command-structure)
      + [xargs](#xargs)
         - [xargs: Usage Example](#xargs-usage-example)
         - [xargs: Delete every file with a certain pattern in a directory](#xargs-delete-every-file-with-a-certain-pattern-in-a-directory)
      + [Output and follow every file in path](#output-and-follow-every-file-in-path)
      + [Pipestatus output of every command](#pipestatus-output-of-every-command)
   * [Useful history file manipulations](#useful-history-file-manipulations)
      + [Deactivation](#deactivation)
      + [Immediate saving](#immediate-saving)
         - [Note:](#note)
      + [Warning!](#warning)
   * [Resize disk](#resize-disk)
   * [Ignore case with autocomplete](#ignore-case-with-autocomplete)
   * [echo alternative](#echo-alternative)
   * [QEMU and KVM clone machine via CLI](#qemu-and-kvm-clone-machine-via-cli)
   * [Show process time elapsed](#show-process-time-elapsed)
   * [Use rsync and ignore things from a specific file](#Use-rsync-and-ignore-things-from-a-specific-file)
   * [rsync change ssh port](#rsync-change-ssh-port)
   * [Load environment variables from file](#load-environment-variables-from-file)
- [Microsoft](#microsoft)
   * [Useful sites:](#useful-sites)
   * [Windows](#windows)
      + [Windows subsystem for Linux](#Windows-subsystem-for-Linux)
      + [Windows subsystem for Linux - Intune](#Windows-subsystem-for-Linux---Intune)
      + [Find out which installation language has been used](#find-out-which-installation-language-has-been-used)
      + [History](#history)
      + [Remove Xbox Gaming Overlay](#remove-xbox-gaming-overlay)
      + [Copy last n-hours of event log channel](#copy-last-n-hours-of-event-log-channel)
      + [Start settings application via CLI](#start-settings-application-via-cli)
      + [Send unlimited HTTP requests](#send-unlimited-http-requests)
- [Elastic](#elastic)
   * [Lucene syntax examples](#lucene-syntax-examples)
- [Swimlane](#swimlane)
   * [Useful sites for Widgets](#useful-sites-for-widgets)
- [Check open ports (GRC)](#check-open-ports-grc)
- [Check external ip address](#check-external-ip-address)
- [Regular expressions](#regular-expressions)
   * [Negative Lookahead](#negative-lookahead)
      + [Negative Lookahead example](#negative-lookahead-example)
   * [Negative lookbehind](#negative-lookbehind)
      + [Negative lookbehind example](#negative-lookbehind-example)
- [Detection Rules and Use Cases](#Detection-Rules-and-Use-Cases)
<!-- TOC end -->

# [csv](#csv)

## [Get last column with regex](#Get-last-column-with-regex)
* Extract the last column from a .csv file
```regex
^.*,([^,\r\n]*)$

# Replace with first capture group: \1
```

* IMPORTANT: Will not work when there is something like this inside the .csv file:

```csv
header1,header2
"text 1, text 1.1",text2
```

# [edr](#edr)

## [Test EDR with EICAR file](#Test-EDR-with-EICAR-file)
* Execute the following command on a Linux/Windows host.

```shell
echo 'X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*' > eicar.txt
```

# [uv](#uv)

## [Specific versions with multiline commands in python](#specific-versions-with-multiline-commands-in-python)
* Minimum version 3.7

```python
uvx python@3.08 -c "import random; print(random.randint(0,12))"
uvx python@3.12 -c "import random; print(random.randint(0,12))"
```

## [Get cached python versions (Alias variant)](#get-cached-python-versions-alias-variant)
* Versions are saved in: `~/.cache/uv/environments-v2/`

```bash
alias uv_cached="grep -h '^version_info' ~/.cache/uv/environments-v2/*/*/pyvenv.cfg | cut -d '=' -f2 | tr -d ' '"
```

# [scp](#scp)

## [Copy folder and sub-folders](#copy-folder-and-sub-folders)

* Copy folder with all sub-folders to another machine

```powershell
scp -r "$env:USERPROFILE/Downloads/folder/" USERNAME@192.168.136.134:/home/USERNAME/folder/
```

# [ssh](#ssh)

## [Local port forwarding (Background)](#local-port-forwarding-background)

* localhost:15432 ──SSH──▶ testuser1@192.168.2.123:5432

```bash
ssh -N -L 15432:localhost:5432 testuser1@192.168.2.123
```

## [Reverse method](#reverse-method)

* testuser1@192.168.2.123:5432 ──SSH──▶ localhost:15432

```bash
ssh -R 5432:localhost:15432 testuser1@192.168.2.123
```

# [Linux/Unix](#linuxunix)

## [Write stream of text to specific port (Connection testing SIEM)](#write-stream-of-text-to-specific-port-connection-testing-siem)

```bash
logger --server localhost --port 9514 --tcp
```

## [Write stream of data in a background job (Connection testing SIEM)](#write-stream-of-data-in-a-background-job-connection-testing-siem)

```bash
while true; do echo "Test5" | nc -u 0.0.0.0 19999 -q0; sleep 1; done &
```

## [Find the path of a background process (Job)](#find-the-path-of-a-background-process-job)
- Shows the current jobs and their corresponding PID (Process ID)

```bash
# 1. command
jobs -l
# Output example:
# [1]+  2222 Stopped                 vi script.sh
## PID = 2222

# 2. command
ls -l /proc/2222/cwd
# Output example:
# lrwxrwxrwx 1 username_x username_x 0 Aug  2 22:22 /proc/2222/cwd -> /home/username_x/my_scripts
```

## [Fast creating directory and executable file inside](#fast-creating-directory-and-executable-file-inside)

```bash
mkdir DIRECTORY_NAME && cd $_ && touch FILENAME && chmod +x $_ && vi $_
```

### [Parameter minus in command structure](#parameter-minus-in-command-structure)

* The dash is kind of like a parameter in this case

```bash
echo test1 > foo.txt
echo test2 > bar.txt
echo hello | cat foo.txt - bar.txt
# Output:
# test1
# hello
# test2
```

### [xargs](#xargs)

#### [xargs: Usage example](#xargs-usage-example)

* Many commands output lists of filenames, strings, or tokens separated by newlines. But other commands expect arguments on a single line. xargs bridges this gap.
* `xargs` collapses whitespace (Including newlines) into spaces by default.

```bash
first_command | xargs [options] [second_command]
```

```bash
echo -e "dir1\ndir2\ndir3" | xargs mkdir
# Output: 
# Three directories "dir1", "dir2" and "dir3"
```

#### [xargs: Delete every file with a certain pattern in a directory](#xargs-delete-every-file-with-a-certain-pattern-in-a-directory)

```bash
find -name "*.txt" | xargs rm
```

### [Output and follow every file in path](#output-and-follow-every-file-in-path)

```bash
tail -f ./*.log*
```

### [Pipestatus output of every command](#pipestatus-output-of-every-command)

* Example:
```bash
true | false | true | false
echo "${PIPESTATUS[@]}"
# Output: 
# 0 | 1 | 0 | 1
```


## [Useful history file manipulations](#useful-history-file-manipulations)

* Source: [URL](https://wiki.ubuntuusers.de/Bash/#Deaktivierung)

### [Deactivation](#deactivation)
Under certain circumstances it can make sense to disable the Bash history, at least for **root**. To do this, you need to add the following line to the file `~/.bashrc`.

```bash
unset HISTFILE
```

and delete the file `~/.bash_history`.

### [Immediate saving](#immediate-saving)

You can also configure the history to be saved immediately after the execution of each command. This helps, for example, with the problem in some versions such as Ubuntu 14.04 and other variants where the history is not saved unless you type exit. Another advantage is that the complete history can be made available directly in newly opened terminal tabs, even if the other tabs have not yet been closed. 

To do this, add the following line to the file `~/.bashrc`:

```bash
PROMPT_COMMAND="history -a"
```

If you want the history from all tabs or windows that are open in parallel to be saved after each command and thus made immediately available to every other already opened tab-without having to open a new tab-add the following line instead:

```bash
PROMPT_COMMAND="history -a; history -c; history -r"
```

#### [Note:](#note)

In this case, the temporary history list is first appended to and saved in the history file. Then the history list is cleared, and finally the complete history is reloaded from the history file so that the full history is immediately available in the scrollable list.
Although this solution may initially sound like the most advantageous for many purposes, it has the drawback that repeating the last command from the same tab using the arrow keys is no longer directly possible. Commands from other tabs may be inserted ahead of it, meaning you may have to press the Up arrow multiple times.

### [Warning!](#warning)
If, for example, this was a delete command for the current directory, confirming the wrong command carelessly can have very undesirable consequences.
However, this approach makes all commands, options, and parameters immediately available in all tabs, without having to copy them into new tabs when they are needed there for further operations. To do this, it is sufficient to briefly press enter once in the tab where you need the complete history from all tabs immediately, so that the history from all tabs is reloaded there.

Combining history for all Bash instances
When working with multiple terminals at the same time, each terminal normally keeps its own separate history. However, all commands can be merged into a single history. To do this, add the following line at the end of `~/.bashrc`:

```bash
PROMPT_COMMAND="history -a; history -c; history -r; $PROMPT_COMMAND"
```

With history -a, the current Bash session's history is appended to a shared history file. Then history -c clears the history of the terminal window, and history -r reloads the entire, complete history.


## [Resize disk](#resize-disk)

1. Get current disk space with:

```bash
df -h
```

2. Check possible disk space with:

```bash
lsblk
```

3. Expand it with the following commands:

```bash
sudo pvresize /dev/vda3
```

```bash
sudo lvextend -l +100%FREE -r /dev/mapper/ubuntu--vg-ubuntu--lv
```

## [Ignore case with autocomplete](#ignore-case-with-autocomplete)

1. Create a file named `.inputrc` inside the home folder of the user
2. Input the following line inside the file:

```bash
set completion-ignore-case on
```

3. Another variant is to add the following into `.bashrc`

```bash
# Ignore case with autocomplete
bind 'set completion-ignore-case on'
```

## [echo alternative](#echo-alternative)

```bash
nc -q0 -v localhost 41001 <<< "hello"
# Aquivalent to this
echo "hello" | nc -q0 -v localhost 41001
```

## [QEMU and KVM clone machine via CLI](#qemu-and-kvm-clone-machine-via-cli)

* Copies and setups a cloned machine. Adjust the values accordingly.
* Manual page: [Link](https://linux.die.net/man/1/virt-install)

```bash
# Copy the machine image
cp /var/lib/libvirt/images/<MACHINE_TO_COPY>.qcow2 /var/lib/libvirt/images/<NEW_MACHINE>.qcow2

# Prepare the new machine
# Ignores the user-account and ssh-userdir. ssh-userdir can be removed but without user-account there is no user after copying
virt-sysprep --operations all,-user-account,-ssh-userdir -a /var/lib/libvirt/images/<NEW_MACHINE>.qcow2

# Values for the new machine
virt-install \
--connect=qemu:///system \
--name <NEW_MACHINE> \
--memory 6144 \
--osinfo=ubuntu24.04 \
--vcpus=6 \
--disk path=/var/lib/libvirt/images/<NEW_MACHINE>.qcow2,bus=virtio,size=45 \
--graphics vnc \
--network bridge=virbr0,model=virtio \
--import

# Can be started from CLI like this:
virsh --connect qemu:///system start <NEW_MACHINE>
```

## [Show process time elapsed](#show-process-time-elapsed)

```bash
ps -p <PID> -o etime
```

## [Use rsync and ignore things from a specific file](#Use-rsync-and-ignore-things-from-a-specific-file)

```bash
rsync -av --filter=':- .gitignore' ./source/ ./destination/
```

## [rsync change ssh port](#rsync-change-ssh-port)

```bash
rsync -av -e "ssh -p 2222" ./ user@remote-host:/path/to/remote/directory/
```

## [Load environment variables from file](#load-environment-variables-from-file)

- Automatically export variables.
- With `source .env` read and execute the file in the current shell. 
- `set +a` turns automatic exporting off again.

```bash
set -a
source .env
set +a
```

# [Microsoft](#microsoft)

## [Useful sites:](#useful-sites)

Changes of the last 12 months:
- https://www.microsoft.com/licensing/terms/product/changes/EAEAS

Windows updates
- https://learn.microsoft.com/en-us/windows/release-health/windows-message-center

Entra Roles - Least privileged
- https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/delegate-by-task
- https://entrarolelens.aboutcloud.io/

Azure Updates:
- https://azure.microsoft.com/en-us/updates

M365 - Roadmap:
- https://www.microsoft.com/de-de/microsoft-365/roadmap#Roadmap

M365 - Message Center + Roadmap:
- https://mc.merill.net/

Azure Portals - List of Microsoft portals:
- https://msportals.io/

Azure Portals - List of Microsoft portals: + Browser extension:
- https://cmd.ms/

PowerShell modules for Azure & M365 - keep track of the current Official Microsoft PowerShell modules to administer M365 and Azure:
- https://msshells.net/

X-Ray vision into Microsoft Graph API calls:
- https://graphxray.merill.net/

Test automation for M365 security posture:
- https://maester.dev/

Graph agent skill:
- https://www.skills.sh/merill/msgraph/msgraph

Azure certification questions:
- https://drilling-azure.de/practice/

Install winget on Windows 11 IoT Enterprise LTSC
- https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/deployment/install-winget-windows-iot

Microsoft icons
- https://msicons.com/

Microsoft Message Center
- https://msmessagecenter.com/
- https://mc.merill.net/

Microsoft docs changes
- https://msdocstracker.com/

Microsoft role mappings (Entra ID to Graph API permissions)
- https://msadminroles.com/

## [Windows](#windows)

### [Windows subsystem for Linux (WSL)](#Windows-subsystem-for-Linux)

#### [Windows subsystem for Linux - Intune](#Windows-subsystem-for-Linux-Intune)
* [Link to official Microsoft documentation](https://learn.microsoft.com/en-us/windows/wsl/intune)

### [Find out which installation language has been used](#find-out-which-installation-language-has-been-used)
* [LCID - Overview](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-lcid/63d3d639-7fd2-4afb-abbe-0d5b5551eef8)

```powershell
# Read the install language (hex LCID, e.g. 0409 = en-US | 0407 = de-DE)
$installLang = Get-ItemProperty `
    -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Nls\Language' `
    -Name 'InstallLanguage'

$installLangCode = $installLang.InstallLanguage
$installLangCode
```

### [History](#history)

- Shows path of the history file from the current process (Terminal, PowerShell extension for VSCode, ...)
- INFO: `Get-History` shows only the history of the current session, not the complete history!

```powershell
(Get-PSReadLineOption).HistorySavePath
```

### [Remove XBox Gaming Overlay](#remove-xbox-gaming-overlay)

- Removes the XBox gaming overlay from the system (Win + G)

```powershell
Get-AppxPackage -AllUsers Microsoft.XboxGamingOverlay | Remove-AppxPackage
```

### [Copy last n-hours of event log channel](#copy-last-n-hours-of-event-log-channel)

- Copies the last n-hours into a file.

```powershell
wevtutil.exe epl 'Windows PowerShell' C:\Temp\Security_last2h.evtx /q:"*[System[TimeCreated[timediff(@SystemTime) <= 7200000]]]" /ow:true
# 7200000 = 2 hours in milliseconds
```

### [Start settings application via CLI](#start-settings-application-via-cli)

- Start the settings application of Windows from a CLI
- List of available URI references (E.g., windowsupdate): [Link](https://learn.microsoft.com/en-us/windows/apps/develop/launch/launch-settings#ms-settings-uri-scheme-reference)

```powershell
# General start
start ms-settings:
# Open windows update section
start ms-settings:windowsupdate
```

### [Send unlimited HTTP requests](#send-unlimited-http-requests)

- Send basic HTTP requests to a HTTP endpoint and wait 1 second after each request

```powershell
while($true){$r=iwr http://127.0.0.1:9992 -UseBasicParsing;if($r.StatusCode -ne 200){break};Start-Sleep -Seconds 1}
```


# [Elastic](#elastic)

## [Lucene syntax examples](#lucene-syntax-examples)

* Source: [Link](https://mpolinowski.github.io/docs/DevOps/Elasticsearch/2022-02-04--kibana-v8-search-queries/2022-02-04/#lucene-query-language)

> Deactivate KQL in the Kibana Discover tab to activate the Lucene Query Syntax.

**Task** | **Query**
--- | ---
Use Proximity Search distance threshold when terms are separated | `"forbidden 5.9.61.232" ~2`

![Elastic - Proximity search - Example](_QUICKLETS_pics/_quick_elastic_lucene_proximity_search.png)

**Task** | **Query**
--- | ---
Use Wildcards | `agent.ephemeral_id:b59445f4-*`
Inclusive Range Queries | `user_agent.version:[1.0 TO 1.1]`
Exclusive Range Queries | `http.response.status_code:{299 TO 500}`
Mixed Range Queries | `{1.0 TO 1.1]`
Use Wildcards with Range Queries | `destination.port:[80 TO *]`
Check if field Exists | `_exists_ : agent.hostname`
Check if field not Exists | `NOT _exists_ : agent.hostname`
Use Fuzzy Searches to get around typos or mal-formatted terms | `url.path:\/16-mm-w-o-ir-filter-1523.ht~2`
Use Fuzzy Searches all sub-versions of an agent | `agent.version:8.0~2`
Boost term weights | `destination.port:(9200^9 OR 443)`
Use Regex to find all single lower case characters and numbers from 0 to 9 | `/[a-z0-9]/`
Regex for valid IPv4 addresses* | `/(([0-2]*[0-9]+[0-9]+)\.([0-2]*[0-9]+[0-9]+)\.([0-2]*[0-9]+[0-9]+)\.([0-2]*[0-9]+[0-9]+))/`
Regex to find all versions between 7 and 8 | `agent.version:/[7-8]\.[0-9]\.[0-9]/`


# [Swimlane](#swimlane)

## [Useful sites for Widgets](#usefule-sites-for-widgets)

- [Swimlane - SwimlaneElement Guide](https://swimlane.github.io/custom-widgets/swimlane-element/)
- [Swimlane - Custom Widget - Header](https://swimlane.github.io/custom-widgets/local/header-chart/)

# [Check open ports (GRC)](#check-open-ports-grc)

- Checks open ports, e.g. tests open ports from 0-1055
- Link: [Check ports](https://www.grc.com/shieldsup)

# [Check external ip address](#check-external-ip-address)

```bash
# 1
curl ifconfig.me/all
# 2
curl ipinfo.io
```

```powershell
# 1
(Invoke-WebRequest ifconfig.me/all).Content
# 2
(Invoke-WebRequest ipinfo.io).Content
```

# [Regular expressions](#regular-expressions)

## [Negative Lookahead](#negative-lookahead)

```regex
: (?!closed)
```

This matches `: ` only when it is **not followed by** the word `closed`.

### [Negative Lookahead example](#negative-lookahead-example)

Input:

```text
status: open
status: closed
```

Behavior:

- Matches `: ` in `status: open`
- Does not match `: ` in `status: closed`

## [Negative Lookbehind](#negative-lookbehind)

```regex
(?<!closed): 
```

This matches `: ` only when it is **not immediately preceded by** the word `closed`.

### [Negative Lookbehind example](#negative-lookbehind-example)

Input:

```text
open: test
closed: test
```

Behavior:

- Matches `: ` in `open: test`
- Does not match `: ` in `closed: test`

# [Detection Rules and Use Cases](#Detection-Rules-and-Use-Cases)

- [Azure Application Credential Modification](https://elastic.github.io/detection-rules-explorer/rules/1a36cace-11a7-43a8-9a10-b497c5a02cd3)
- [Azure Diagnostic Settings Deletion](https://elastic.github.io/detection-rules-explorer/rules/5370d4cd-2bb3-4d71-abf5-1e1d0ff5a2de)
- [Azure Resource Group Deletion](https://elastic.github.io/detection-rules-explorer/rules/bb4fe8d2-7ae2-475c-8b5d-55b449e4264f)
- [BloodHound Suite User-Agents Detected](https://elastic.github.io/detection-rules-explorer/rules/c28750fa-4092-11f0-aca6-f661ea17fbcd)
- [Entra ID Global Administrator Role Assigned](https://elastic.github.io/detection-rules-explorer/rules/04c5a96f-19c5-44fd-9571-a0b033f9086f)
- [Entra ID MFA Disabled for User](https://elastic.github.io/detection-rules-explorer/rules/dafa3235-76dc-40e2-9f71-1773b96d24cf)
- [Entra ID User Signed In from Unusual Device](https://elastic.github.io/detection-rules-explorer/rules/72c91fc0-4ac0-11f0-811f-f661ea17fbcd)
- [Excessive Microsoft 365 Mailbox Items Accessed](https://elastic.github.io/detection-rules-explorer/rules/7fc95782-4bd1-11f0-9838-f661ea17fbcd)
- [Microsoft Entra ID Exccessive Account Lockouts Detected](https://elastic.github.io/detection-rules-explorer/rules/2d6f5332-42ea-11f0-b09a-f661ea17fbcd)
- [Microsoft Entra ID MFA TOTP Brute Force Attempts](https://elastic.github.io/detection-rules-explorer/rules/3fac01b2-b811-11ef-b25b-f661ea17fbce)
- [Microsoft Entra ID Sign-In Brute Force Activity](https://elastic.github.io/detection-rules-explorer/rules/cca64114-fb8b-11ef-86e2-f661ea17fbce)
- [Multiple Microsoft 365 User Account Lockouts in Short Time Window](https://elastic.github.io/detection-rules-explorer/rules/de67f85e-2d43-11f0-b8c9-f661ea17fbcc)
- [O365 Mailbox Audit Logging Bypass](https://elastic.github.io/detection-rules-explorer/rules/675239ea-c1bc-4467-a6d3-b9e2cc7f676d)
- [Suspicious Mailbox Permission Delegation in Exchange Online](https://elastic.github.io/detection-rules-explorer/rules/0ce6487d-8069-4888-9ddd-61b52490cebc)
- [Sophos + Port Scan Detected](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Sophos%20XG%20Firewall/Analytic%20Rules/PortScanDetected.yaml)
- [Sophos + Excessive Amount of Denied Connections from a Single Source](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Sophos%20XG%20Firewall/Analytic%20Rules/ExcessiveAmountofDeniedConnectionsfromASingleSource.yaml)
- [Syslog + Sophos, ... + SSH - Potential Brute Force](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Syslog/Analytic%20Rules/ssh_potentialBruteForce.yaml)
- [Syslog + Sophos, ... + Failed logon attempts in authpriv](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Syslog/Analytic%20Rules/FailedLogonAttempts_UnknownUser.yaml)
- [Syslog + Sophos, ... + SFTP File transfer above threshold](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Syslog/Analytic%20Rules/sftp_file_transfer_above_threshold.yaml)
- [Azure - Unusual Volume of file deletion by users](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Microsoft%20Defender%20XDR/Analytic%20Rules/Impact/AnomalousVoulmeOfFileDeletion.yaml)
- [Azure - Files Copied to USB Drives](https://github.com/Azure/Azure-Sentinel/blob/master/Solutions/Microsoft%20Defender%20XDR/Analytic%20Rules/Exfiltration/FilesCopiedToUSBDrives.yaml)

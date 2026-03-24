# Info - Useful commands

# uv 

## Specific versions with multiline commands in python
* Minimum version 3.7

```python
uvx python@3.08 -c "import random; print(random.randint(0,12))"
uvx python@3.12 -c "import random; print(random.randint(0,12))"
```

## Get cached python versions (Alias variant)
* Versions are saved in: `~/.cache/uv/environments-v2/`

```bash
alias uv_cached="grep -h '^version_info' ~/.cache/uv/environments-v2/*/*/pyvenv.cfg | cut -d '=' -f2 | tr -d ' '"
```

# scp 

## Copy folder + sub-folders

* Copy folder with all sub-folders to another machine

```powershell
scp -r "$env:USERPROFILE/Downloads/folder/" USERNAME@192.168.136.134:/home/USERNAME/folder/
```

# ssh

## Local port forwarding (Background)

* localhost:15432 ──SSH──▶ testuser1@192.168.2.123:5432

```bash
ssh -N -L 15432:localhost:5432 testuser1@192.168.2.123
```

## Reverse method

* testuser1@192.168.2.123:5432 ──SSH──▶ localhost:15432

```bash
ssh -R 5432:localhost:15432 testuser1@192.168.2.123
```

# Linux/Unix

## Write stream of text to specific port (Connection testing SIEM)

```bash
logger --server localhost --port 9514 --tcp
```

## Find the path of a background process (Job)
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

## Fast creating directory + executable file inside

```bash
mkdir DIRECTORY_NAME && cd $_ && touch FILENAME && chmod +x $_ && vi $_
```

### Parameter "-" in command structure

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

### xargs

#### Usage - Example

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

#### Delete every file with a certain pattern in a directory

```bash
find -name "*.txt" | xargs rm
```

### Output and follow every file in path

```bash
tail -f ./*.log*
```

## Useful history file manilpulations

* Source: [URL](https://wiki.ubuntuusers.de/Bash/#Deaktivierung)

### Deactivation
Under certain circumstances it can make sense to disable the Bash history, at least for **root**. To do this, you need to add the following line to the file `~/.bashrc`.

```bash
unset HISTFILE
```

and delete the file `~/.bash_history`.

### Immediate saving

You can also configure the history to be saved immediately after the execution of each command. This helps, for example, with the problem in some versions such as Ubuntu 14.04 and other variants where the history is not saved unless you type exit. Another advantage is that the complete history can be made available directly in newly opened terminal tabs, even if the other tabs have not yet been closed. 

To do this, add the following line to the file `~/.bashrc`:

```bash
PROMPT_COMMAND="history -a"
```

If you want the history from all tabs or windows that are open in parallel to be saved after each command and thus made immediately available to every other already opened tab—without having to open a new tab—add the following line instead:

```bash
PROMPT_COMMAND="history -a; history -c; history -r"
```

#### Note:

In this case, the temporary history list is first appended to and saved in the history file. Then the history list is cleared, and finally the complete history is reloaded from the history file so that the full history is immediately available in the scrollable list.
Although this solution may initially sound like the most advantageous for many purposes, it has the drawback that repeating the last command from the same tab using the arrow keys is no longer directly possible. Commands from other tabs may be inserted ahead of it, meaning you may have to press the Up arrow multiple times.

### Warning!
If, for example, this was a delete command for the current directory, confirming the wrong command carelessly can have very undesirable consequences.
However, this approach makes all commands, options, and parameters immediately available in all tabs, without having to copy them into new tabs when they are needed there for further operations. To do this, it is sufficient to briefly press ⏎ once in the tab where you need the complete history from all tabs immediately, so that the history from all tabs is reloaded there.

Combining history for all Bash instances
When working with multiple terminals at the same time, each terminal normally keeps its own separate history. However, all commands can be merged into a single history. To do this, add the following line at the end of `~/.bashrc`:

```bash
PROMPT_COMMAND="history -a; history -c; history -r; $PROMPT_COMMAND"
```

With history -a, the current Bash session’s history is appended to a shared history file. Then history -c clears the history of the terminal window, and history -r reloads the entire, complete history.

# Microsoft

## Useful sites:

- https://www.microsoft.com/licensing/terms/product/changes/EAEAS
- https://learn.microsoft.com/en-us/windows/release-health/windows-message-center

## Windows

### Find out which installation language has been used
* [LCID - Overview](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-lcid/63d3d639-7fd2-4afb-abbe-0d5b5551eef8)

```powershell
# Read the install language (hex LCID, e.g. 0409 = en-US | 0407 = de-DE)
$installLang = Get-ItemProperty `
    -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Nls\Language' `
    -Name 'InstallLanguage'

$installLangCode = $installLang.InstallLanguage
$installLangCode
```

### History 

- Shows path of the history file from the current process (Terminal, PowerShell extension for VSCode, ...)
- INFO: `Get-History` shows only the history of the current session, not the complete history!

```powershell
(Get-PSReadLineOption).HistorySavePath
```

# Elastic

## Lucene syntax examples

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


# Swimlane

## Usefule sites - Widgets:

- [Swimlane - SwimlaneElement Guide](https://swimlane.github.io/custom-widgets/swimlane-element/)
- [Swimlane - Custom Widget - Header](https://swimlane.github.io/custom-widgets/local/header-chart/)

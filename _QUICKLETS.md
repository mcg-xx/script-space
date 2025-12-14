# Info - Useful commands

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

## Parameter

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

## xargs usage - Example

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

## Delete every file with a certain pattern in a directory

```bash
find -name "*.txt" | xargs rm
```

## Windows - Find out which installation language has been used
* [LCID - Overview](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-lcid/63d3d639-7fd2-4afb-abbe-0d5b5551eef8)

```powershell
# Read the install language (hex LCID, e.g. 0409 = en-US | 0407 = de-DE)
$installLang = Get-ItemProperty `
    -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Nls\Language' `
    -Name 'InstallLanguage'

$installLangCode = $installLang.InstallLanguage
$installLangCode
```

## uv - Specific versions with multiline commands in python
* Minimum version 3.7

```python
uvx python@3.08 -c "import random; print(random.randint(0,12))"
uvx python@3.12 -c "import random; print(random.randint(0,12))"
```

## uv - Get cached python versions (Alias variant)
* Versions are saved in: `~/.cache/uv/environments-v2/`

```bash
alias uv_cached="grep -h '^version_info' ~/.cache/uv/environments-v2/*/*/pyvenv.cfg | cut -d '=' -f2 | tr -d ' '"
```

## ssh - Local port forwarding (Background)

* localhost:15432 ──SSH──▶ testuser1@192.168.2.123:5432

```bash
ssh -N -L 15432:localhost:5432 testuser1@192.168.2.123
```

### Reverse method

* testuser1@192.168.2.123:5432 ──SSH──▶ localhost:15432

```bash
ssh -R 5432:localhost:15432 testuser1@192.168.2.123
```
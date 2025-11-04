# Info
* Useful commands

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
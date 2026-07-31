#!/usr/bin/env bash

######
# 1. Optional: Disables Windows path
# 2. Renames the hostname of the WSL machine
# 3. Reboots the WSL machine
######

# Path to /etc/wsl.conf
WSL_CONF_PATH="/etc/wsl.conf"

# If wsl.conf does not exist, create it
if [ ! -f "$WSL_CONF_PATH" ]; then
    echo "wsl.conf does not exist. Creating file..."
    sudo touch "$WSL_CONF_PATH"
fi

# Ask user whether Windows PATH should be removed
read -p "Do you want to disable the Windows PATH integration (appendWindowsPath = false)? (y/n): " disable_windows_path

if [[ "$disable_windows_path" == "y" || "$disable_windows_path" == "Y" ]]; then

    # Check if the [interop] section exists
    if grep -q "^\[interop\]" "$WSL_CONF_PATH"; then
        echo "[interop] section found."
    else
        echo -e "\n[interop]" | sudo tee -a "$WSL_CONF_PATH" > /dev/null
    fi

    # Replace or append appendWindowsPath
    if grep -q -E "^\s*appendWindowsPath\s*=" "$WSL_CONF_PATH"; then
        sudo sed -i "s/^\s*appendWindowsPath\s*=.*/appendWindowsPath = false/" "$WSL_CONF_PATH"
    else
        echo "appendWindowsPath = false" | sudo tee -a "$WSL_CONF_PATH" > /dev/null
    fi

    WINDOWS_PATH_DISABLED=true
else
    WINDOWS_PATH_DISABLED=false
fi

# Check if the [network] section exists
if grep -q "^\[network\]" "$WSL_CONF_PATH"; then
    echo "[network] section found in $WSL_CONF_PATH."
else
    echo "[network] section not found. Adding [network]..."
    echo -e "\n[network]" | sudo tee -a "$WSL_CONF_PATH" > /dev/null
fi

# Read current settings from the file
current_hostname=$(grep -E "^\s*hostname\s*=" "$WSL_CONF_PATH" | head -n 1 | awk -F'=' '{print $2}' | tr -d ' ')
current_generateHosts=$(grep -E "^\s*generateHosts\s*=" "$WSL_CONF_PATH" | head -n 1 | awk -F'=' '{print $2}' | tr -d ' ')

if [ -n "$current_hostname" ]; then
    echo "Current hostname: $current_hostname"
fi

if [ -n "$current_generateHosts" ]; then
    echo "Current generateHosts: $current_generateHosts"
fi

# Ask user if the hostname should be changed
read -p "Do you want to change the hostname or generateHosts of the WSL instance? (y/n): " change_hostname_or_generate_hosts
if [[ "$change_hostname_or_generate_hosts" == "y" || "$change_hostname_or_generate_hosts" == "Y" ]]; then
    read -p "Should the current hostname be overwritten? (y/n): " overwrite_hostname
    if [[ "$overwrite_hostname" == "y" || "$overwrite_hostname" == "Y" ]]; then
        read -p "Enter the new hostname: " new_hostname
        if [[ -z "$new_hostname" ]]; then
            echo "Hostname cannot be empty. Exiting."
            exit 1
        fi
        # If a hostname entry exists, replace it, otherwise append it
        if grep -q -E "^\s*hostname\s*=" "$WSL_CONF_PATH"; then
            sudo sed -i "s/^\s*hostname\s*=.*/hostname = $new_hostname/" "$WSL_CONF_PATH"
        else
            echo "hostname = $new_hostname" | sudo tee -a "$WSL_CONF_PATH" > /dev/null
        fi
        echo "Hostname has been set to '$new_hostname'."
    else
        echo "Hostname remains unchanged."
    fi
fi

# Ask user if generateHosts should be changed
read -p "Do you want to change the value of generateHosts? (y/n): " change_generateHosts
if [[ "$change_generateHosts" == "y" || "$change_generateHosts" == "Y" ]]; then
    valid_input=false
    while [ "$valid_input" = false ]; do
        read -p "Enter the new value for generateHosts (true/false): " new_generateHosts
        if [[ "$new_generateHosts" == "true" || "$new_generateHosts" == "false" ]]; then
            valid_input=true
        else
            echo "Invalid input. Please enter 'true' or 'false'."
        fi
    done
    # If a generateHosts entry exists, replace it, otherwise append it
    if grep -q -E "^\s*generateHosts\s*=" "$WSL_CONF_PATH"; then
        sudo sed -i "s/^\s*generateHosts\s*=.*/generateHosts = $new_generateHosts/" "$WSL_CONF_PATH"
    else
        echo "generateHosts = $new_generateHosts" | sudo tee -a "$WSL_CONF_PATH" > /dev/null
    fi
    echo "generateHosts has been set to '$new_generateHosts'."
fi

# Reboot WSL instance for changes to take effect
echo "Rebooting WSL instance..."
sudo reboot now

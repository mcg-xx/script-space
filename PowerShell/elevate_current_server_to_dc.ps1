# Script to promote a server to Domain Controller + RDP



# Define parameters
param(
    [Parameter(Mandatory = $true)]
    [string]$DomainName,      # Domain name

    [Parameter(Mandatory = $true)]
    [string]$NetBIOSName,         # NetBIOS name

    [Parameter(Mandatory = $false)]
    [switch]$help
)

# Check if running as Administrator account
$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
if ($CurrentUser -notlike "*\Administrator") {
    Write-Host "ERROR: This script must be executed with the 'Administrator' account." -ForegroundColor Red
    exit 1
}

# Define log file path
$LogFilePath = "C:\temp\logfile_dc.txt"

# Check if the path exists, if not, create it
if (-not (Test-Path -Path (Split-Path -Path $LogFilePath))) {
    New-Item -ItemType Directory -Path (Split-Path -Path $LogFilePath) -Force | Out-Null
}

# Check if the file exists, if not, create it
if (-not (Test-Path -Path $LogFilePath)) {
    New-Item -ItemType File -Path $LogFilePath -Force | Out-Null
}

# Logging function
function Write-Log {
    param([string]$Message)
    $Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $LogMessage = "$Timestamp - $Message"
    Write-Host $LogMessage
    try {
        Add-Content -Path $LogFilePath -Value $LogMessage
    } catch {
        Write-Host "ERROR: Could not write to the log file: $_" -ForegroundColor Red
    }
}

# Start transcript
try {
    $TranscriptFilePath = "C:\temp\transcript_dc.txt"
    Start-Transcript -Path $TranscriptFilePath -Force
    Write-Host "Log file can be found here: $TranscriptFilePath" -ForegroundColor Green
    Start-Sleep -s 2
    Write-Log "INFO: Transcript started at $TranscriptFilePath"
} catch {
    Write-Log "WARNING: Could not start transcript: $_"
}

# Show help if -help is provided
if ($help) {
    Write-Log "INFO: This script promotes a server to a Domain Controller (DC). Use the 'Administrator' account for that."
    Write-Log "Usage: .\script.ps1 -DomainName 'example.com' -NetBIOSName 'EXAMPLE'"
    exit
}

try {
    Write-Log "INFO: Script started."

    # Validate parameters
    if (-not $DomainName) { Write-Log "ERROR: -DomainName is required."; exit 1 }
    if (-not $NetBIOSName) { Write-Log "ERROR: -NetBIOSName is required."; exit 1 }

    # Prompt for Safe Mode Admin password
    Write-Log "INFO: Prompting for Safe Mode Administrator password."
    $SafeModeAdminPassword = Read-Host -Prompt "Enter Safe Mode Administrator password" -AsSecureString

    # Convert password to SecureString
    Write-Log "INFO: Converting password to SecureString."
    $SecurePassword = $SafeModeAdminPassword

    # Install Active Directory feature
    Write-Log "INFO: Installing Active Directory Domain Services..."
    try {
        $adInstallResult = Install-WindowsFeature -Name AD-Domain-Services -IncludeManagementTools -ErrorAction Stop
        Write-Log "INFO: Active Directory Domain Services successfully installed."
    } catch {
        Write-Log "ERROR: Failed to install Active Directory Domain Services: $_"
        Write-Log "DETAILS: $($_.Exception.Message)"
        Write-Log "STACKTRACE: $($_.Exception.StackTrace)"
    }

    # Install DNS role
    Write-Log "INFO: Installing DNS Server role..."
    try {
        $dnsInstallResult = Install-WindowsFeature -Name DNS -IncludeManagementTools -ErrorAction Stop
        Write-Log "INFO: DNS Server role successfully installed."
    } catch {
        Write-Log "ERROR: Failed to install DNS Server role: $_"
        Write-Log "DETAILS: $($_.Exception.Message)"
        Write-Log "STACKTRACE: $($_.Exception.StackTrace)"
    }

    # Enable Remote Desktop
    Write-Log "INFO: Enabling Remote Desktop..."
    Set-ItemProperty -Path 'HKLM:\System\CurrentControlSet\Control\Terminal Server' -Name 'fDenyTSConnections' -Value 0
    Write-Log "INFO: Remote Desktop enabled."

    Write-Log "INFO: Disabling Network Level Authentication..."
    Set-ItemProperty -Path 'HKLM:\System\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' -Name 'UserAuthentication' -Value 0
    Write-Log "INFO: Network Level Authentication disabled."

    Write-Log "INFO: Enabling firewall rule for Remote Desktop..."
    Enable-NetFirewallRule -DisplayGroup "Remote Desktop"
    Write-Log "INFO: Firewall rule for Remote Desktop enabled."

    # Create domain
    Write-Log "INFO: Creating new domain and configuring Domain Controller..."
    try {
        $domainInstallResult = Install-ADDSForest `
            -DomainName $DomainName `
            -DomainNetBIOSName $NetBIOSName `
            -SafeModeAdministratorPassword $SecurePassword `
            -InstallDNS `
            -Force -ErrorAction Stop
        Write-Log "INFO: Domain Controller successfully configured."
    } catch {
        Write-Log "ERROR: Failed to configure Domain Controller: $_"
        Write-Log "DETAILS: $($_.Exception.Message)"
        Write-Log "STACKTRACE: $($_.Exception.StackTrace)"
    }

}
catch {
    Write-Log "ERROR: An error occurred: $_"
    Write-Log "DETAILS: $($_.Exception.Message)"
    Write-Log "STACKTRACE: $($_.Exception.StackTrace)"
    exit 1
}
finally {
    Write-Log "INFO: Script finished."
    try {
        Stop-Transcript
        Write-Log "INFO: Transcript stopped."
        Write-Host "Transcript stopped." -Foreground Green
    } catch {
        Write-Log "WARNING: Could not stop transcript: $_"
    }
}
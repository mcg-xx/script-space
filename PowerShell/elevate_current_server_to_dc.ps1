# Script to elevate the current server to a domain controller with a new domain

# Define parameters
param(
    # Domain name
    [Parameter(Mandatory = $false)]
    [string]$DomainName = "",      

    # NetBIOS-Name
    [Parameter(Mandatory = $false)]
    [string]$NetBIOSName = "",         

    # Password for the Directory Service Restore Mode (DSRM)
    [Parameter(Mandatory = $false)]
    [string]$SafeModeAdminPassword = "",  

    # Help output
    [Parameter(Mandatory = $false)]
    [switch]$help
)

# Show help, if -help or no parameter is added to the script
if ($help -or $PSCmdlet.MyInvocation.BoundParameters.Count -eq 0) {
    Write-Host "INFO: This script elevates a server to a domain controller with a new forest." -ForegroundColor Red
    Write-Host "Usage: .\script.ps1 -DomainName 'example.com' -NetBIOSName 'EXAMPLE' -SafeModeAdminPassword 'Passw0rd123'" -ForegroundColor White
    exit
}

# Validattion of parameters
if (-not $DomainName -or $DomainName -eq "") {
    Write-Host "ERROR: The parameter -DomainName is necessary and must not be empty." -ForegroundColor Red
    exit
}

if (-not $NetBIOSName -or $NetBIOSName -eq "") {
    Write-Host "ERROR: The parameter -NetBIOSName is necessary and must not be empty." -ForegroundColor Red
    exit
}

# Enter secure input of password, if not entered directly
if (-not $SafeModeAdminPassword) {
    Write-Host "Please enter the password of the Directory Service Restore Mode (DSRM):" -ForegroundColor Green
    $SecurePassword = Read-Host -AsSecureString
    if (-not $SecurePassword) {
        Write-Host "ERROR: Password must not be empty." -ForegroundColor Red
        exit
    }
    $SafeModeAdminPassword = $SecurePassword
} else {
    $SafeModeAdminPassword = (ConvertTo-SecureString $SafeModeAdminPassword -AsPlainText -Force)
}

# Adding AD DS feature
Write-Host "Install Active Directory-Domain-Services..." -ForegroundColor Green
Install-WindowsFeature -Name AD-Domain-Services -IncludeManagementTools

# Adding DNS-Role feature
Write-Host "Install DNS-Server-Roles..." -ForegroundColor Green
Install-WindowsFeature -Name DNS -IncludeManagementTools

# Artificial waiting
Start-Sleep -s 2

# Check if server is ready
if (!(Get-WindowsFeature -Name AD-Domain-Services).Installed) {
    Write-Error "AD-Domain-Services could not be installed. Cancel script"
    exit 1
}

# Create domain and set current server as domain controller
Write-Host "Create new domain und configure this server as the domain contorller..." -ForegroundColor Green
Install-ADDSForest `
    -DomainName $DomainName `
    -DomainNetBIOSName $NetBIOSName `
    -SafeModeAdministratorPassword $SafeModeAdminPassword `
    -InstallDNS `
    -Force

# Resttart after installation
Write-Host "Installation finished. Server will be restarted now..." -ForegroundColor Green
Start-Sleep -s 2
Restart-Computer


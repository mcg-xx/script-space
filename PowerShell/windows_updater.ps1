# ============================================
# Windows Update Script mit Logging
# ============================================

# Speicherort für Log-Datei (im ProgramData-Verzeichnis, immer beschreibbar)
$LogPath = "C:\ProgramData\WindowsUpdateLogs"
if (-not (Test-Path $LogPath)) {
    New-Item -Path $LogPath -ItemType Directory -Force | Out-Null
}
$LogFile = Join-Path $LogPath "WindowsUpdate_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"

# Funktion zum Logging
function Write-Log {
    param([string]$Message)
    $TimeStamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $Entry = "$TimeStamp`t$Message"
    Add-Content -Path $LogFile -Value $Entry
    Write-Output $Entry
}

# Modul sicherstellen
if (-not (Get-Module -ListAvailable -Name PSWindowsUpdate)) {
    try {
        Install-PackageProvider -Name NuGet -Force -Scope CurrentUser -ErrorAction Stop
        Install-Module -Name PSWindowsUpdate -Force -Scope CurrentUser -ErrorAction Stop
        Write-Log "PSWindowsUpdate Modul erfolgreich installiert."
    }
    catch {
        Write-Log "Fehler bei der Modulinstallation: $_"
        exit 1
    }
}

# Modul laden
Import-Module PSWindowsUpdate -Force

# Updates suchen
Write-Log "Suche nach verfuegbaren Windows Updates..."
$Updates = Get-WindowsUpdate -MicrosoftUpdate -IgnoreReboot

if ($Updates) {
    Write-Log "Gefundene Updates:"
    $Updates | ForEach-Object { Write-Log " - $($_.Title)" }

    # Updates installieren
    Write-Log "Starte Installation..."
    try {
        Get-WindowsUpdate -MicrosoftUpdate -AcceptAll -Install -AutoReboot -ErrorAction Continue |
            ForEach-Object { Write-Log "Installiere: $($_.Title)" }
    }
    catch {
        Write-Log "Fehler bei der Update-Installation: $_"
    }
}
else {
    Write-Log "Keine Updates verfuegbar"
}

Write-Log "Skript beendet."

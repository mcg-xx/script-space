param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("y", IgnoreCase=$true)]
    [string]$SkipContinue
)

if ($SkipContinue -eq "") {
    Write-Host "INFO: The user input can be skipped like this: `n.\winget_update_desired_ids.ps1 -SkipContinue y`n" -ForegroundColor Blue
}

###################
### ADJUST HERE ###
$ignoreList = @("Oracle.VirtualBox","Microsoft.Office","Microsoft.Teams.Classic")  # IDs, which will be ignored
### ADJUST HERE ###
###################

$lines = winget upgrade
$lines = $lines[2..($lines.Length - 1)]  # Skip headline + seperator
$resultList = @() # Get all IDs

# DEBUG - Current winget output
# Write-Output "$lines"

# Extract IDs from lines
foreach ($line in $lines) {
    if ($line -match "^\s*\d+\s+upgrades? available") { 
        break
    }
    
    if ($line -match "([A-Za-z+-]+\.[A-Za-z0-9+-]+(?:\.[A-Za-z0-9+-]+)*)\s") {
        $resultList += $matches[1].TrimEnd()    
    }
}

# Split IDs into two lists: Ignored + execute
$ignoredIDs = @()
$executeIDs = @()

foreach ($id in $resultList) {
    if ($ignoreList -contains $id) {
        $ignoredIDs += $id
    }
    else {
        $executeIDs += $id
    }
}

# Output $ignoredIDs list
if ($ignoredIDs.Count -gt 0) {
    Write-Host "-------"  # Seperator
    Write-Host "Following ID(s) will be ignored:" -ForegroundColor Yellow

    foreach ($id in $ignoredIDs) {
        Write-Host "- $id" -ForegroundColor Yellow
    }

    Write-Host "-------`n"  # Seperator
}

# Output $executeIDs list
if ($executeIDs.Count -gt 0) {
    Write-Host "-------"  # Seperator
    Write-Host "Following ID(s) would be updated:" -ForegroundColor Green

    foreach ($id in $executeIDs) {
        Write-Host "- $id" -ForegroundColor Green
    }

    Write-Host "-------`n"  # Seperator
} 
# No values inside $executeIDs
else {
    Write-Host "-------"
    Write-Host "!!! No IDs to execute found !!!" -ForegroundColor Red
    Write-Host "-------"
    exit 1
}

# Check if $SkipContinue is set to "y" or not
if ($SkipContinue.ToLower() -eq "") {
    $userInput = Read-Host "Continue? (y/n)"
}

if ($userInput.ToLower() -eq "y" -or $SkipContinue.ToLower() -eq "y") {
    # Status
    $total = $executeIDs.Count
    $count = 1
    
    foreach ($id in $executeIDs) {
        Write-Host "----- STARTED - $count/$total -----" -ForegroundColor Magenta
        Write-Host "Executing: winget upgrade --silent --id $id`n" -ForegroundColor Cyan
        try {
            # Start command plus get error stream
            $process = winget upgrade --silent --id $id 2>&1
            # Concat the array to a string so the regex patterns goes through the whole output
            $processOutput = $process -join "`n"
            
            # DEBUG: winget command output
            # Write-Host "Output: $processOutput"
            
            # Extract exit code
            if ($processOutput -match "exit code: (-?\d+)" -and [int]$matches[1] -ne 0) {
                $event_code = [int]$matches[1]
                # output exit code
                Write-Host "Unsuccessfull installation. Exit-Code is: $event_code" -Foreground Yellow
            }
            else {
                # When there is no exit code present => Installation susccessfull
                Write-Host "Installation successfull." -ForegroundColor Green
                $event_code = 0
            }
            
            # Exit-Code != 0 => Unsuccessfull installation
            if ($event_code -ne 0) {
                throw $event_code
            }
        }
        catch {
            # Error handling
            Write-Host "`nERROR: Unsuccessfull installation - Exit code: $_" -ForegroundColor Red
        }               
        Write-Host "----- FINISHED - $count/$total -----`n" -ForegroundColor Magenta
        $count++
    }

    Write-Host "`nFinished all entries" -ForegroundColor Green
    exit 0
} 
else {
    Write-Output "Cancel." 
    exit 1
}

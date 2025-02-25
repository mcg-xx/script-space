###################
### ADJUST HERE ###
$ignoreList = @("Microsoft.Office", "Microsoft.Teams")  # IDs, which will be ignored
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
    
    if ($line -match "([A-Za-z]+\.[A-Za-z+-]+(?:\.[A-Za-z0-9+-]+)*) ") {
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
    Write-Host "Following ID(s) will be ignored:" -Foregroundcolor Yellow

    foreach ($id in $ignoredIDs) {
        Write-Host "- $id" -Foregroundcolor Yellow
    }

    Write-Host "-------`n"  # Seperator
}

# Output $executeIDs list
if ($executeIDs.Count -gt 0) {
    Write-Host "-------"  # Seperator
    Write-Host "Following ID(s) would be updated:" -Foregroundcolor Green

    foreach ($id in $executeIDs) {
        Write-Host "- $id" -Foregroundcolor Green
    }

    Write-Host "-------`n"  # Seperator
} 
# No values inside $executeIDs
else {
    Write-Host "-------"
    Write-Host "!!! No IDs to execute found !!!" -Foregroundcolor Red
    Write-Host "-------"
    exit 1
}

# User input. 
$userInput = Read-Host "Continue? (y/n)"
if ($userInput -eq "y" -or $userInput -eq "Y") {
    # Status
    $total = $executeIDs.Count
    $count = 1
    
    foreach ($id in $executeIDs) {
        Write-Host "----- $count/$total" -ForegroundColor Magenta
        Write-Host "Executing: winget upgrade --id $id`n" -ForegroundColor Cyan
        winget upgrade --id $id
        Write-Host "-----" -ForegroundColor Magenta
        $count++
    }

    Write-Host "`nFinished all entries" -ForegroundColor Green
    exit 0
} 
else {
    Write-Output "Cancel." 
    exit 1
}

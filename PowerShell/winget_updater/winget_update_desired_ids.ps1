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

if (($userInput -and $userInput.ToLower() -eq "y") -or ($SkipContinue -and $SkipContinue.ToLower() -eq "y")) {
    # Status
    $total = $executeIDs.Count
    $count = 1
    
    foreach ($id in $executeIDs) {
        Write-Host "----- STARTED - $count/$total -----" -ForegroundColor Magenta
        Write-Host "Executing: winget upgrade --silent --id $id`n" -ForegroundColor Cyan
        $originalEventCode = $null  # Initialize variable to store the hex code if present

        try {
            # Start the command and capture the error stream
            $process = winget upgrade --silent --id $id 2>&1
            # Concatenate the array into a string so that regex patterns can process the entire output
            $processOutput = $process -join "`n"
            
            # DEBUG: Output from winget command
            # Write-Host "Output: $processOutput"
            
            # Extract the exit code from the output
            if ($processOutput -match "exit code: (0x[0-9A-Fa-f]+|-?\d+)") {
                $exitCodeStr = $matches[1]
                
                # Check if the exit code is in hexadecimal format
                if ($exitCodeStr -match "^0x") {
                    $originalEventCode = $exitCodeStr
                    $event_code = [convert]::ToInt32($exitCodeStr, 16)  # Convert hex to decimal
                    
                    # INFO: Elevated shell needed (Admin permissions)
                    if ($exitCodeStr -match "0x80073d28") {
                        Write-Host "`nINFO: Admin permissions needed! Execute the following command in an elevated shell:`nwinget upgrade --silent --id $id" -ForegroundColor Cyan
                    }
                }

                else {
                    $event_code = [int]$exitCodeStr
                }
            }

            else {
                # When no exit code is found => Installation successful
                Write-Host "Installation successful." -ForegroundColor Green
                $event_code = 0
            }
            
            # If exit code is non-zero => Installation failed
            if ($event_code -ne 0) {
                throw $event_code
            }
        }

        catch {
            # Error handling: Output the error message.
            if ($originalEventCode) {
                Write-Host "`nERROR: Unsuccessful installation - Exit code: $originalEventCode ($event_code)" -ForegroundColor Red
            }
            else {
                Write-Host "`nERROR: Unsuccessful installation - Exit code: $_" -ForegroundColor Red
            }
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
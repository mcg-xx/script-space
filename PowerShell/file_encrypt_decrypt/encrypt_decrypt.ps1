# Parameters
param(
    [Parameter(Mandatory = $false)]
    [switch]$encrypt,

    [Parameter(Mandatory = $false)]
    [switch]$decrypt,

    [Parameter(Mandatory = $false)]
    [string]$FilePath,

    [Parameter(Mandatory = $false)]
    [string]$OutputPath,

    [Parameter(Mandatory = $false)]
    [switch]$help,

    [Parameter(Mandatory = $false)]
    [ValidateSet("SHA256", "SHA512")]
    [string]$hashAlgorithm = "SHA256"  # Default to SHA256 if not specified
)

# Display help if -help or no parameters are passed
if ($help -or $PSCmdlet.MyInvocation.BoundParameters.Count -eq 0) {
    Write-Host "INFO: Use the options '-encrypt' or '-decrypt' to encrypt or decrypt files." -ForegroundColor Red
    Write-Host "Usage: .\script.ps1 -encrypt -FilePath 'C:\path\to\file\file.txt' [-OutputPath 'C:\path\to\file\file_enc.txt'] [-hashAlgorithm SHA256|SHA512]" -ForegroundColor White
    Write-Host "Usage: .\script.ps1 -decrypt -FilePath 'C:\path\to\file\file_enc.txt' [-OutputPath 'C:\path\to\file\file_dec.txt'] [-hashAlgorithm SHA256|SHA512]" -ForegroundColor White
    exit
}

# Check if either -encrypt or -decrypt is provided
if (-not $encrypt -and -not $decrypt) {
    Write-Host "ERROR: You must specify either '-encrypt' or '-decrypt'." -ForegroundColor Red
    exit
}

# Ensure the file path exists if provided
if ($FilePath -and -not (Test-Path $FilePath)) {
    Write-Host "ERROR: The specified file does not exist." -ForegroundColor Red
    exit
}

# Set default output path if not provided
if (-not $OutputPath) {
    $OutputPath = if ($encrypt) {
        "$FilePath.encrypted"
    } elseif ($decrypt) {
        "$FilePath.decrypted"
    }
}

# Enter password securely
Write-Host "Please enter password:"
$securePassword = Read-Host -AsSecureString

# Check if password is empty
if (-not $securePassword) {
    Write-Host "ERROR: Password cannot be empty." -ForegroundColor Red
    exit
}

# Convert SecureString password to plaintext string for key derivation
$plaintextPassword = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto([System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword))

# Convert PlainText string to byte array
$passwordBytes = [System.Text.Encoding]::UTF8.GetBytes($plaintextPassword)

# Function to generate PBKDF2 key using the specified hash algorithm
function Get-PBKDF2Key {
    param (
        [string]$password,  # Keep the password as string
        [string]$salt,
        [int]$iterations,
        [int]$keyLength,
        [string]$hashAlgorithm
    )

    # Convert password and salt to byte arrays
    $passwordBytes = [System.Text.Encoding]::UTF8.GetBytes($password)
    $saltBytes = [Convert]::FromBase64String($salt)  # Salt should be stored in Base64 format

    # Create PBKDF2 using Rfc2898DeriveBytes (the correct way to derive keys)
    $pbkdf2 = New-Object System.Security.Cryptography.Rfc2898DeriveBytes($passwordBytes, $saltBytes, $iterations)
    $derivedKey = $pbkdf2.GetBytes($keyLength)

    return $derivedKey
}

# Function to generate a random salt (128-bit for security)
function New-RandomSalt {
    $saltBytes = New-Object byte[] 16
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($saltBytes)
    return [Convert]::ToBase64String($saltBytes)
}

# Encrypt or Decrypt the file
if ($encrypt) {
    try {
        # Read the file content
        $fileContent = Get-Content -Path $FilePath -Raw
        if (-not $fileContent) {
            Write-Host "ERROR: File is empty or could not be loaded." -ForegroundColor Red
            exit
        }

        $bytes = [System.Text.Encoding]::UTF8.GetBytes($fileContent)

        # Generate random salt and IV
        $salt = New-RandomSalt
        $iv = New-Object byte[] 16
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        $rng.GetBytes($iv)

        # Get the AES key using PBKDF2
        $key = Get-PBKDF2Key -password $plaintextPassword -salt $salt -iterations 100000 -keyLength 32 -hashAlgorithm $hashAlgorithm

        # Create AES encryption object
        $aes = [System.Security.Cryptography.Aes]::Create()
        $aes.Key = $key
        $aes.IV = $iv
        $encryptor = $aes.CreateEncryptor()

        # Encrypt the data
        $encryptedBytes = $encryptor.TransformFinalBlock($bytes, 0, $bytes.Length)

        # Write Salt, IV, and encrypted data to the output file
        $header = [Convert]::FromBase64String($salt) + $iv
        [System.IO.File]::WriteAllBytes($OutputPath, $header + $encryptedBytes)

        Write-Host "File successfully encrypted: $OutputPath"
        Write-Host "Store the salt and iteration count securely for future decryption."

    } catch {
        Write-Host "ERROR during encryption: $_" -ForegroundColor Red
        exit
    }

} elseif ($decrypt) {
    try {
        # Read encrypted file content
        $encryptedBytes = [System.IO.File]::ReadAllBytes($FilePath)
        if ($encryptedBytes.Length -eq 0) {
            Write-Host "ERROR: The file is empty or could not be loaded." -ForegroundColor Red
            exit
        }

        # Extract salt and IV from the first 32 bytes (16 bytes Salt + 16 bytes IV)
        $salt = [Convert]::ToBase64String($encryptedBytes[0..15])
        $iv = $encryptedBytes[16..31]
        $encryptedBytes = $encryptedBytes[32..($encryptedBytes.Length - 1)]  # The rest is the encrypted data

        # Derive the AES key using PBKDF2
        $key = Get-PBKDF2Key -password $plaintextPassword -salt $salt -iterations 100000 -keyLength 32 -hashAlgorithm $hashAlgorithm

        # Create AES decryption object
        $aes = [System.Security.Cryptography.Aes]::Create()
        $aes.Key = $key
        $aes.IV = $iv
        $decryptor = $aes.CreateDecryptor()

        # Decrypt the data
        $decryptedBytes = $decryptor.TransformFinalBlock($encryptedBytes, 0, $encryptedBytes.Length)
        $decryptedContent = [System.Text.Encoding]::UTF8.GetString($decryptedBytes)

        # Write decrypted content to output file
        [System.IO.File]::WriteAllText($OutputPath, $decryptedContent)

        Write-Host "File successfully decrypted: $OutputPath"

    } catch {
        Write-Host "ERROR during decryption: $_" -ForegroundColor Red
        exit
    }
}
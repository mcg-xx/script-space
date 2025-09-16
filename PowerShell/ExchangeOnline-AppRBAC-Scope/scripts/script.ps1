# === Placeholders ===
$ClientId = "" # Application (Client) ID
$ClientSecret = "" # Key secret Value
$TenantId = "" # Directory (Tenant) ID
$MailFrom = "" # Send Mail
$MailTo = "" # Send mail to

# === Get token ===
$tokenBody = @{
    Grant_Type    = "client_credentials"
    Scope         = "https://graph.microsoft.com/.default"
    Client_Id     = $ClientId
    Client_Secret = $ClientSecret
}
$tokenResponse = Invoke-RestMethod -Uri "https://login.microsoftonline.com/$TenantId/oauth2/v2.0/token" -Method POST -Body $tokenBody
$accessToken = $tokenResponse.access_token

# === Prepare mail body ===
$BodyJson = @"
{
  "message": {
    "subject": "Subject Mail - From a Service Principal",
    "body": {
      "contentType": "Text",
      "content": "Content for the test mail"
    },
    "toRecipients": [
      {
        "emailAddress": {
          "address": "$MailTo"
        }
      }
    ]
  },
  "saveToSentItems": "true"
}
"@

# === Send mail ===
$headers = @{
    "Authorization" = "Bearer $accessToken"
    "Content-Type"  = "application/json"
}
$uri = "https://graph.microsoft.com/v1.0/users/$MailFrom/sendMail"

try {
  Invoke-RestMethod -Method POST -Uri $uri -Headers $headers -Body $BodyJson
  Write-Host "Successful with Mail: $MailFrom" -ForegroundColor Green
}
catch {
  Write-Host "Not successful with Mail: $MailFrom" -ForegroundColor Red
  Write-Host ""
  Write-Host $_.Exception
}
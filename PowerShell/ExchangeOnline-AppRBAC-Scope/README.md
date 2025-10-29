<!-- TODO-20250916: Certificate variant - Currently only Client secret -->
# Useful Information

![source_link_1](./images/1_source_link_1.png)

Source: [Link - Object ID info](https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth#register-service-principals-in-exchange)

# Azure Portal
- Login to the Azure Portal
- Create an App Registration and remove all App Permissions from it.
- Create a "Client Secret" and save the value of the "Value" column in a safe space.

# PowerShell

- Install the required modules for PowerShell Exchange Online (Maybe in a VM or Desktop-as-a-Service)
```powershell
Install-Module ExchangeOnlineManagement -Scope CurrentUser -Repository PSGallery
```

```powershell
Install-Module Microsoft.Graph -Scope CurrentUser -Repository PSGallery
```

## Add Service Principal to Exchange Online
```powershell
New-ServicePrincipal -AppId <Application (Client) ID> -ObjectId <Enterprise App - Object ID> -DisplayName "<NAME_OF_APP>"
```

## Create Management Scope
```powershell
New-ManagementScope -Name "AppMailerScopeGoogleSecOpsSDM" -RecipientRestrictionFilter "PrimarySmtpAddress -eq '<MAIL_ADDRESS>'"
```

## Assign Management Scope and Application ID together => Create Management Role Assignment
```powershell
New-ManagementRoleAssignment -App "<Application (Client) ID>" -Role "Application Mail.Send" -CustomResourceScope "AppMailerScopeGoogleSecOpsSDM"
```

<br>

# Testing

## [VARIANT 1] Command:
```powershell
Test-ServicePrincipalAuthorization -Identity "<Application (Client) ID>" -Resource "<MAIL_ADDRESS>"
```

Successful:

![2_var_1_test_successful](./images/2_var_1_test_successful.png)

Not successful:

![3_var_1_test_not_successful](./images/3_var_1_test_not_successful.png)

<br>

## [VARIANT 2] Send mail:
- Further testing - Send Mail via script (Value secret (Client secret) - No certificate)
- Script can be found here: [Link - Script file](./scripts/script.ps1)
```powershell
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
```

Example outputs:

![4_var_2_outputs](./images/4_var_2_outputs.png)
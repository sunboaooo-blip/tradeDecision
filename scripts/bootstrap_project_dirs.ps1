# Run in PowerShell as your normal user.
# This creates local Windows-side directories for code, secrets, and inbox.

New-Item -ItemType Directory -Force -Path "D:\tiger-workspace" | Out-Null
New-Item -ItemType Directory -Force -Path "D:\tiger-secrets\tigeropen" | Out-Null
New-Item -ItemType Directory -Force -Path "D:\tiger-inbox" | Out-Null

Write-Host "Created:"
Write-Host "  D:\tiger-workspace"
Write-Host "  D:\tiger-secrets\tigeropen"
Write-Host "  D:\tiger-inbox"
Write-Host "Put Tiger OpenAPI properties/private key files under D:\tiger-secrets\tigeropen. Do not commit them."

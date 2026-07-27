$ErrorActionPreference = "Stop"

$cloudflared = Get-Command "cloudflared" -ErrorAction SilentlyContinue
if (-not $cloudflared) {
    throw "cloudflared was not found. Install it from the official Cloudflare docs."
}

try {
    Invoke-RestMethod "http://127.0.0.1:8000/api/health" | Out-Null
} catch {
    throw "The ChatBI API is not running. Start scripts\run.ps1 first."
}

Write-Host "Starting a temporary demo tunnel. Copy the https://*.trycloudflare.com URL to Dify."
& $cloudflared.Source tunnel --url "http://127.0.0.1:8000"

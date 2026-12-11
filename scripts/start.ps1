$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.venv/Scripts/python.exe') -or -not (Test-Path 'frontend/dist/index.html')) {
    throw 'Run scripts/setup.ps1 first.'
}
$probe = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, 8000)
try { $probe.Start() } catch { throw '8000 端口已被占用。请先关闭原有 BioReview 服务或占用该端口的程序，再重新启动。' } finally { $probe.Stop() }
$browserJob = Start-Job -ScriptBlock {
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        try {
            $client = New-Object System.Net.WebClient
            $client.Proxy = $null
            $response = $client.DownloadString('http://127.0.0.1:8000/api/health') | ConvertFrom-Json
            if ($response.ok) {
                Start-Process 'http://127.0.0.1:8000' -WindowStyle Hidden
                return
            }
        } catch { } finally { if ($client) { $client.Dispose() } }
        Start-Sleep -Milliseconds 500
    }
    Write-Warning 'Browser was not opened: server readiness timed out. Check the server terminal.'
}
try {
    Write-Host 'BioReview: http://127.0.0.1:8000 (keep this window open)'
    & ./.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
} finally {
    Stop-Job $browserJob -ErrorAction SilentlyContinue
    Remove-Job $browserJob -Force -ErrorAction SilentlyContinue
}

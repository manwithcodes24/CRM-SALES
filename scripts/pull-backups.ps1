# Copies the CRM's nightly backups from the Hostinger VPS (200.97.179.11, /root/CRM-SALES/backups)
# to this laptop, so a copy survives if the server or the Hostinger account is lost.
# Run daily by the Task Scheduler task "Newral CRM Backup Pull". Keeps 30 days locally.
$ErrorActionPreference = "Stop"
$dest = "D:\Newral\CRM-backups"
$key = "$env:USERPROFILE\.ssh\synappses_vps"
$log = Join-Path $dest "pull.log"
New-Item -ItemType Directory -Force $dest | Out-Null

function Write-Log($m) { "[$(Get-Date -Format s)] $m" | Add-Content $log }

try {
    $remote = & ssh -i $key -o BatchMode=yes -o ConnectTimeout=20 root@200.97.179.11 "ls -1 /root/CRM-SALES/backups | grep -E '^[0-9]{8}-[0-9]{6}$'"
    if ($LASTEXITCODE -ne 0) { throw "ssh failed ($LASTEXITCODE)" }
    $new = 0
    foreach ($b in $remote) {
        if (-not (Test-Path (Join-Path $dest $b))) {
            & scp -q -r -i $key -o BatchMode=yes "root@200.97.179.11:/root/CRM-SALES/backups/$b" $dest
            if ($LASTEXITCODE -ne 0) { throw "scp $b failed ($LASTEXITCODE)" }
            $new++
        }
    }
    Get-ChildItem $dest -Directory | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Recurse -Force
    Write-Log "ok: $new new backup(s)"
} catch {
    Write-Log "ERROR: $_"
    exit 1
}

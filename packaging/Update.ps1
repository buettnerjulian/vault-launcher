# Executed at Windows sign-in, before the tray process holds files open.
$ErrorActionPreference = 'Stop'
$appRoot = Split-Path $PSScriptRoot
$current = Join-Path $appRoot 'current'
$root = Split-Path (Split-Path $appRoot)
$oldPrompt = $env:GIT_TERMINAL_PROMPT
$oldInteractive = $env:GCM_INTERACTIVE
$previous = (Get-Item -LiteralPath $current).Target | Select-Object -First 1
try {
    $env:GIT_TERMINAL_PROMPT = '0'
    $env:GCM_INTERACTIVE = 'never'
    $installInfo = Get-Item -LiteralPath "$current\scoop-install.json","$current\install.json" -ErrorAction SilentlyContinue | Select-Object -First 1
    $bucketName = (Get-Content -Raw -LiteralPath $installInfo.FullName | ConvertFrom-Json).bucket
    if ($bucketName -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid Scoop bucket name' }
    $bucket = Join-Path $root "buckets\$bucketName"
    $origin = git -C $bucket remote get-url origin
    if ($origin -ne 'https://github.com/buettnerjulian/scoop-bucket.git') { throw 'Unexpected bucket origin' }
    git -C $bucket -c http.lowSpeedLimit=100 -c http.lowSpeedTime=10 pull --ff-only origin main
    if ($LASTEXITCODE) { throw 'Bucket update failed' }
    $target = Get-Content -Raw -LiteralPath "$bucket\bucket\vault-launcher.json" | ConvertFrom-Json
    $info = Get-Item -LiteralPath "$current\scoop-manifest.json","$current\manifest.json" -ErrorAction SilentlyContinue | Select-Object -First 1
    $installed = Get-Content -Raw -LiteralPath $info.FullName | ConvertFrom-Json
    if ([version]$installed.version -lt [version]$target.version) {
        # Download and verify before Scoop unlinks the working installation.
        . "$PSScriptRoot\Download.ps1"
        $match = [regex]::Match(($target.pre_install -join " "), 'Get-VaultLauncherPackage \$version "([0-9a-fA-F]{64})"')
        if (!$match.Success) { throw 'Missing release checksum' }
        $null = Get-VaultLauncherPackage $target.version $match.Groups[1].Value
        scoop update vault-launcher
        if ($LASTEXITCODE) { throw 'Scoop update failed' }
    }
} catch {
    Write-Warning $_.Exception.Message
} finally {
    $env:GIT_TERMINAL_PROMPT = $oldPrompt
    $env:GCM_INTERACTIVE = $oldInteractive
    if (!(Test-Path "$current\runtime\pythonw.exe") -and $previous) { $current = $previous }
    Start-Process -FilePath "$current\runtime\pythonw.exe" -WorkingDirectory "$current\runtime" -ArgumentList '-B launcher.py --tray' -WindowStyle Hidden
}

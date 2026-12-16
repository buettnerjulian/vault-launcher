# Run from the private vault-launcher Scoop bucket, or from a source checkout.
[CmdletBinding()]
param([switch]$Startup, [switch]$NoStart)
$ErrorActionPreference = 'Stop'
$repo = 'buettnerjulian/vault-launcher'
$origin = "https://github.com/$repo.git"
$root = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $HOME 'scoop' }
$bucket = Join-Path $root 'buckets\vault-launcher'
$current = Join-Path $root 'apps\tresorsuche\current'
$exe = Join-Path $current 'runtime\pythonw.exe'
function Read-InstalledManifest {
    foreach ($name in 'scoop-manifest.json', 'manifest.json') {
        $file = Join-Path $current $name
        if (Test-Path -LiteralPath $file) {
            return (Get-Content -Raw -LiteralPath $file | ConvertFrom-Json)
        }
    }
}
$oldPrompt = $env:GIT_TERMINAL_PROMPT
$oldInteractive = $env:GCM_INTERACTIVE
$failed = $false
try {
    if ($Startup) {
        $env:GIT_TERMINAL_PROMPT = '0'
        $env:GCM_INTERACTIVE = 'never'
        if (!(Test-Path -LiteralPath $exe)) { throw 'No installed copy found.' }
    }
    if (!(Test-Path -LiteralPath $bucket)) {
        if ($Startup) { throw 'Missing private bucket.' }
        scoop bucket add vault-launcher $origin
        if ($LASTEXITCODE) { throw 'Cannot register private bucket.' }
    }
    $remote = git -C $bucket remote get-url origin
    if ($remote -ne $origin) { throw 'Unexpected bucket origin.' }
    git -C $bucket -c http.lowSpeedLimit=100 -c http.lowSpeedTime=10 pull --ff-only origin main
    if ($LASTEXITCODE) { throw 'Cannot refresh private bucket.' }
    $target = Get-Content -Raw -LiteralPath "$bucket\bucket\tresorsuche.json" | ConvertFrom-Json
    $version = [version]$target.version
    if ($target.architecture.'64bit'.url -cne "https://github.com/$repo/releases/download/v$version/Tresorsuche.zip") {
        throw 'Unexpected release address.'
    }
    $installed = Read-InstalledManifest
    if ($installed -and $installed.homepage -ne $target.homepage) { throw 'Unrelated installation found.' }
    if (!$installed -or [version]$installed.version -lt $version) {
        # Scoop authenticates private GitHub releases through its process environment.
        # Only the download runs with the temporary credential, never the installer.
        $oldToken = $env:SCOOP_GH_TOKEN
        try {
            $env:SCOOP_GH_TOKEN = gh auth token --hostname github.com
            if ($LASTEXITCODE -or !$env:SCOOP_GH_TOKEN) { throw 'Sign in using gh auth login.' }
            scoop download --no-update-scoop vault-launcher/tresorsuche
            if ($LASTEXITCODE) { throw 'Download or checksum verification failed.' }
        } finally {
            $env:SCOOP_GH_TOKEN = $oldToken
        }
        if ($installed) {
            scoop update tresorsuche
        } else {
            scoop install vault-launcher/tresorsuche
        }
        if ($LASTEXITCODE) { throw 'Scoop operation failed.' }
        $actual = Read-InstalledManifest
        if ([version]$actual.version -lt $version) { throw 'Exit Tresorsuche via its tray menu before updating.' }
    }
    Write-Output "Tresorsuche $version"
} catch {
    $failed = $true
    Write-Warning $_.Exception.Message
} finally {
    $env:GIT_TERMINAL_PROMPT = $oldPrompt
    $env:GCM_INTERACTIVE = $oldInteractive
    if (!$NoStart -and (Test-Path -LiteralPath $exe) -and ($Startup -or !$failed)) {
        $arguments = '-B launcher.py'
        if ($Startup) { $arguments += ' --tray' }
        Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe) -ArgumentList $arguments -WindowStyle Hidden
    }
}
if ($failed) { exit 1 }

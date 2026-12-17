# Optional convenience entry point for users with Scoop and Git.
[CmdletBinding()]
param([switch]$NoStart, [switch]$Startup)
$ErrorActionPreference = 'Stop'
$root = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $HOME 'scoop' }
$origin = 'https://github.com/buettnerjulian/scoop-bucket.git'
$bucket = 'tools'
foreach ($name in 'tools', 'privat') {
    $path = Join-Path $root "buckets\$name"
    if ((Test-Path "$path\.git") -and (git -C $path remote get-url origin) -eq $origin) {
        $bucket = $name
        break
    }
}
if (!(Test-Path "$root\buckets\$bucket")) {
    scoop bucket add $bucket $origin
    if ($LASTEXITCODE) { throw 'Cannot register Scoop bucket.' }
}
if ((git -C "$root\buckets\$bucket" remote get-url origin) -ne $origin) { throw 'Unexpected bucket origin' }
$current = Join-Path $root 'apps\vault-launcher\current'
if (!(Test-Path "$current\Update.ps1")) {
    if ($Startup) { throw 'Install vault-launcher via Scoop first.' }
    scoop install "$bucket/vault-launcher"
    if ($LASTEXITCODE) { throw 'Scoop installation failed.' }
}
if (!$NoStart) {
    if ($Startup) { & "$current\Update.ps1" }
    else { & "$current\Start.cmd" }
}

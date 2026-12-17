function Get-VaultLauncherPackage([version]$Release, [string]$Digest) {
    if ($Digest -notmatch '^[a-fA-F0-9]{64}$') { throw 'Invalid release checksum' }
    $folder = Join-Path $env:LOCALAPPDATA 'Tresorsuche\Updates'
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    $file = Join-Path $folder "VaultLauncher-$Release.zip"
    if ((Test-Path -LiteralPath $file) -and (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $Digest) {
        return $file
    }
    $url = "https://github.com/buettnerjulian/vault-launcher/releases/download/v$Release/VaultLauncher.zip"
    $part = "$file.$([guid]::NewGuid().ToString('N')).part"
    $ProgressPreference = 'SilentlyContinue'
    try {
        for ($attempt=1; $attempt -le 3; $attempt++) {
            try {
                Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $part -TimeoutSec 120 -ErrorAction Stop
                break
            } catch {
                if ($attempt -eq 3) { throw }
                Start-Sleep -Seconds (2 * $attempt)
            }
        }
        if ((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $Digest) {
            throw 'Vault Launcher checksum mismatch'
        }
        Move-Item -LiteralPath $part -Destination $file -Force
        return $file
    } finally {
        if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part -Force }
    }
}

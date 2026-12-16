function Get-VaultLauncherPackage([version]$Release, [string]$Digest) {
    if ($Digest -notmatch '^[a-fA-F0-9]{64}$') { throw 'Invalid release checksum' }
    $folder = Join-Path $env:LOCALAPPDATA 'Tresorsuche\Updates'
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    $file = Join-Path $folder "VaultLauncher-$Release.zip"
    if ((Test-Path -LiteralPath $file) -and (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $Digest) {
        return $file
    }
    for ($attempt=1; $attempt -le 3; $attempt++) {
        gh release download "v$Release" --repo buettnerjulian/vault-launcher --pattern VaultLauncher.zip --output "$file.part" --clobber
        if (!$LASTEXITCODE) {
            if ((Get-FileHash -LiteralPath "$file.part" -Algorithm SHA256).Hash -ne $Digest) {
                throw 'Vault Launcher checksum mismatch'
            }
            Move-Item -LiteralPath "$file.part" -Destination $file -Force
            return $file
        }
        if ($attempt -lt 3) { Start-Sleep -Seconds (2 * $attempt) }
    }
    throw 'Private release unavailable. Check network and gh auth status.'
}

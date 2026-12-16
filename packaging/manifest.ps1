param(
    [Parameter(Mandatory)][version]$Version,
    [Parameter(Mandatory)][ValidatePattern('^[\w.-]+/[\w.-]+$')][string]$Repository
)
$ErrorActionPreference = 'Stop'
$homepage = "https://github.com/$Repository"
$package = [ordered]@{
    version = "$Version"
    description = 'KeePass, Vaultwarden and SAP GUI launcher for Windows'
    homepage = $homepage
    license = 'Proprietary'
    depends = 'main/gh'
    architecture = @{
        '64bit' = @{
            url = 'https://github.com/bitwarden/clients/releases/download/cli-v2026.11.0/bw-oss-windows-2026.11.0.zip'
            hash = (Get-FileHash -LiteralPath 'bw.zip' -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    extract_to = 'runtime\vendor'
    pre_install = @(
        '$archive = Join-Path $dir "VaultLauncher.zip"'
        'gh release download "v$version" --repo buettnerjulian/vault-launcher --pattern VaultLauncher.zip --output $archive --clobber'
        'if ($LASTEXITCODE) { throw "GitHub release unavailable. Check gh auth status and repository access." }'
        ('if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne "' + (Get-FileHash -LiteralPath 'VaultLauncher.zip' -Algorithm SHA256).Hash + '") { throw "Vault Launcher checksum mismatch" }')
        'Add-Type -AssemblyName System.IO.Compression.FileSystem'
        '[IO.Compression.ZipFile]::ExtractToDirectory($archive, $dir)'
        'Remove-Item -LiteralPath $archive'
    )
    bin = ,@('Start.cmd', 'vault-launcher')
    shortcuts = ,@('runtime\pythonw.exe', 'Vault Launcher', '-B "$dir\runtime\launcher.py"', 'runtime\vault.ico')
    pre_uninstall = @(
        '$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"'
        '$value = Get-ItemPropertyValue -Path $run -Name Tresorsuche -ErrorAction SilentlyContinue'
        '$root = Split-Path -Parent $dir'
        'if ($value -and $value.Contains("$root\") -and !(Get-Variable old_version -ErrorAction SilentlyContinue)) { Remove-ItemProperty -Path $run -Name Tresorsuche }'
    )
}
[IO.File]::WriteAllText((Join-Path $PWD 'vault-launcher.json'), ($package | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))

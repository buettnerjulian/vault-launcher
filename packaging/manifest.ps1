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
    architecture = @{
        '64bit' = @{
            url = "$homepage/releases/download/v$Version/Tresorsuche.zip"
            hash = (Get-FileHash -LiteralPath 'Tresorsuche.zip' -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    extract_dir = 'Tresorsuche'
    bin = ,@('Start.cmd', 'tresorsuche')
    shortcuts = ,@('runtime\pythonw.exe', 'Tresorsuche', '-B "$dir\runtime\launcher.py"')
    pre_uninstall = @(
        '$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"'
        '$value = Get-ItemPropertyValue -Path $run -Name Tresorsuche -ErrorAction SilentlyContinue'
        '$root = Split-Path -Parent $dir'
        '$scriptPath = Join-Path (Split-Path (Split-Path $root)) "buckets\vault-launcher\Install.ps1"'
        'if ($value -and ($value.Contains("$root\") -or $value.Contains($scriptPath))) { Remove-ItemProperty -Path $run -Name Tresorsuche }'
    )
}
New-Item -ItemType Directory -Force -Path bucket | Out-Null
[IO.File]::WriteAllText((Join-Path $PWD 'bucket/tresorsuche.json'), ($package | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))

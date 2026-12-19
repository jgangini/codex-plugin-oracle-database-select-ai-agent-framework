$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Test-Path .sentrux/rules.toml) {
    sentrux check .
    if ($LASTEXITCODE) { throw 'Architecture rules failed' }
} else { Write-Host 'No Sentrux rules configured.' }
sentrux gate --save .
if ($LASTEXITCODE) { throw 'Architecture gate failed' }

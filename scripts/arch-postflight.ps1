$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Test-Path .sentrux/rules.toml) {
    sentrux check .
    if ($LASTEXITCODE) { throw 'Architecture rules failed' }
} else { Write-Host 'No Sentrux rules configured.' }
sentrux gate .
if ($LASTEXITCODE) { throw 'Architecture gate failed' }
if (Test-Path graphify-out/graph.json) {
    $previousAutoRefresh = $env:GRAPHIFY_NO_AUTO_REFRESH
    try {
        $env:GRAPHIFY_NO_AUTO_REFRESH = '1'
        graphify update .
        if ($LASTEXITCODE) { throw 'Graph update failed' }
        graphify export wiki --graph graphify-out/graph.json
        if ($LASTEXITCODE) { throw 'Wiki export failed' }
    } finally {
        $env:GRAPHIFY_NO_AUTO_REFRESH = $previousAutoRefresh
    }
}

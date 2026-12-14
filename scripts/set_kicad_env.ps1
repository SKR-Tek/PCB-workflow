param([string]$ProjectRoot = (Get-Location).Path)

$cfg = Join-Path $ProjectRoot ".kicad_config"
$doc = Join-Path $cfg "docs"
New-Item -ItemType Directory -Path $doc -Force | Out-Null

$env:KICAD_CONFIG_HOME    = $cfg
$env:APPDATA              = $cfg
$env:KICAD_DOCUMENTS_HOME = $doc

Write-Host "Isolated KiCad 10 environment configured at: $cfg" -ForegroundColor Green

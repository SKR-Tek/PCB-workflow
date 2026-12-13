# Dot-source before running kicad-cli or KiCad python.exe inside agy:
#   . .\scripts\set_kicad_env.ps1
param([string]$ProjectRoot = (Get-Location).Path)

$cfg = Join-Path $ProjectRoot ".kicad_config"
$doc = Join-Path $cfg "docs"
New-Item -ItemType Directory -Path $doc -Force | Out-Null

$env:KICAD_CONFIG_HOME    = $cfg
$env:APPDATA              = $cfg
$env:KICAD_DOCUMENTS_HOME = $doc

Write-Host "KiCad 10 isolated env active -> $cfg" -ForegroundColor Green

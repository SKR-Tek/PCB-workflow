param(
    [Parameter(Mandatory = $true)]
    [string]$TargetDir
)

$KitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null

@(".agents", "scripts", "prompts", "docs", "templates", ".kicad-happy.json", ".gitignore") | ForEach-Object {
    $src = Join-Path $KitRoot $_
    if (Test-Path $src) {
        Copy-Item $src (Join-Path $TargetDir $_) -Recurse -Force
    } else {
        Write-Warning "Expected workflow asset not found: $src"
    }
}

$RequiredAssets = @(
    (Join-Path $TargetDir ".kicad-happy.json"),
    (Join-Path $TargetDir "templates"),
    (Join-Path $TargetDir "scripts\run_klc_gate.ps1")
)
foreach ($asset in $RequiredAssets) {
    if (-not (Test-Path $asset)) {
        Write-Error "Initialization incomplete: missing required asset $asset"
        exit 1
    }
}

New-Item -ItemType Directory -Path "$TargetDir\.kicad_config\docs" -Force | Out-Null
Write-Host "Initialized SKR Tek PCB workflow v3.0 in $TargetDir" -ForegroundColor Green

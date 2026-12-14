param(
    [Parameter(Mandatory = $true)]
    [string]$TargetDir
)

$KitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null

@(".agents", "scripts", "prompts", "docs", "templates", "review_config.json", ".gitignore") | ForEach-Object {
    $src = Join-Path $KitRoot $_
    if (Test-Path $src) {
        Copy-Item $src (Join-Path $TargetDir $_) -Recurse -Force
    }
}

New-Item -ItemType Directory -Path "$TargetDir\.kicad_config\docs" -Force | Out-Null
Write-Host "Initialized SKR Tek PCB workflow v2.2 in $TargetDir" -ForegroundColor Green

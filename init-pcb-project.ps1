<#
.SYNOPSIS
  Bootstraps a new KiCad 10 PCB project with the full SKR Tek fenced skill stack, scripts, and hardened rules.
.EXAMPLE
  .\init-pcb-project.ps1 -TargetDir "E:\Grimlock vertion 2.o\kicad\New_Board_V1"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$TargetDir
)

$KitRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null

Copy-Item "$KitRoot\.agents"  "$TargetDir\.agents"  -Recurse -Force
Copy-Item "$KitRoot\scripts"  "$TargetDir\scripts"  -Recurse -Force
Copy-Item "$KitRoot\prompts"  "$TargetDir\prompts"  -Recurse -Force
Copy-Item "$KitRoot\docs"     "$TargetDir\docs"     -Recurse -Force
Copy-Item "$KitRoot\.gitignore" "$TargetDir\.gitignore" -Force

# Initialize isolated KiCad config folder
New-Item -ItemType Directory -Path "$TargetDir\.kicad_config\docs" -Force | Out-Null

Write-Host "`nSKR Tek PCB Workflow initialized in: $TargetDir" -ForegroundColor Green
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. cd `"$TargetDir`""
Write-Host "  2. . .\scripts\set_kicad_env.ps1"
Write-Host "  3. Start a fresh agy session and run /skr-tek-pcb-workflow"

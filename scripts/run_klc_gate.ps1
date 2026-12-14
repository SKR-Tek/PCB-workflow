param(
    [string]$ProjectDir = (Get-Location).Path,
    [string]$PythonExe  = "C:\Program Files\KiCad\10.0\bin\python.exe"
)
$KlcDir = Join-Path (Split-Path -Parent $PSScriptRoot) "tools\kicad-library-utils\klc-check"
$SymChk = Join-Path $KlcDir "check_symbol.py"
$FpChk  = Join-Path $KlcDir "check_footprint.py"

if (-not (Test-Path $FpChk)) {
    Write-Error "Missing kicad-library-utils at $KlcDir. Clone it first."
    exit 2
}

$failed = 0
$syms = Get-ChildItem $ProjectDir -Filter "*.kicad_sym" -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\\.kicad_config\\" }
$fps  = Get-ChildItem $ProjectDir -Filter "*.kicad_mod" -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\\.kicad_config\\" }

foreach ($s in $syms) {
    Write-Host "KLC Symbol Check: $($s.Name)" -ForegroundColor Cyan
    & $PythonExe $SymChk $s.FullName
    if ($LASTEXITCODE -ne 0) { $failed++ }
}
foreach ($f in $fps) {
    Write-Host "KLC Footprint Check: $($f.Name)" -ForegroundColor Cyan
    & $PythonExe $FpChk $f.FullName
    if ($LASTEXITCODE -ne 0) { $failed++ }
}

if ($failed -gt 0) {
    Write-Error "KLC Library QA FAILED ($failed file(s) with errors)."
    exit 1
}
Write-Host "KLC Library QA PASSED ($($syms.Count) symbol libs, $($fps.Count) custom footprints checked)." -ForegroundColor Green
exit 0

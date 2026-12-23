<#
.SYNOPSIS
    Detects the target PC's architecture, RAM, and Windows build for the AEX app.

.DESCRIPTION
    Run this on the legacy Windows 10 PC that will run the AEX stock data app.
    It determines whether the PC can run PySide6 (Qt 6, 64-bit only) or needs
    PyQt5 instead, and records the findings for task 1 "Confirm the target PC".

    No administrator rights are required. No files are modified.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\check-target-pc.ps1
#>
$ErrorActionPreference = 'Stop'

Write-Host ''
Write-Host 'AEX app - target PC check' -ForegroundColor Cyan
Write-Host '=========================' -ForegroundColor Cyan
Write-Host ''

# --- Operating system ---
$os = Get-CimInstance Win32_OperatingSystem
$arch = $os.OSArchitecture
$is64Bit = $arch -eq '64-bit'

$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$build = [int]$cv.CurrentBuild
$displayVersion = $cv.DisplayVersion

# --- RAM ---
$cs = Get-CimInstance Win32_ComputerSystem
$ramGB = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)

Write-Host 'Operating system :' $os.Caption
Write-Host 'Version          :' $displayVersion '(build' $build ')'
Write-Host 'Architecture     :' $arch
Write-Host 'Total RAM        :' $ramGB 'GB'
Write-Host ''

# --- Verdict ---
# Qt 6 minimum: Windows 10 1809 (build 17763). PySide6 is 64-bit only.
$qt6MinBuild = 17763

Write-Host 'Verdict' -ForegroundColor Cyan
Write-Host '-------' -ForegroundColor Cyan

if (-not $is64Bit) {
    Write-Host '32-bit OS -> use PyQt5 instead of PySide6.' -ForegroundColor Yellow
    Write-Host '  PySide6 is 64-bit only on Windows.' -ForegroundColor Yellow
} elseif ($build -lt $qt6MinBuild) {
    Write-Host 'Windows build is too old for Qt 6 (needs 1809 / build 17763+).' -ForegroundColor Yellow
    Write-Host '  Use PyQt5 instead, or upgrade Windows 10.' -ForegroundColor Yellow
} else {
    Write-Host '64-bit Windows 10 build' $build '- PySide6 (Qt 6) should work.' -ForegroundColor Green
    Write-Host '  Next step: install a hello-world PySide6 window to confirm.' -ForegroundColor Green
}

Write-Host ''
Write-Host 'Record these values in AEX-design-decisions.md, open questions section.' -ForegroundColor Cyan
Write-Host ''

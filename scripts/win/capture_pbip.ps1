# Launch a PBIP project in Power BI Desktop (interactive Session 1) and capture page-by-page screenshots.
param(
    [string]$PbipPath = "",
    [int]$PageCount = 0,
    [string]$WorkDir = "C:\pbi-agent-work"
)

New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
$logFile = Join-Path $WorkDir "verify.log"
$targetFile = Join-Path $WorkDir "target_pbip.txt"
$pagesFile = Join-Path $WorkDir "target_pages.txt"

if (-not $PbipPath -and (Test-Path $targetFile)) {
    $PbipPath = (Get-Content $targetFile -Raw).Trim()
}
if ($PageCount -le 0 -and (Test-Path $pagesFile)) {
    $pVal = (Get-Content $pagesFile -Raw).Trim()
    if ($pVal -match '^\d+$') { $PageCount = [int]$pVal }
}
if ($PageCount -lt 1) { $PageCount = 1 }

"$(Get-Date -Format s) START PbipPath=$PbipPath PageCount=$PageCount" | Out-File $logFile -Encoding UTF8

Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32Window {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
}
"@

try {
    if ($PbipPath -and (Test-Path $PbipPath)) {
        Start-Process $PbipPath
    } else {
        Start-Process "shell:AppsFolder\Microsoft.MicrosoftPowerBIDesktop_8wekyb3d8bbwe!Microsoft.MicrosoftPowerBIDesktop"
    }

    $baseName = if ($PbipPath) { [System.IO.Path]::GetFileNameWithoutExtension($PbipPath) } else { "Power BI Desktop" }

    $proc = $null
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        $proc = Get-Process -Name "PBIDesktop" -ErrorAction SilentlyContinue |
            Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle -match [regex]::Escape($baseName) } |
            Select-Object -First 1
        if ($proc) { break }
    }
    if (-not $proc) {
        $proc = Get-Process -Name "PBIDesktop" -ErrorAction SilentlyContinue |
            Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle -match "Power BI Desktop" } |
            Select-Object -First 1
    }

    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing

    if ($proc) {
        Start-Sleep -Seconds 6
        $wshell = New-Object -ComObject WScript.Shell
        $wshell.AppActivate($proc.Id) | Out-Null
        [Win32Window]::ShowWindow($proc.MainWindowHandle, 3) | Out-Null
        [Win32Window]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
        Start-Sleep -Seconds 2
        "$(Get-Date -Format s) WINDOW=$($proc.MainWindowTitle)" | Out-File $logFile -Append -Encoding UTF8
    } else {
        "$(Get-Date -Format s) WARN: MainWindowTitle not matched within 45s" | Out-File $logFile -Append -Encoding UTF8
    }

    $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    for ($pg = 1; $pg -le $PageCount; $pg++) {
        $bmp = New-Object System.Drawing.Bitmap($bounds.Width, $bounds.Height)
        $graphics = [System.Drawing.Graphics]::FromImage($bmp)
        $graphics.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
        $outPng = Join-Path $WorkDir "verify_page_${pg}.png"
        $bmp.Save($outPng, [System.Drawing.Imaging.ImageFormat]::Png)
        if ($pg -eq 1) {
            $bmp.Save((Join-Path $WorkDir "verify_latest.png"), [System.Drawing.Imaging.ImageFormat]::Png)
        }
        $graphics.Dispose()
        $bmp.Dispose()
        "$(Get-Date -Format s) SAVED_PAGE_${pg} $outPng" | Out-File $logFile -Append -Encoding UTF8

        if ($pg -lt $PageCount) {
            [System.Windows.Forms.SendKeys]::SendWait("^{PGDN}")
            Start-Sleep -Seconds 2
        }
    }
    "$(Get-Date -Format s) SAVED ALL ($PageCount pages, $($bounds.Width)x$($bounds.Height))" | Out-File $logFile -Append -Encoding UTF8
} catch {
    "$(Get-Date -Format s) ERROR: $($_.Exception.Message)" | Out-File $logFile -Append -Encoding UTF8
    exit 1
}

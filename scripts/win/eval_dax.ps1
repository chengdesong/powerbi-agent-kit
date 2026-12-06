# Execute a DAX query against the active Power BI Desktop Analysis Services (msmdsrv.exe) instance and emit JSON.
param(
    [string]$DaxQuery = "",
    [string]$DaxBase64 = "",
    [string]$ExpectedTable = ""
)

if (-not $DaxQuery -and $DaxBase64) {
    $DaxQuery = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($DaxBase64))
}
if (-not $DaxQuery) {
    Write-Error "Provide -DaxQuery or -DaxBase64."
    exit 1
}

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# 1. Load Microsoft.PowerBI.AdomdClient.dll from Power BI Desktop installation
$adomdDll = $null
$appx = Get-AppxPackage *Microsoft.MicrosoftPowerBIDesktop* -ErrorAction SilentlyContinue | Select-Object -First 1
if ($appx) {
    $candidate = Join-Path $appx.InstallLocation "bin\Microsoft.PowerBI.AdomdClient.dll"
    if (Test-Path $candidate) { $adomdDll = $candidate }
}
if (-not $adomdDll -and (Test-Path "C:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll")) {
    $adomdDll = "C:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll"
}
if (-not $adomdDll) {
    Write-Error "Microsoft.PowerBI.AdomdClient.dll not found."
    exit 2
}
try {
    [void][System.Reflection.Assembly]::LoadFrom($adomdDll)
} catch {
    # Ignore unrelated loader exceptions when AdomdClient types load
}

# 2. Discover running msmdsrv.exe ports
$ports = @()
$procs = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "msmdsrv.exe" }
foreach ($p in $procs) {
    if ($p.CommandLine -match '-s\s+"([^"]+)"') {
        $dataDir = $matches[1]
        $portFile = Join-Path $dataDir "msmdsrv.port.txt"
        if (Test-Path $portFile) {
            $portStr = (Get-Content $portFile -Encoding Unicode -Raw).Trim([char]0, [char]10, [char]13, [char]32)
            if ($portStr -match '^\d+$') {
                $ports += [PSCustomObject]@{ Port = $portStr; LastWrite = (Get-Item $portFile).LastWriteTime }
            }
        }
    }
}
$ports = $ports | Sort-Object LastWrite -Descending

if ($ports.Count -eq 0) {
    Write-Error "No active Power BI Desktop Analysis Services (msmdsrv.exe) port found."
    exit 3
}

# 3. Connect to the matching instance (by ExpectedTable if provided, else most recent)
$selectedPort = $null
foreach ($item in $ports) {
    try {
        $conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$($item.Port)")
        $conn.Open()
        if ($ExpectedTable) {
            $cmdCheck = $conn.CreateCommand()
            $cmdCheck.CommandText = "EVALUATE FILTER(INFO.TABLES(), [Name] = `"$ExpectedTable`")"
            $rdrCheck = $cmdCheck.ExecuteReader()
            $hasMatch = $rdrCheck.Read()
            $rdrCheck.Close()
            $conn.Close()
            if ($hasMatch) { $selectedPort = $item.Port; break }
        } else {
            $conn.Close()
            $selectedPort = $item.Port
            break
        }
    } catch {
        # Try next port
    }
}

if (-not $selectedPort) {
    Write-Error "Could not match running model (ExpectedTable=$ExpectedTable) across $($ports.Count) msmdsrv instance(s)."
    exit 4
}

# 4. Execute DAX query and emit JSON
$conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$selectedPort")
$conn.Open()
$cmd = $conn.CreateCommand()
$cmd.CommandText = $DaxQuery
$reader = $cmd.ExecuteReader()

$rows = @()
while ($reader.Read()) {
    $obj = [ordered]@{}
    for ($i = 0; $i -lt $reader.FieldCount; $i++) {
        $colName = $reader.GetName($i)
        $val = if ($reader.IsDBNull($i)) { $null } else { $reader.GetValue($i) }
        $obj[$colName] = $val
    }
    $rows += [PSCustomObject]$obj
}
$reader.Close()
$conn.Close()

$result = [ordered]@{
    port = $selectedPort
    row_count = $rows.Count
    rows = $rows
}
$result | ConvertTo-Json -Depth 6

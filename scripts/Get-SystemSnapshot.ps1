<#
.SYNOPSIS
    Collect a real local system snapshot (disk / services / uptime) and emit it
    as JSON in the same shape health_check.py consumes.

.DESCRIPTION
    This is the "real data" companion to the portable Python tools. On Windows it
    reports actual free disk space on the system drive, the state of a short list
    of important services, and the uptime in hours. On a non-Windows host it
    no-ops gracefully (prints a notice and exits 0) so the repo stays safe to run
    anywhere.

.EXAMPLE
    pwsh ./scripts/Get-SystemSnapshot.ps1
    pwsh ./scripts/Get-SystemSnapshot.ps1 -OutFile snapshot.json

.NOTES
    Output can be fed to:  python health_check.py snapshot.json
#>
[CmdletBinding()]
param(
    [string]$OutFile
)

# Guard: only meaningful on Windows. $IsWindows exists on PowerShell 6+/Core;
# on Windows PowerShell 5.1 it is undefined, which itself implies Windows.
$onWindows = $true
if (Test-Path variable:IsWindows) { $onWindows = $IsWindows }

if (-not $onWindows) {
    Write-Host "Get-SystemSnapshot: non-Windows OS detected - nothing to collect. Exiting cleanly."
    exit 0
}

try {
    $sysDrive = $env:SystemDrive
    if (-not $sysDrive) { $sysDrive = "C:" }
    $driveLetter = $sysDrive.TrimEnd(":", "\")

    $disk = Get-CimInstance -ClassName Win32_LogicalDisk -Filter "DeviceID='$driveLetter`:'" -ErrorAction Stop
    $freeGb  = [math]::Round($disk.FreeSpace / 1GB, 1)
    $totalGb = [math]::Round($disk.Size / 1GB, 1)

    # Uptime from last boot time.
    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    $lastBoot = $os.LastBootUpTime
    $uptimeHours = [math]::Round((New-TimeSpan -Start $lastBoot -End (Get-Date)).TotalHours, 1)

    # A short list of services a help-desk tech typically cares about.
    $watch = @("Dnscache", "Dhcp", "Spooler", "WinDefend", "wuauserv")
    $services = @{}
    foreach ($name in $watch) {
        $svc = Get-Service -Name $name -ErrorAction SilentlyContinue
        if ($null -ne $svc) {
            $services[$name] = if ($svc.Status -eq "Running") { "running" } else { "stopped" }
        }
    }

    $snapshot = [ordered]@{
        hostname          = $env:COMPUTERNAME
        disk_free_gb      = $freeGb
        disk_total_gb     = $totalGb
        uptime_hours      = $uptimeHours
        services          = $services
        critical_services = @("Dnscache", "WinDefend")
    }

    # health_check.py accepts either a top-level list or {"hosts": [...]}.
    $payload = [ordered]@{ hosts = @($snapshot) }
    $json = $payload | ConvertTo-Json -Depth 5

    if ($OutFile) {
        $json | Out-File -FilePath $OutFile -Encoding utf8
        Write-Host "Snapshot written to $OutFile"
    } else {
        Write-Output $json
    }
}
catch {
    Write-Error "Failed to collect system snapshot: $($_.Exception.Message)"
    exit 1
}

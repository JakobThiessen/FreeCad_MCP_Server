# Live progress of a running single-gate or stage-12 smoke run (reads the newest freecad-stage12-run-*\smoke.log).
# Usage: powershell -File tests\show_gate_progress.ps1 [-Log <path to smoke.log>]
param([string]$Log = '')
if (-not $Log) {
    $newest = Get-ChildItem (Join-Path $env:TEMP 'freecad-stage12-run-*') -Directory | Sort-Object CreationTime -Descending | Select-Object -First 1
    $Log = Join-Path $newest.FullName 'smoke.log'
}
$start = (Get-Item (Split-Path $Log)).CreationTime
while ($true) {
    Clear-Host
    $lines = @(Get-Content $Log -ErrorAction SilentlyContinue | Where-Object { $_ -match '^\d\d:\d\d:\d\d (PROGRESS|START|PASS|FAIL)' })
    $last = $lines | Select-Object -Last 1
    $percent = 0
    if ($last -match '(\d+)%') { $percent = [int]$Matches[1] }
    $total = $null
    if ($last -match 'PASS (\d+)/(\d+)') { $percent = [int](100 * [int]$Matches[1] / [int]$Matches[2]) }
    Write-Host ("Log: {0}" -f $Log)
    Write-Host ("Laufzeit: {0:hh\:mm\:ss}" -f ((Get-Date) - $start))
    Write-Host ('[' + ('#' * [int]($percent / 2)) + ('.' * (50 - [int]($percent / 2))) + "] $percent%")
    Write-Host ''
    $lines | Select-Object -Last 8 | ForEach-Object { Write-Host $_ }
    $tail = Get-Content $Log -Tail 300 -ErrorAction SilentlyContinue
    if ($tail -match 'Stage12b .* report:' -or $tail -match '"success": true') { Write-Host ''; Write-Host 'FERTIG'; break }
    Start-Sleep -Seconds 5
}

# Sincronizare automata a documentatiei cuptorului de pe GitHub (ramura cuptor-impregnare).
# Se ruleaza O SINGURA DATA pe calculatorul din fabrica (dublu-click pe sincronizare_fabrica.bat).
# Face:  1) git pull acum
#        2) o sarcina Windows care face git pull la logare si apoi din ora in ora
# Jurnal: sync.log in acest folder (nu se urca pe GitHub).
# Dezinstalare:  Unregister-ScheduledTask -TaskName "Sync cuptor impregnare" -Confirm:$false

$ErrorActionPreference = "Stop"
$repo = $PSScriptRoot
$task = "Sync cuptor impregnare"

$git = (Get-Command git -ErrorAction SilentlyContinue).Source
if (-not $git) {
    Write-Host "Git nu este instalat. Instalati-l de la https://git-scm.com/download/win si rulati din nou." -ForegroundColor Red
    exit 1
}

Write-Host "Folder: $repo"
Write-Host "1) Descarc ultimele modificari..." -ForegroundColor Cyan
& $git -C $repo pull --ff-only origin cuptor-impregnare
if ($LASTEXITCODE -ne 0) {
    Write-Host "Pull nereusit. Probabil ati modificat fisiere aici: 'git -C `"$repo`" status' arata care." -ForegroundColor Yellow
}

# sarcina ruleaza sync_pull.ps1 (pull silentios + jurnal sync.log)
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument ("-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"{0}`"" -f (Join-Path $repo "sync_pull.ps1"))
$hourly = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Write-Host "2) Creez sarcina programata '$task'..." -ForegroundColor Cyan
try {
    Register-ScheduledTask -TaskName $task -Action $action -Trigger $logon, $hourly -Settings $settings -Force | Out-Null
    Write-Host "   OK: sincronizare la logare + din ora in ora." -ForegroundColor Green
} catch {
    # fara drepturi pentru declansatorul la logare: doar orar + scurtatura in Startup
    Register-ScheduledTask -TaskName $task -Action $action -Trigger $hourly -Settings $settings -Force | Out-Null
    $startup = [Environment]::GetFolderPath("Startup")
    Set-Content -LiteralPath (Join-Path $startup "Sync cuptor impregnare.bat") -Encoding ASCII `
        -Value "@git -C `"$repo`" pull --ff-only origin cuptor-impregnare >nul 2>&1"
    Write-Host "   OK: sincronizare din ora in ora + la pornire (folderul Startup)." -ForegroundColor Green
}
Write-Host "Gata. Documentele din acest folder se actualizeaza singure." -ForegroundColor Green

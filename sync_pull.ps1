# Rulat de sarcina programata "Sync cuptor impregnare": descarca modificarile de pe GitHub.
# Jurnal in sync.log (ultimele 200 de linii).
$repo = $PSScriptRoot
$log = Join-Path $repo "sync.log"
$out = (& git -C $repo pull --ff-only origin cuptor-impregnare 2>&1 | ForEach-Object { "$_".Trim() }) -join " | "
Add-Content -LiteralPath $log -Value ("{0}  {1}" -f (Get-Date -Format s), $out)
$lines = Get-Content -LiteralPath $log
if ($lines.Count -gt 200) { $lines | Select-Object -Last 200 | Set-Content -LiteralPath $log }

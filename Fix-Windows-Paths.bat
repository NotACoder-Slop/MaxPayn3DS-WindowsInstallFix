@echo off
setlocal
cd /d "%~dp0"
if not exist "scripts\pack_campaign_cast.py" (
  echo Put this file in the MaxPayn3DS folder ^(the one with the scripts folder^), then run it again.
  pause
  exit /b 1
)
echo Fixing Windows path handling in the scripts folder...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "iex ((Get-Content -Raw -LiteralPath '%~f0') -split '#PSCODE#')[-1]"
if errorlevel 1 (
  echo.
  echo Patch failed. Check the messages above.
  pause
  exit /b 1
)
echo.
echo Done. Now double-click Install-Windows.bat again. It resumes where it stopped.
pause
exit /b 0
rem #PSCODE#
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$rows = @'
scripts/pack_campaign_cast.py<<>>skin_model=(str(src.parent)+'/',src.name)<<>>skin_model=(src.parent.as_posix()+'/',src.name)
scripts/pack_campaign_faces.py<<>>[str(Path(model).parent)+'/textures',path+'sharedtextures']<<>>[Path(model).parent.as_posix()+'/textures',path+'sharedtextures']
scripts/pack_campaign_audio.py<<>>if str(path.parent)!='data/database/sounds'<<>>if path.parent.as_posix()!='data/database/sounds'
scripts/pack_campaign_nav.py<<>>str(Path(cfg['level']).with_suffix('.ai'))<<>>Path(cfg['level']).with_suffix('.ai').as_posix()
scripts/pack_campaign_items.py<<>>candidates=[str(Path(model).parent/'textures'/bitmap)<<>>candidates=[(Path(model).parent/'textures'/bitmap).as_posix()
'@ -split "`r?`n"
$bad = 0
foreach ($row in $rows) {
  if (-not $row.Trim()) { continue }
  $f, $old, $new = $row -split '<<>>', 3
  $path = Join-Path $root $f
  if (-not (Test-Path $path)) { Write-Host "MISSING  $f"; $bad++; continue }
  $text = [IO.File]::ReadAllText($path)
  $hits = ([regex]::Matches($text, [regex]::Escape($old))).Count
  if ($hits -eq 0 -and $text.Contains($new)) { Write-Host "already fixed  $f"; continue }
  if ($hits -ne 1) { Write-Host "NOT FOUND ONCE  $f ($hits matches)"; $bad++; continue }
  $backup = Join-Path $root ('.installer\path-fix-backup\' + ($f -replace '/', '\'))
  New-Item -ItemType Directory -Force -Path (Split-Path $backup) | Out-Null
  Copy-Item $path $backup -Force
  [IO.File]::WriteAllText($path, $text.Replace($old, $new), (New-Object Text.UTF8Encoding $false))
  Write-Host "fixed  $f"
}
if ($bad -gt 0) { Write-Host "Some files could not be patched. Check the messages above."; exit 1 }
Write-Host "All files patched."
exit 0

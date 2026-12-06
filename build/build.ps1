# PLAYMIND — compila el .exe (PyInstaller) y el instalador (Inno Setup).
# Uso, desde la carpeta raíz de PLAYMIND:   powershell -ExecutionPolicy Bypass -File build\build.ps1
param([string]$PythonPath)
$ErrorActionPreference = "Stop"
$root  = Split-Path -Parent $PSScriptRoot
$build = Join-Path $root "build"
$stage = Join-Path $build "stage"
Set-Location $root
$python = "python"
$pythonArgs = @()
if ($PythonPath) {
  $python = (Resolve-Path -LiteralPath $PythonPath).Path
} elseif (Get-Command py.exe -ErrorAction SilentlyContinue) {
  $python = "py.exe"
  $pythonArgs = @("-3.12")
}

Write-Host "1/4 Dependencias"
& $python @pythonArgs -m pip install --quiet --disable-pip-version-check -r "$build\requirements-windows.txt"
if ($LASTEXITCODE -ne 0) { throw "No se han podido preparar las dependencias de Python" }

Write-Host "2/4 Copia limpia del código (sin tus datos de spike\out ni pruebas)"
if (Test-Path -LiteralPath $stage) {
  $stageDir = Get-Item -LiteralPath $stage
  if ($stageDir.FullName -ne (Join-Path $PSScriptRoot "stage") -or $stageDir.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw "La carpeta temporal no coincide con build\stage"
  }
  Remove-Item -LiteralPath $stageDir.FullName -Recurse -Force
}
robocopy "$root\prototype" "$stage\prototype" /E /XD tests fixtures __pycache__ /XF eval_real.py export_fixtures.py desktop.py *.pyc /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) { throw "No se ha podido preparar prototype" }
robocopy "$root\spike" "$stage\spike" /E /XD out tests __pycache__ /XF probe*.py *.pyc /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) { throw "No se ha podido preparar spike" }

Write-Host "3/4 PyInstaller"
$exclude = "ui","service","engine","library_io","i18n","sync","synthetic","cli","spike","launchers","steam_local","steam_store" |
  ForEach-Object { "--exclude-module"; $_ }
& $python @pythonArgs -m PyInstaller --noconfirm --clean --windowed --name PLAYMIND `
  --icon "$build\playmind-cartas.ico" --version-file "$build\version.txt" `
  --add-data "$stage\prototype;prototype" --add-data "$stage\spike;spike" `
  --add-data "$build\playmind-cartas.ico;assets" `
  --additional-hooks-dir "$build\hooks" `
  --hidden-import pystray._win32 --collect-submodules webview `
  @exclude `
  --distpath "$build\dist" --workpath "$build\work" --specpath "$build\work" `
  "$root\prototype\desktop.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller ha fallado" }

Copy-Item -LiteralPath "$root\LICENSE", "$root\THIRD_PARTY_NOTICES.md" -Destination "$build\dist\PLAYMIND"
& $python @pythonArgs "$build\collect_notices.py" "$build\dist\PLAYMIND\Licencias"
if ($LASTEXITCODE -ne 0) { throw "No se han podido preparar los avisos de licencia" }

Write-Host "4/4 Instalador"
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
          "C:\Program Files\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { Write-Warning "No encuentro Inno Setup 6: instálalo con  winget install JRSoftware.InnoSetup"; exit 1 }
& $iscc "$build\playmind.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup ha fallado" }
Write-Host "`nDone:`n  $build\dist\PLAYMIND\PLAYMIND.exe`n  $build\installer\PLAYMIND-Setup-0.9.0.exe"

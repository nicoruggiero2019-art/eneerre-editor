param([string]$PythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath $PythonExe)) { throw 'Indicá -PythonExe con la ruta a Python 3.12.' }
& $PythonExe -c "import sys; assert sys.version_info[:2] == (3,12), 'Se requiere Python 3.12'"
if ($LASTEXITCODE -ne 0) { throw 'Versión Python no compatible.' }
& $PythonExe -m venv (Join-Path $PSScriptRoot '.venv')
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno.' }
$EditorPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $EditorPython -m pip install -r (Join-Path $PSScriptRoot 'requirements-lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación de dependencias.' }
Get-Command ffmpeg,ffprobe -ErrorAction Stop | Out-Null
& $EditorPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependencias incompatibles.' }
Write-Host 'Instalación lista. Abrí INICIAR_EDITOR.cmd.'

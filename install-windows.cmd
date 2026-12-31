@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "DEST=%LOCALAPPDATA%\FabVey-CAD-Toolkit\0.4.0"
if defined FABVEY_INSTALL_DIR set "DEST=%FABVEY_INSTALL_DIR%"
if exist "%DEST%" (
  echo Destination already exists. Choose a new FABVEY_INSTALL_DIR.
  exit /b 1
)
python -c "import sys,struct;sys.exit(sys.version_info[:2] != (3,13) or struct.calcsize('P') != 8)" || (
  echo Python 3.13 x64 required on PATH.
  exit /b 1
)
python -m venv "%DEST%" || exit /b 1
set "BIN=%DEST%\Scripts"
"%BIN%\python.exe" -m pip install ".[assembly]" || exit /b 1
"%BIN%\python.exe" -m pip check || exit /b 1
popd
"%BIN%\fabvey-cad.exe" --help >nul || exit /b 1
"%BIN%\fabvey-inspect.exe" nc1 "%~dp0samples\plate.nc1" || exit /b 1
echo Installed CLI programs in "%BIN%"

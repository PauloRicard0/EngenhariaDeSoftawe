@echo off
rem Roda toda a bateria de testes (análise estática, testes Python e verificações Node). Veja tests\run_all.py --help.
cd /d "%~dp0"
py -3 -m pip install --quiet -r requirements-dev.txt
py -3 tests\run_all.py %*
echo.
pause

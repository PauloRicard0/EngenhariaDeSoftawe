@echo off
rem Atalho de transicao (12.6): os antigos Iniciar_*.cmd foram removidos. Use PCM_Server.exe.
cd /d "%~dp0"
start "" "%~dp0PCM_Server.exe"

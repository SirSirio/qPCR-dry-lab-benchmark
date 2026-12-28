@echo off
rem Shows the gel protocol on the simulated OT-2, from whatever folder it is started. More choices behind it go to the protocol: gel.cmd --strips 12
setlocal
cd /d "%~dp0"
set "PY=%~dp0..\..\..\.venv-cell\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0.venv-cell\Scripts\python.exe"
if not exist "%PY%" echo The Python of this repository was not found: .venv-cell in its main folder. & exit /b 1
rem (goto) ends this file, and the rest of the line still runs. Without it, Ctrl-C would ask "Terminate batch job (Y/N)?"
(goto) 2>nul & "%PY%" -m src.ot2 run gel --viewer %*

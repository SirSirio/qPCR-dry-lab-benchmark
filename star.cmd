@echo off
rem Opens an exercise with the Hamilton STARlet in the 3D page, from whatever folder it is started:  star.cmd   or   star.cmd 03_loop.py
rem It reads my_experiments and changes nothing there. See src\exercise\__main__.py
setlocal
set "PY=%~dp0..\..\..\.venv-cell\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0.venv-cell\Scripts\python.exe"
if not exist "%PY%" echo The Python of this repository was not found: .venv-cell in its main folder. & exit /b 1
rem (goto) ends this file, and the rest of its line still runs. Without it, Ctrl-C would ask "Terminate batch job (Y/N)?"
(goto) 2>nul & cd /d "%~dp0" & "%PY%" -m src.exercise %*

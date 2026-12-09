@echo off
REM Build LowLight Studio on Windows (requires Python 3.10+ on PATH).
REM Output: dist\LowLightStudio\LowLightStudio.exe  and  dist-onefile\LowLightStudio.exe
setlocal
python -m venv .venv || goto :error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt || goto :error
python -m pytest -q || goto :error
pyinstaller --noconfirm --clean LowLightStudio.spec || goto :error
set LLS_ONEFILE=1
pyinstaller --noconfirm LowLightStudio.spec --distpath dist-onefile --workpath build-onefile || goto :error
set LLS_ONEFILE=
dist\LowLightStudio\LowLightStudio.exe --self-test --log selftest-exe.txt
type selftest-exe.txt
echo.
echo Done. Run dist\LowLightStudio\LowLightStudio.exe
echo Optional installer: install Inno Setup 6 and run
echo   "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\LowLightStudio.iss
goto :eof
:error
echo Build failed.
exit /b 1

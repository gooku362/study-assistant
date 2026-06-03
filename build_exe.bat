@echo off
setlocal
cd /d "%~dp0"

set DATA_BACKUP=%TEMP%\StudyAssistant_data_backup_%RANDOM%%RANDOM%
if exist "dist\StudyAssistant\data" (
    echo [0/3] Backing up existing data folder...
    mkdir "%DATA_BACKUP%" >nul 2>nul
    xcopy /E /I /Y "dist\StudyAssistant\data" "%DATA_BACKUP%\data" >nul
)

echo [1/3] Installing dependencies...
python -m pip install -r requirements.txt pyinstaller
if %errorlevel% neq 0 goto :error

echo [2/3] Building StudyAssistant.exe...
python -m PyInstaller StudyAssistant.spec --clean --noconfirm
if %errorlevel% neq 0 goto :error

if exist "%DATA_BACKUP%\data" (
    echo [2.5/3] Restoring existing data folder...
    xcopy /E /I /Y "%DATA_BACKUP%\data" "dist\StudyAssistant\data" >nul
)

echo [3/3] Done.
echo EXE: %cd%\dist\StudyAssistant\StudyAssistant.exe
echo Data folder will be created next to the exe on first launch.
pause
exit /b 0

:error
if exist "%DATA_BACKUP%\data" (
    echo Restoring data after failed build...
    xcopy /E /I /Y "%DATA_BACKUP%\data" "dist\StudyAssistant\data" >nul
)
echo Build failed. Please check the error above.
pause
exit /b 1

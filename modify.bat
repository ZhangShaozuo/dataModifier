@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "ADB=C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe"
set "DEV=127.0.0.1:16416"
set "PKG=com.easytech.android.ew6"
set "SAVEDIR=/data/data/%PKG%"
set "WORK=%~dp0"
set "EDITOR=%WORK%ew6_local_editor.py"
set "MODE=battles"
if /i "%~1"=="items" set "MODE=items"
if not "%~1"=="" if /i not "%~1"=="items" (
    echo Usage: modify.bat [items]
    exit /b 1
)

if not exist "%ADB%" (
    echo ERROR: adb.exe not found: "%ADB%"
    exit /b 1
)
if not exist "%EDITOR%" (
    echo ERROR: ew6_local_editor.py not found.
    exit /b 1
)
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python 3 is not available via the python command.
    exit /b 1
)

:input
if "%MODE%"=="items" goto :backup_setup
set "BATTLES="
set /p "BATTLES=Enter number of battles (e.g. 180): "
python -c "import os,sys; s=os.environ.get('BATTLES',''); sys.exit(0 if s.isascii() and s.isdecimal() and 0 < int(s) <= 1342177 else 1)" >nul 2>&1
if errorlevel 1 (
    echo Enter a positive integer not greater than 1342177.
    goto :input
)

:backup_setup
set "STAMP="
for /f "delims=" %%T in ('python -c "from datetime import datetime; print(datetime.now().isoformat(timespec='microseconds').replace(':','').replace('-','').replace('.','_').replace('T','_'))"') do set "STAMP=%%T"
if not defined STAMP (
    echo ERROR: Could not generate backup directory name.
    exit /b 1
)
set "BACKUP=%WORK%backups\%STAMP%"
set "NEW=%BACKUP%\headquarter_modified.sav"
set "REMOTE=/data/local/tmp/ew6_%STAMP%"
mkdir "%BACKUP%" 2>nul
if errorlevel 1 (
    echo ERROR: Could not create backup directory: "%BACKUP%"
    exit /b 1
)

echo.
echo [1/6] Connecting to %DEV% and checking root...
"%ADB%" connect "%DEV%"
if errorlevel 1 goto :fail
"%ADB%" -s "%DEV%" root
if errorlevel 1 goto :fail
rem adb root can restart adbd; reconnect and wait for it to become ready.
for /l %%R in (1,1,5) do (
    timeout /t 2 /nobreak >nul
    "%ADB%" connect "%DEV%"
    "%ADB%" -s "%DEV%" shell id > "%BACKUP%\adb_id.txt" 2>&1
    findstr /C:"uid=0(root)" "%BACKUP%\adb_id.txt" >nul
    if not errorlevel 1 goto :root_ready
)
echo ERROR: Root is not available after reconnecting.
goto :fail
:root_ready

echo [2/6] Stopping game and backing up original saves...
"%ADB%" -s "%DEV%" shell am force-stop "%PKG%"
if errorlevel 1 goto :fail
"%ADB%" -s "%DEV%" pull "%SAVEDIR%/headquarter.sav" "%BACKUP%\headquarter.sav"
if errorlevel 1 goto :fail
"%ADB%" -s "%DEV%" pull "%SAVEDIR%/headquarter.bak" "%BACKUP%\headquarter.bak"
if errorlevel 1 goto :fail
python "%EDITOR%" "%BACKUP%\headquarter.bak" >nul
if errorlevel 1 goto :fail

if "%MODE%"=="items" goto :item_input
set "EDIT_ARGS=--battles %BATTLES%"
goto :create

:item_input
echo.
echo Current balances:
python "%EDITOR%" "%BACKUP%\headquarter.sav"
if errorlevel 1 goto :fail
echo Enter amounts to ADD, not final balances. Leave blank or enter 0 to keep the original value.
echo The resulting balance must not exceed 999.
set "MANUSCRIPT="
set "LAUREL="
set "SILVER="
set /p "MANUSCRIPT=Tactical manuscript (212) +: "
set /p "LAUREL=Gold laurel (213) +: "
set /p "SILVER=Imperial silver (214) +: "
python -c "import os,sys; a=[os.environ.get(k,'') for k in ('MANUSCRIPT','LAUREL','SILVER')]; sys.exit(0 if any(a) and all(not x or (x.isascii() and x.isdecimal() and int(x)<=999) for x in a) else 1)" >nul 2>&1
if errorlevel 1 (
    echo Enter at least one increase from 0 to 999, or leave individual values blank.
    goto :item_input
)
set "EDIT_ARGS="
if defined MANUSCRIPT set "EDIT_ARGS=%EDIT_ARGS% --manuscript %MANUSCRIPT%"
if defined LAUREL set "EDIT_ARGS=%EDIT_ARGS% --laurel %LAUREL%"
if defined SILVER set "EDIT_ARGS=%EDIT_ARGS% --silver %SILVER%"

:create
echo [3/6] Creating and validating the modified save...
python "%EDITOR%" "%BACKUP%\headquarter.sav" %EDIT_ARGS% --output "%NEW%"
if errorlevel 1 goto :fail
if not exist "%NEW%" goto :fail

echo [4/6] Writing the modified save to the local test instance...
"%ADB%" -s "%DEV%" push "%NEW%" "%REMOTE%.sav"
if errorlevel 1 goto :fail
"%ADB%" -s "%DEV%" shell "am force-stop %PKG%"
if errorlevel 1 goto :fail
"%ADB%" -s "%DEV%" shell "cat %REMOTE%.sav > %SAVEDIR%/headquarter.sav"
if errorlevel 1 goto :rollback
"%ADB%" -s "%DEV%" shell "cat %REMOTE%.sav > %SAVEDIR%/headquarter.bak"
if errorlevel 1 goto :rollback
"%ADB%" -s "%DEV%" shell sync
if errorlevel 1 goto :rollback

echo [5/6] Reading back both files and verifying...
"%ADB%" -s "%DEV%" pull "%SAVEDIR%/headquarter.sav" "%BACKUP%\readback.sav"
if errorlevel 1 goto :rollback
"%ADB%" -s "%DEV%" pull "%SAVEDIR%/headquarter.bak" "%BACKUP%\readback.bak"
if errorlevel 1 goto :rollback
fc /b "%NEW%" "%BACKUP%\readback.sav" >nul
if errorlevel 1 goto :rollback
fc /b "%NEW%" "%BACKUP%\readback.bak" >nul
if errorlevel 1 goto :rollback
python "%EDITOR%" "%BACKUP%\readback.sav"
if errorlevel 1 goto :rollback

echo [6/6] Complete.
"%ADB%" -s "%DEV%" shell "rm -f %REMOTE%.sav" >nul 2>&1
echo.
echo SUCCESS: Both saves match the modified file.
echo Original backup: "%BACKUP%"
echo Game is stopped. Open it manually.
exit /b 0

:rollback
echo ERROR: Import or verification failed. Restoring original saves...
"%ADB%" -s "%DEV%" shell am force-stop "%PKG%"
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" push "%BACKUP%\headquarter.sav" "%REMOTE%_restore.sav"
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" push "%BACKUP%\headquarter.bak" "%REMOTE%_restore.bak"
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" shell "cat %REMOTE%_restore.sav > %SAVEDIR%/headquarter.sav"
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" shell "cat %REMOTE%_restore.bak > %SAVEDIR%/headquarter.bak"
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" shell sync
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" pull "%SAVEDIR%/headquarter.sav" "%BACKUP%\restored.sav"
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" pull "%SAVEDIR%/headquarter.bak" "%BACKUP%\restored.bak"
if errorlevel 1 goto :restore_failed
fc /b "%BACKUP%\headquarter.sav" "%BACKUP%\restored.sav" >nul
if errorlevel 1 goto :restore_failed
fc /b "%BACKUP%\headquarter.bak" "%BACKUP%\restored.bak" >nul
if errorlevel 1 goto :restore_failed
"%ADB%" -s "%DEV%" shell "rm -f %REMOTE%.sav %REMOTE%_restore.sav %REMOTE%_restore.bak" >nul 2>&1
echo Original saves restored and verified.
echo Backup: "%BACKUP%"
exit /b 1

:restore_failed
echo ERROR: Automatic rollback failed or could not be verified.
echo Keep the game closed. Original files are here: "%BACKUP%"
exit /b 2

:fail
echo ERROR: Operation stopped before writing the game saves.
echo Check connection, permissions, or editor errors above.
echo Backup directory: "%BACKUP%"
exit /b 1

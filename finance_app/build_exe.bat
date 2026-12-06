@echo off
setlocal

REM Se place dans le dossier finance_app quel que soit le repertoire d'appel
pushd "%~dp0"

set "PYINSTALLER=%~dp0.venv\Scripts\pyinstaller.exe"
if not exist "%PYINSTALLER%" (
    echo [ERREUR] PyInstaller introuvable : "%PYINSTALLER%"
    echo Verifiez que l'environnement virtuel finance_app\.venv est bien installe.
    popd
    exit /b 1
)

echo ============================================================================
echo  Compilation Windows (.exe) - Finance_ENSI_Annuites_Emprunts
echo ============================================================================
echo.

"%PYINSTALLER%" ^
    --clean ^
    --noconfirm ^
    --onefile ^
    --windowed ^
    --name "Finance_ENSI_Annuites_Emprunts" ^
    --collect-all customtkinter ^
    --hidden-import=matplotlib.backends.backend_tkagg ^
    --hidden-import=matplotlib.backends.backend_agg ^
    --hidden-import=PIL._tkinter_finder ^
    main.py

set "BUILD_ERR=%ERRORLEVEL%"
if not "%BUILD_ERR%"=="0" (
    echo.
    echo [ERREUR] Echec de la compilation PyInstaller ^(code %BUILD_ERR%^).
    popd
    exit /b %BUILD_ERR%
)

echo.
echo [SUCCES] Executable genere dans : "%~dp0dist\Finance_ENSI_Annuites_Emprunts.exe"
popd
exit /b 0

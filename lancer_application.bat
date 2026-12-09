@echo off
cd /d "%~dp0"
echo ======================================================
echo   VERIFICATION DES DEPENDANCES PYTHON...
echo ======================================================
python -m pip install --quiet -r requirements.txt
echo ======================================================
echo   LANCEMENT DU STUDIO DE FUSION MULTIMODALE (IHM 5A)
echo ======================================================
python src/main.py
pause

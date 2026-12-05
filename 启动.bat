@echo off
title Pixiv Manga Collector
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python was not found. Please install Python 3.10 or newer
  echo and enable "Add Python to PATH" during installation.
  echo Download: https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

python -c "import requests" >nul 2>nul
if not errorlevel 1 goto haveRequests
echo.
echo Installing the required package: requests ...
python -m pip install requests
:haveRequests

python -c "import PIL" >nul 2>nul
if not errorlevel 1 goto havePillow
echo.
echo [Optional] Pillow: thumbnails, LSB hidden-metadata scan, ugoira to gif.
set /p INSTALL_PILLOW=Install Pillow now? [Y/n]:
if /i "%INSTALL_PILLOW%"=="n" goto havePillow
python -m pip install pillow
:havePillow

python -c "import webview" >nul 2>nul
if not errorlevel 1 goto haveWebview
echo.
echo [Optional] pywebview: the built-in Pixiv login window (one-click token).
echo   You can skip this and use manual paste / auto-install inside the page.
set /p INSTALL_WEBVIEW=Install pywebview now? [Y/n]:
if /i "%INSTALL_WEBVIEW%"=="n" goto haveWebview
python -m pip install pywebview
:haveWebview

echo.
echo Starting Pixiv Manga Collector at http://127.0.0.1:8765
echo The browser should open automatically.
echo Close this window to stop the server.
echo.
python server.py --open
if errorlevel 1 pause

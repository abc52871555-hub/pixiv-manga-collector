@echo off
chcp 936 >nul
title Pixiv Manga Collector
cd /d "%~dp0"

if not exist "代码\server.py" (
  echo.
  echo Cannot find 代码\server.py
  echo Please keep the folder structure: 代码 / 输入 / 输出
  echo.
  pause
  exit /b 1
)

if not exist "输入" mkdir "输入"
if not exist "输出" mkdir "输出"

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
echo Code:   代码\        Input: 输入\        Output: 输出\
echo The browser should open automatically.
echo Close this window to stop the server.
echo.
cd /d "%~dp0代码"
python server.py --open
if errorlevel 1 pause

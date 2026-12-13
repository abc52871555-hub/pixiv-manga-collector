@echo off
chcp 936 >nul
setlocal EnableExtensions
title Pixiv 漫画采集器 - 启动器
cd /d "%~dp0"

echo ============================================================
echo   Pixiv 漫画采集器   启动检查
echo   时间: %date% %time%
echo   目录: %~dp0
echo ============================================================
echo.

echo [1/7] 检查程序文件
if not exist "代码\server.py" goto missing_code
echo   代码  OK   %~dp0代码
if not exist "输入" mkdir "输入"
if not exist "输出" mkdir "输出"
if not exist "输出\logs" mkdir "输出\logs"
echo   输入  OK   %~dp0输入
echo   输出  OK   %~dp0输出
echo.

echo [2/7] 检查 Python
where python >nul 2>nul
if errorlevel 1 goto missing_python
set "PYVER=未知"
for /f "delims=" %%v in ('python -c "import sys;print(sys.version.split()[0])" 2^>nul') do set "PYVER=%%v"
echo   Python %PYVER%  OK
echo.

echo [3/7] 检查依赖
python -c "import requests" >nul 2>nul
if errorlevel 1 goto install_requests
echo   requests     OK
goto check_pillow
:install_requests
echo   requests     缺失，正在自动安装...
python -m pip install requests
if errorlevel 1 goto pip_fail
echo   requests     安装完成
:check_pillow
python -c "import PIL" >nul 2>nul
if not errorlevel 1 goto have_pillow
echo   Pillow       未安装（可选：缩略图 / LSB 深扫 / 动图转 gif）
set /p INSTALL_PILLOW=   现在装 Pillow 吗? [Y/n]:
if /i "%INSTALL_PILLOW%"=="n" goto check_webview
python -m pip install pillow
if errorlevel 1 echo   Pillow       安装失败，可稍后手动装
goto check_webview
:have_pillow
echo   Pillow       OK
:check_webview
python -c "import webview" >nul 2>nul
if not errorlevel 1 goto have_webview
echo   pywebview    未安装（可选：一键登录窗口，不装也能手动粘贴授权码）
set /p INSTALL_WEBVIEW=   现在装 pywebview 吗? [Y/n]:
if /i "%INSTALL_WEBVIEW%"=="n" goto deps_done
python -m pip install pywebview
if errorlevel 1 echo   pywebview    安装失败，可稍后手动装
goto deps_done
:have_webview
echo   pywebview    OK
:deps_done
echo.

echo [4/7] 检查账号与设置
if not exist "代码\pixiv_通行密钥.json" goto no_key
echo   密钥        已找到  代码\pixiv_通行密钥.json（启动后会自动连接）
goto settings_check
:no_key
echo   密钥        未找到，启动后在页面里点「提取通行密钥」
:settings_check
if not exist "代码\settings.json" goto no_settings
echo   设置        settings.json 已保存
goto stop_old
:no_settings
echo   设置        还没保存过，使用默认值
:stop_old
echo.

echo [5/7] 检查端口 8765
netstat -ano | findstr ":8765" >nul 2>nul
if errorlevel 1 goto port_free
echo   8765 当前被占用
goto port_done
:port_free
echo   8765 可用
:port_done
echo.

echo [6/7] 关闭上一次的实例
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1; if (-not $c) { Write-Output '  没有正在运行的旧实例' } else { $p = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $c.OwningProcess) -ErrorAction SilentlyContinue; if ($p -and $p.CommandLine -match 'server\.py') { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 900; Write-Output ('  已关闭旧实例 PID ' + $c.OwningProcess) } else { Write-Output '  8765 被其他程序占用，未自动关闭' } }"
echo.

echo [7/7] 启动服务
echo   日志会实时显示在下面，同时写入 输出\logs\app.log
echo   出错时：把这段窗口内容或 app.log 发给作者
echo ------------------------------------------------------------
cd /d "%~dp0代码"
python server.py --open
set "EXITCODE=%errorlevel%"
echo ------------------------------------------------------------
echo 服务已退出，退出码 %EXITCODE%
if not "%EXITCODE%"=="0" echo [错误] 上面有报错信息，请截图或查看 输出\logs\app.log
echo 窗口会保持打开，按任意键关闭。
pause >nul
exit /b %EXITCODE%

:missing_code
echo [错误] 找不到 代码\server.py
echo        请保持目录结构：代码 / 输入 / 输出
goto fail_pause
:missing_python
echo [错误] 没有找到 python 命令
echo        请安装 Python 3.10+ 并勾选 Add Python to PATH
echo        https://www.python.org/downloads/
goto fail_pause
:pip_fail
echo [错误] 依赖安装失败，请检查网络或代理后重试
goto fail_pause
:fail_pause
echo.
echo 按任意键关闭窗口。
pause >nul
exit /b 1

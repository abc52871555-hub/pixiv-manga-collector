@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0"
title Pixiv 漫画采集器

if not exist "代码\server.py" goto missing_code
where python >nul 2>nul
if errorlevel 1 goto missing_python

python -c "import requests" >nul 2>nul
if not errorlevel 1 goto run
echo 正在安装运行依赖（只需一次）...
python -m pip install -r "代码\requirements.txt"
if errorlevel 1 goto pip_fail

:run
cd /d "%~dp0代码"
python server.py --open
set "EXITCODE=%errorlevel%"
if not "%EXITCODE%"=="0" goto failed
exit /b 0

:missing_code
echo 找不到 代码\server.py。
echo 请保持目录结构：代码 / 输入 / 输出。
goto fail_pause

:missing_python
echo 没有找到 Python。
echo 请安装 Python 3.10+，安装时勾选 Add Python to PATH。
echo https://www.python.org/downloads/
goto fail_pause

:pip_fail
echo 依赖安装失败，请检查网络或代理后重试。
goto fail_pause

:failed
echo.
echo 服务没有正常启动（退出码 %EXITCODE%），请查看上面的报错，或 输出\logs\app.log。

:fail_pause
echo.
pause
exit /b 1

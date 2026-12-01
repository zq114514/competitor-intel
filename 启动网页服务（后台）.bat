@echo off
chcp 65001 >nul
cd /d "%~dp0"
REM 后台启动竞品技术情报站：pythonw 无控制台窗口，已在运行时静默退出
start "" pythonw.exe serve.py
timeout /t 2 /nobreak >nul
start "" http://localhost:8765
exit

#!/usr/bin/env python3
"""
PPT 倒计时工具 - 构建脚本
将 Python 脚本打包为独立的可执行文件，无需安装 Python 即可运行。

用法：
    python build.py           # 打包当前平台
    python build.py --clean   # 清理后重新打包
"""

import sys
import os
import shutil
import subprocess
import platform

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(PROJECT_ROOT, 'dist')
BUILD_DIR = os.path.join(PROJECT_ROOT, 'build_output')
IS_MAC = sys.platform == 'darwin'
IS_WIN = sys.platform == 'win32'


def ensure_pyinstaller():
    """确保 PyInstaller 已安装"""
    try:
        import PyInstaller
        print(f'[OK] PyInstaller {PyInstaller.__version__} 已就绪')
    except ImportError:
        print('[安装] 正在安装 PyInstaller...')
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])
        print('[OK] PyInstaller 安装完成')


def clean():
    """清理旧的构建产物"""
    dirs_to_clean = [DIST_DIR, BUILD_DIR]
    for d in dirs_to_clean:
        if os.path.exists(d):
            print(f'[清理] 删除 {d}')
            shutil.rmtree(d)

    spec_files = ['pptcount-server.spec', 'pptcount-overlay.spec']
    for f in spec_files:
        path = os.path.join(PROJECT_ROOT, f)
        if os.path.exists(path):
            os.remove(path)
            print(f'[清理] 删除 {f}')


def build_server():
    """打包后端服务（server.py + public/ HTML 文件）"""
    print()
    print('=' * 52)
    print('  构建: pptcount-server (后端服务 + 网页)')
    print('=' * 52)

    server_py = os.path.join(PROJECT_ROOT, 'server.py')
    public_dir = os.path.join(PROJECT_ROOT, 'public')

    # PyInstaller 数据文件格式：source:dest
    sep = ';' if IS_WIN else ':'
    add_data = f'{public_dir}{sep}public'

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onefile',
        '--name', 'pptcount-server',
        f'--add-data={add_data}',
        '--distpath', DIST_DIR,
        '--workpath', BUILD_DIR,
        '--specpath', BUILD_DIR,
        '--clean',
        '--noconfirm',
        server_py,
    ]

    print(f'  {" ".join(cmd)}')
    print()

    result = subprocess.run(cmd, cwd=PROJECT_ROOT)
    if result.returncode != 0:
        print('[失败] 后端服务打包失败')
        return False

    print('[OK] pptcount-server 构建成功')
    return True


def build_overlay_win():
    """Windows: 打包 tkinter 悬浮窗"""
    print()
    print('=' * 52)
    print('  构建: pptcount-overlay (倒计时悬浮窗口)')
    print('=' * 52)

    overlay_py = os.path.join(PROJECT_ROOT, 'countdown_overlay_win.py')

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onefile',
        '--windowed',          # 不显示控制台窗口
        '--name', 'pptcount-overlay',
        '--distpath', DIST_DIR,
        '--workpath', BUILD_DIR,
        '--specpath', BUILD_DIR,
        '--clean',
        '--noconfirm',
        overlay_py,
    ]

    print(f'  {" ".join(cmd)}')
    print()

    result = subprocess.run(cmd, cwd=PROJECT_ROOT)
    if result.returncode != 0:
        print('[失败] 悬浮窗打包失败')
        return False

    print('[OK] pptcount-overlay 构建成功')
    return True


def build_overlay_mac():
    """macOS: 编译 Swift 原生悬浮窗"""
    print()
    print('=' * 52)
    print('  构建: CountdownOverlay (原生悬浮窗口)')
    print('=' * 52)

    swift_file = os.path.join(PROJECT_ROOT, 'CountdownOverlay.swift')
    output = os.path.join(DIST_DIR, 'CountdownOverlay')

    if not os.path.exists(swift_file):
        print('[跳过] 未找到 CountdownOverlay.swift')
        return True

    cmd = [
        'swiftc', '-o', output,
        '-framework', 'Cocoa',
        '-framework', 'Foundation',
        '-framework', 'AudioToolbox',
        swift_file,
    ]

    print(f'  {" ".join(cmd)}')
    print()

    result = subprocess.run(cmd, cwd=PROJECT_ROOT)
    if result.returncode != 0:
        print('[警告] Swift 编译失败，请确保已安装 Xcode Command Line Tools')
        print('       运行: xcode-select --install')
        return False

    # 测试运行权限
    os.chmod(output, 0o755)
    print('[OK] CountdownOverlay 构建成功')
    return True


def create_launcher_mac():
    """macOS: 创建启动脚本"""
    print()
    print('=' * 52)
    print('  创建: macOS 启动脚本')
    print('=' * 52)

    launcher = os.path.join(DIST_DIR, 'start.command')

    content = '''#!/bin/bash
cd "$(dirname "$0")"

echo "========================================"
echo "  PPT 倒计时工具 (免 Python 版)"
echo "========================================"
echo ""

# 先杀掉旧进程
OLD_PIDS=$(lsof -ti:3456 2>/dev/null)
if [ -n "$OLD_PIDS" ]; then
    echo "正在清理旧进程..."
    kill $OLD_PIDS 2>/dev/null
    sleep 1
fi

# 启动后端服务
echo "正在启动后端服务..."
./pptcount-server &
SERVER_PID=$!
sleep 2

# 验证服务
if ! kill -0 $SERVER_PID 2>/dev/null; then
    echo "[错误] 后端服务启动失败！"
    read -p "按回车键退出..."
    exit 1
fi

# 获取 IP
LOCAL_IP=$(ifconfig | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}' | head -1)
if [ -z "$LOCAL_IP" ]; then
    LOCAL_IP="127.0.0.1"
fi

# 打开浏览器
echo "正在打开控制面板..."
open http://localhost:3456/control

# 启动悬浮窗口
if [ -f "./CountdownOverlay" ]; then
    echo "正在启动悬浮窗口..."
    ./CountdownOverlay &
    OVERLAY_PID=$!
fi

echo ""
echo "========================================"
echo "  倒计时工具已就绪！"
echo "========================================"
echo "  控制面板:   http://localhost:3456/control"
echo "  远程控制:   http://${LOCAL_IP}:3456/control"
echo "========================================"
echo "  按 Ctrl+C 停止所有服务"
echo ""

trap "echo ''; echo '正在停止服务...'; kill $SERVER_PID ${OVERLAY_PID:-} 2>/dev/null; echo '服务已停止。'" EXIT

# 等待任意子进程退出
wait -n $SERVER_PID 2>/dev/null
echo ""
echo "服务意外退出"
read -p "按回车键关闭..."
'''

    with open(launcher, 'w') as f:
        f.write(content)
    os.chmod(launcher, 0o755)
    print(f'[OK] 启动脚本: {launcher}')
    return True


def create_launcher_win():
    """Windows: 创建启动脚本"""
    print()
    print('=' * 52)
    print('  创建: Windows 启动脚本')
    print('=' * 52)

    launcher = os.path.join(DIST_DIR, 'start.bat')

    content = r'''@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ========================================
echo   PPT Countdown Tool (No Python needed)
echo ========================================
echo.

echo [Start] Launching backend server...
start /B "" "%~dp0pptcount-server.exe"

echo [Wait] Waiting for server to be ready...
set "SERVER_OK=false"
for /L %%i in (1,1,5) do (
    timeout /t 2 /nobreak >nul
    powershell -NoProfile -Command "try {$r=Invoke-WebRequest -Uri 'http://localhost:3456/api/state' -TimeoutSec 3; exit 0} catch {exit 1}" >nul 2>&1
    if !errorlevel! equ 0 (
        set "SERVER_OK=true"
        goto :server_ready
    )
    echo   Retry %%i/5 ...
)
:server_ready

if "!SERVER_OK!"=="false" (
    echo [Error] Backend server failed to start.
    echo.
    pause
    exit /b 1
)

echo [OK] Backend server is running.
echo.

rem Get local IP via PowerShell (always available on Windows)
set "LOCAL_IP=127.0.0.1"
for /f "delims=" %%a in ('powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -ne '127.0.0.1'}).IPAddress | Select-Object -First 1" 2^>nul') do set "LOCAL_IP=%%a"
if "!LOCAL_IP!"=="" set "LOCAL_IP=127.0.0.1"

echo [Open] Opening control panel...
start http://localhost:3456/control

echo [Start] Launching countdown overlay...
if exist "%~dp0pptcount-overlay.exe" (
    start "" "%~dp0pptcount-overlay.exe"
) else (
    echo [Skip] pptcount-overlay.exe not found.
)

echo.
echo ========================================
echo   Countdown Tool is Ready!
echo ========================================
echo.
echo   Control:  http://localhost:3456/control
echo   Remote:   http://!LOCAL_IP!:3456/control
echo.
echo ========================================
echo   Press any key to stop all services...
echo ========================================
pause >nul

echo.
echo Stopping services...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R ":3456[ ]" ^| findstr "LISTENING" 2^>nul') do (
    taskkill /f /pid %%a >nul 2>&1
)
echo Services stopped.
echo.
pause
'''

    with open(launcher, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'[OK] 启动脚本: {launcher}')
    return True


def main():
    clean_arg = '--clean' in sys.argv

    print()
    print('=' * 52)
    print('  PPT 倒计时工具 - 构建系统')
    print('=' * 52)
    print(f'  系统: {platform.system()} {platform.release()}')
    print(f'  Python: {sys.version.split()[0]}')
    print()

    if clean_arg:
        clean()

    # 确保 PyInstaller 可用
    ensure_pyinstaller()

    # 创建输出目录
    os.makedirs(DIST_DIR, exist_ok=True)

    # 构建服务端
    if not build_server():
        print()
        print('[失败] 构建中止')
        sys.exit(1)

    # 构建平台特定的悬浮窗
    if IS_MAC:
        build_overlay_mac()
        create_launcher_mac()
    elif IS_WIN:
        if not build_overlay_win():
            print('[警告] 悬浮窗构建失败，但后端可单独使用')
        create_launcher_win()
    else:
        print(f'[跳过] 不支持的平台: {sys.platform}，仅构建服务端')
        print('       可在浏览器中直接使用控制面板')

    # 显示结果
    print()
    print('=' * 52)
    print('  构建完成！')
    print('=' * 52)
    print()
    print(f'  输出目录: {DIST_DIR}')
    print()

    if IS_MAC:
        print('  使用方法:')
        print(f'    1. 双击 {DIST_DIR}/start.command')
        print(f'    2. 或将 dist/ 文件夹复制到其他 Mac 上使用')
        print()
        files = ['pptcount-server', 'CountdownOverlay', 'start.command']
    elif IS_WIN:
        print('  使用方法:')
        print(f'    1. 双击 {DIST_DIR}/start.bat')
        print(f'    2. 或将 dist/ 文件夹复制到其他 Windows 电脑上使用')
        print()
        files = ['pptcount-server.exe', 'pptcount-overlay.exe', 'start.bat']
    else:
        files = ['pptcount-server', 'pptcount-server.exe']

    for f in files:
        path = os.path.join(DIST_DIR, f)
        if os.path.exists(path):
            size_mb = os.path.getsize(path) / (1024 * 1024)
            print(f'    [OK] {f} ({size_mb:.1f} MB)')

    print()
    print('  提示: dist/ 文件夹中的文件可以独立运行，不需要 Python 环境')
    print()


if __name__ == '__main__':
    main()

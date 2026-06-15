#!/bin/bash
# PPT 倒计时工具启动脚本 (macOS)
# 双击此文件启动
# 优先使用 dist/ 中的独立可执行文件（无需 Python），否则回退到源码运行

cd "$(dirname "$0")"

echo "========================================"
echo "  PPT 倒计时工具"
echo "========================================"
echo ""

# =============================================
# 检查是否有构建好的可执行文件
# =============================================
USE_BUILT=false
if [ -f "dist/pptcount-server" ]; then
    USE_BUILT=true
    echo "[信息] 检测到独立可执行文件，无需 Python 环境"
else
    if command -v python3 &> /dev/null; then
        echo "Python $(python3 --version)"
    else
        echo "[错误] 未检测到 Python3，且未找到 dist/pptcount-server"
        echo ""
        echo "  请先运行一次构建: python3 build.py"
        echo "  或者安装 Python3 后直接运行源码"
        echo ""
        read -p "按回车键退出..."
        exit 1
    fi
fi
echo ""

# =============================================
# 清理旧进程
# =============================================
echo "检查并清理旧进程..."
OLD_PIDS=$(lsof -ti:3456 2>/dev/null)
if [ -n "$OLD_PIDS" ]; then
    echo "  发现旧进程: $OLD_PIDS，正在终止..."
    kill $OLD_PIDS 2>/dev/null
    sleep 2
    while lsof -ti:3456 >/dev/null 2>&1; do
        echo "  等待端口释放..."
        kill -9 $(lsof -ti:3456) 2>/dev/null
        sleep 1
    done
    echo "  旧进程已清理"
fi

# =============================================
# 启动后端服务
# =============================================
echo "正在启动后端服务..."

MAX_RETRIES=3
RETRY_DELAY=2
started=false

for i in $(seq 1 $MAX_RETRIES); do
    if [ "$USE_BUILT" = true ]; then
        ./dist/pptcount-server &
    else
        python3 server.py &
    fi
    SERVER_PID=$!
    sleep 2

    if ! kill -0 $SERVER_PID 2>/dev/null; then
        echo "  第 $i 次尝试: 进程启动失败"
        if [ $i -lt $MAX_RETRIES ]; then
            echo "  等待 ${RETRY_DELAY}s 后重试..."
            sleep $RETRY_DELAY
        fi
        continue
    fi

    if lsof -ti:3456 >/dev/null 2>&1; then
        echo "  服务启动成功"
        started=true
        break
    else
        echo "  第 $i 次尝试: 端口未监听"
        kill $SERVER_PID 2>/dev/null
        if [ $i -lt $MAX_RETRIES ]; then
            echo "  等待 ${RETRY_DELAY}s 后重试..."
            sleep $RETRY_DELAY
        fi
    fi
done

if [ "$started" = false ]; then
    echo ""
    echo "[错误] 后端服务启动失败！(尝试了 $MAX_RETRIES 次)"
    echo "  请检查端口 3456 是否被占用: lsof -i:3456"
    read -p "按回车键退出..."
    exit 1
fi

# =============================================
# 启动悬浮窗口
# =============================================
echo ""
echo "正在启动倒计时悬浮窗口..."

OVERLAY_PID=""

if [ "$USE_BUILT" = true ] && [ -f "dist/CountdownOverlay" ]; then
    # 使用预编译的 Swift 二进制
    echo "  使用预编译版本"
    ./dist/CountdownOverlay &
    OVERLAY_PID=$!
elif command -v swiftc &> /dev/null && [ -f "CountdownOverlay.swift" ]; then
    # 现场编译 Swift
    echo "  正在编译..."
    BUILD_DIR="/tmp/ppt_countdown_build"
    mkdir -p "$BUILD_DIR"
    swiftc -o "$BUILD_DIR/CountdownOverlay" \
        -framework Cocoa \
        -framework Foundation \
        -framework AudioToolbox \
        CountdownOverlay.swift

    if [ $? -ne 0 ]; then
        echo "[警告] 编译失败，请运行 xcode-select --install"
    else
        echo "  编译成功"
        "$BUILD_DIR/CountdownOverlay" &
        OVERLAY_PID=$!
    fi
elif [ "$USE_BUILT" = true ]; then
    echo "[提示] 未找到悬浮窗口文件，跳过"
fi

# =============================================
# 显示信息
# =============================================
LOCAL_IP=$(ifconfig | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}' | head -1)
[ -z "$LOCAL_IP" ] && LOCAL_IP="127.0.0.1"

echo ""
echo "========================================"
echo "  倒计时工具已就绪"
echo "========================================"
echo "  倒计时窗口: 屏幕右上角（覆盖全屏PPT）"
[ "$USE_BUILT" = true ] && echo "  运行模式:   独立可执行文件（无需 Python）"
echo "  控制面板:   http://localhost:3456/control"
echo "  远程控制:   http://${LOCAL_IP}:3456/control"
echo "========================================"
echo "  提示："
echo "  - 窗口始终在最前，PPT全屏时也能看到"
echo "  - 拖动窗口可以移动位置"
echo "  - 关闭此终端即停止所有服务"
echo "========================================"
echo ""
echo "按 Ctrl+C 停止所有服务"

# =============================================
# 等待退出
# =============================================
trap "echo ''; echo '正在停止服务...'; kill $SERVER_PID $OVERLAY_PID 2>/dev/null; echo '服务已停止。'" EXIT

wait -n $SERVER_PID $OVERLAY_PID 2>/dev/null
EXIT_CODE=$?
echo ""
echo "某个服务意外退出（退出码: $EXIT_CODE）"
echo "  请检查终端输出排查问题"
read -p "按回车键关闭..."

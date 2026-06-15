#!/usr/bin/env python3
"""
PPT 倒计时工具 - 后端服务
提供 HTTP API 和 Web 控制面板
macOS / Windows 通用
"""
import http.server
import socketserver
import threading
import json
import time
import socket
import os
import sys
import webbrowser

PORT = 3456


def get_base_dir():
    """获取资源根目录，兼容 PyInstaller 打包和源码运行"""
    if getattr(sys, 'frozen', False):
        # 运行在 PyInstaller 打包后的可执行文件中
        return sys._MEIPASS
    else:
        return os.path.dirname(os.path.abspath(__file__))


def get_resource_path(relative_path):
    """获取资源文件绝对路径"""
    return os.path.join(get_base_dir(), relative_path)

# ============================================================
# 倒计时状态（服务端）
# ============================================================
timer_state = {
    'minutes': 15,
    'seconds': 0,
    'remaining': 15 * 60,
    'running': False,
    'paused': False,
    'warningTime': 5 * 60,
    'title': '演讲倒计时',
    'soundEnabled': True,
    'startTime': None,
    'pausedRemaining': None,
    'pausedAt': None,
}


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return '127.0.0.1'


# ============================================================
# HTTP API 服务器
# ============================================================
class APIHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/api/state':
            self.send_json_response(self.get_state())
        elif self.path == '/countdown' or self.path == '/countdown.html':
            self.serve_static('countdown.html', 'text/html')
        elif self.path == '/control' or self.path == '/control.html':
            self.serve_static('control.html', 'text/html')
        elif self.path == '/':
            self.send_response(302)
            self.send_header('Location', '/control')
            self.end_headers()
        else:
            self.send_error(404)

    def do_POST(self):
        content_len = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_len)
        try:
            data = json.loads(body)
        except:
            data = {}

        if self.path == '/api/set-time':
            timer_state['minutes'] = data.get('minutes', 15)
            timer_state['seconds'] = data.get('seconds', 0)
            timer_state['remaining'] = timer_state['minutes'] * 60 + timer_state['seconds']
            timer_state['pausedRemaining'] = timer_state['remaining']
            timer_state['running'] = False
            timer_state['paused'] = False
            timer_state['startTime'] = None
        elif self.path == '/api/start':
            if not timer_state['running']:
                timer_state['remaining'] = timer_state['minutes'] * 60 + timer_state['seconds']
                timer_state['pausedRemaining'] = timer_state['remaining']
                timer_state['startTime'] = time.time() * 1000
                timer_state['running'] = True
                timer_state['paused'] = False
        elif self.path == '/api/pause':
            if timer_state['running'] and not timer_state['paused']:
                elapsed = (time.time() * 1000 - timer_state['startTime']) / 1000
                timer_state['pausedRemaining'] = max(0, timer_state['pausedRemaining'] - elapsed)
                timer_state['paused'] = True
                timer_state['remaining'] = timer_state['pausedRemaining']
        elif self.path == '/api/resume':
            if timer_state['running'] and timer_state['paused']:
                timer_state['startTime'] = time.time() * 1000
                timer_state['paused'] = False
        elif self.path == '/api/reset':
            timer_state['running'] = False
            timer_state['paused'] = False
            timer_state['remaining'] = timer_state['minutes'] * 60 + timer_state['seconds']
            timer_state['pausedRemaining'] = timer_state['remaining']
            timer_state['startTime'] = None
        elif self.path == '/api/warning-time':
            timer_state['warningTime'] = data.get('warningMinutes', 5) * 60
        elif self.path == '/api/title':
            timer_state['title'] = data.get('title', '演讲倒计时')
        elif self.path == '/api/fast-forward':
            delta = 60
            if timer_state['running'] and not timer_state['paused']:
                elapsed = (time.time() * 1000 - timer_state['startTime']) / 1000
                timer_state['pausedRemaining'] = max(0, timer_state['pausedRemaining'] - elapsed + delta)
                timer_state['startTime'] = time.time() * 1000
            elif timer_state['paused']:
                timer_state['pausedRemaining'] = max(0, timer_state['pausedRemaining'] + delta)
            timer_state['remaining'] = timer_state['pausedRemaining']
        elif self.path == '/api/fast-backward':
            delta = -60
            if timer_state['running'] and not timer_state['paused']:
                elapsed = (time.time() * 1000 - timer_state['startTime']) / 1000
                timer_state['pausedRemaining'] = max(0, timer_state['pausedRemaining'] - elapsed + delta)
                timer_state['startTime'] = time.time() * 1000
            elif timer_state['paused']:
                timer_state['pausedRemaining'] = max(0, timer_state['pausedRemaining'] + delta)
            timer_state['remaining'] = timer_state['pausedRemaining']
        elif self.path == '/api/sound':
            timer_state['soundEnabled'] = data.get('enabled', True)

        self.send_json_response({'success': True, 'state': self.get_state()})

    def get_state(self):
        state = dict(timer_state)
        state['localIP'] = get_local_ip()
        if state['running'] and not state['paused'] and state['startTime']:
            elapsed = (time.time() * 1000 - state['startTime']) / 1000
            state['remaining'] = state['pausedRemaining'] - elapsed
            # remaining 可为负数，表示超时秒数
            # 正确处理负数：用 math.floor 除法 + 修正取余
            rem = state['remaining']
            if rem >= 0:
                state['minutes'] = int(rem / 60)
                state['seconds'] = int(rem % 60)
            else:
                # 负数：-65 秒 → -2 分 55 秒，需显示为 -1 分 05 秒（或 超时 1:05）
                # 这里 minutes 存负数，seconds 存正数
                state['minutes'] = int(rem // 60)  # Python // 向下取整，-65//60 = -2
                state['seconds'] = int(rem % 60)   # -65 % 60 = 55（正数）
                # 修正：让 seconds 为正数，minutes 相应调整
                # -65 → minutes=-1, seconds=5  (超时 1:05)
                if state['seconds'] != 0:
                    state['minutes'] = state['minutes'] + 1
                    state['seconds'] = 60 - state['seconds']
        if not state['running']:
            state['remaining'] = state['minutes'] * 60 + state['seconds']
        return state

    def send_json_response(self, data):
        body = json.dumps(data).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def serve_static(self, filename, content_type):
        filepath = get_resource_path(os.path.join('public', filename))
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', content_type + '; charset=utf-8')
            self.send_header('Content-Length', len(content))
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_error(404)

    def log_message(self, format, *args):
        pass


def start_server():
    server = socketserver.TCPServer(('0.0.0.0', PORT), APIHandler)
    # 允许端口重用，避免 TIME_WAIT 导致的 "Address already in use" 错误
    server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


# ============================================================
# 主程序
# ============================================================
def main():
    server = start_server()
    local_ip = get_local_ip()

    print('=' * 44)
    print('  PPT 倒计时工具 - 后端服务')
    print('=' * 44)
    print(f'  本地访问:    http://localhost:{PORT}')
    print(f'  局域网访问:  http://{local_ip}:{PORT}')
    print(f'  控制面板:    http://localhost:{PORT}/control')
    print(f'  远程控制:    http://{local_ip}:{PORT}/control')
    print('=' * 44)

    # 打开浏览器控制面板
    webbrowser.open(f'http://localhost:{PORT}/control')

    print('  后端服务运行中... 按 Ctrl+C 停止')
    print('=' * 44)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        print('\n倒计时工具已关闭。')


if __name__ == '__main__':
    main()

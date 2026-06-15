#!/usr/bin/env python3
"""
Windows 倒计时悬浮窗口
使用 tkinter 创建始终置顶的原生窗口
"""
import tkinter as tk
import urllib.request
import json
import threading
import time
import platform
import sys
import winsound


class CountdownOverlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PPT倒计时")
        self.root.overrideredirect(True)  # 无边框

        # 窗口大小
        self.win_w = 210
        self.win_h = 140

        # 定位到屏幕右上角
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = screen_w - self.win_w - 20
        y = 20
        self.root.geometry(f"{self.win_w}x{self.win_h}+{x}+{y}")

        # 始终置顶
        self.root.attributes('-topmost', True)
        self.root.attributes('-alpha', 1.0)

        # 暗色背景
        self.bg_color = "#1e1e1e"

        # 主画布
        self.canvas = tk.Canvas(
            self.root,
            width=self.win_w,
            height=self.win_h,
            bg=self.bg_color,
            highlightthickness=0
        )
        self.canvas.pack()

        # 圆角矩形背景
        self.bg_rect = None
        self._draw_rounded_bg(self.bg_color)

        # 标题文字
        self.title_text = self.canvas.create_text(
            self.win_w // 2, 28,
            text="演讲倒计时",
            fill="#969696",
            font=("Microsoft YaHei UI", 9)
        )

        # 时间文字
        self.time_text = self.canvas.create_text(
            self.win_w // 2, 78,
            text="15:00",
            fill="#ffffff",
            font=("Consolas", 42)
        )

        # 状态文字
        self.status_text = self.canvas.create_text(
            self.win_w // 2, 118,
            text="就绪",
            fill="#787878",
            font=("Microsoft YaHei UI", 8)
        )

        # 拖拽支持
        self.canvas.bind("<Button-1>", self.start_drag)
        self.canvas.bind("<B1-Motion>", self.do_drag)
        self.canvas.bind("<Button-3>", lambda e: self.root.destroy())

        # 状态
        self.state = {}
        self.warning_time = 300
        self.sound_enabled = True
        self.warning_played = False
        self.urgent_played = False
        self.time_end_played = False

        # 启动轮询
        self.polling = True
        self.poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.poll_thread.start()

        self.root.after(100, self._keep_on_top)

    def _draw_rounded_bg(self, color):
        """绘制圆角矩形背景"""
        if self.bg_rect:
            self.canvas.delete(self.bg_rect)
        r = 16
        w = self.win_w - 16
        h = self.win_h - 16
        x0, y0 = 8, 8
        x1, y1 = x0 + w, y0 + h

        # 用多边形近似圆角矩形
        pts = [
            x0 + r, y0,
            x1 - r, y0,
            x1, y0,
            x1, y0 + r,
            x1, y1 - r,
            x1, y1,
            x1 - r, y1,
            x0 + r, y1,
            x0, y1,
            x0, y1 - r,
            x0, y0 + r,
            x0, y0,
        ]

        # 简单矩形（tkinter 不支持圆角，用多层实现近似效果）
        self.bg_rect = self.canvas.create_rectangle(
            x0, y0, x1, y1,
            fill=color,
            outline="",
        )

    def start_drag(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def do_drag(self, event):
        x = self.root.winfo_x() + event.x - self._drag_x
        y = self.root.winfo_y() + event.y - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def _keep_on_top(self):
        """定时确保窗口在最前"""
        if self.polling:
            try:
                self.root.lift()
                self.root.attributes('-topmost', True)
            except:
                pass
            self.root.after(2000, self._keep_on_top)

    def _poll_loop(self):
        """后台线程：轮询服务器状态"""
        while self.polling:
            try:
                req = urllib.request.Request(
                    "http://localhost:3456/api/state",
                    headers={"User-Agent": "CountdownOverlay/1.0"}
                )
                with urllib.request.urlopen(req, timeout=1) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self.state = data
                self.warning_time = data.get("warningTime", 300)
                self.sound_enabled = data.get("soundEnabled", True)
                self.root.after(0, self._update_display)
            except:
                pass
            time.sleep(0.5)

    def _update_display(self):
        """主线程：更新界面"""
        try:
            remaining = self.state.get("remaining", 900)
            running = self.state.get("running", False)
            paused = self.state.get("paused", False)
            title = self.state.get("title", "演讲倒计时")

            # 标题
            self.canvas.itemconfig(self.title_text, text=title)

            is_overtime = remaining < 0 and running

            if remaining <= 0 and running:
                # 时间到或超时
                abs_rem = abs(remaining)
                om = int(abs_rem) // 60
                os = int(abs_rem) % 60
                if remaining == 0:
                    self.canvas.itemconfig(self.time_text, text="时间到", fill="#ff453a",
                                           font=("Microsoft YaHei UI", 20, "bold"))
                    self.canvas.itemconfig(self.status_text, text="请结束演讲", fill="#ff453a")
                else:
                    self.canvas.itemconfig(self.time_text, text=f"超时 {om:02d}:{os:02d}",
                                           fill="#ff453a", font=("Consolas", 32))
                    self.canvas.itemconfig(self.status_text, text="已超时", fill="#ff453a")
                bg = "#3c0000"
            else:
                # 正常倒计时
                if is_overtime:
                    # 理论上不会到这里，remaining < 0 时 is_overtime=True
                    abs_rem = abs(remaining)
                    om = int(abs_rem) // 60
                    os = int(abs_rem) % 60
                    self.canvas.itemconfig(self.time_text, text=f"超时 {om:02d}:{os:02d}",
                                           fill="#ff453a", font=("Consolas", 32))
                    bg = "#3c0000"
                else:
                    mins = int(remaining) // 60
                    secs = int(remaining) % 60
                    self.canvas.itemconfig(self.time_text, text=f"{mins:02d}:{secs:02d}",
                                           font=("Consolas", 42))

                    if running and int(remaining) <= 60:
                        self.canvas.itemconfig(self.time_text, fill="#ff453a")
                        bg = "#320000"
                    elif running and int(remaining) <= self.warning_time:
                        self.canvas.itemconfig(self.time_text, fill="#ff9f0a")
                        bg = "#322600"
                    else:
                        self.canvas.itemconfig(self.time_text, fill="#ffffff")
                        bg = "#1e1e1e"

                    if paused:
                        self.canvas.itemconfig(self.status_text, text="已暂停", fill="#ff9f0a")
                    elif running:
                        self.canvas.itemconfig(self.status_text, text="进行中", fill="#34c759")
                    else:
                        self.canvas.itemconfig(self.status_text, text="就绪", fill="#787878")

            # 更新背景色
            self.canvas.itemconfig(self.bg_rect, fill=bg)

            # 声音提醒
            self._check_sound(remaining, running, paused)

        except Exception:
            pass

    def _check_sound(self, remaining, running, paused):
        """检查是否需要播放声音"""
        if not self.sound_enabled or not running or paused:
            self.warning_played = False
            self.urgent_played = False
            self.time_end_played = False
            return

        # 使用 math.floor 处理负数，避免 int(-0.5)=0 的问题
        import math
        rem = int(math.floor(remaining))

        if rem <= 0 and not self.time_end_played:
            self._play_beep(3, 150)
            self.time_end_played = True
            self.urgent_played = True
            self.warning_played = True
        elif rem <= 60 and rem > 0 and not self.urgent_played:
            self._play_beep(3, 150)
            self.urgent_played = True
            self.warning_played = True
        elif rem <= self.warning_time and rem > 60 and not self.warning_played:
            self._play_beep(2, 200)
            self.warning_played = True

        if rem > self.warning_time and self.warning_played:
            self.warning_played = False
            self.urgent_played = False
            self.time_end_played = False

    def _play_beep(self, count, interval_ms):
        """播放系统提示音"""
        def do_beep():
            for i in range(count):
                try:
                    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                except:
                    winsound.Beep(1000, 150)
                if i < count - 1:
                    time.sleep(interval_ms / 1000.0)

        threading.Thread(target=do_beep, daemon=True).start()

    def run(self):
        self.root.mainloop()


def main():
    app = CountdownOverlay()
    app.run()


if __name__ == "__main__":
    main()

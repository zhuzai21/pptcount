# PPT 演讲倒计时工具 — 提示词

请创建一个跨平台（macOS/Windows）PPT 演讲倒计时工具，无第三方依赖，仅用标准库和系统原生 API。

## 架构

Python HTTP 后端（端口 3456）+ Web 控制面板 + 原生悬浮窗口（始终置顶覆盖全屏 PPT）

## 一、后端 server.py

Python 标准库实现，全局状态：

```python
timer_state = {
    'minutes': 15, 'seconds': 0, 'remaining': 900,
    'running': False, 'paused': False, 'warningTime': 300,
    'title': '演讲倒计时', 'soundEnabled': True,
    'startTime': None, 'pausedRemaining': None, 'pausedAt': None,
}
```

**API：**

| 路径 | 功能 |
|------|------|
| GET `/api/state` | 返回状态。running 时用 `startTime` 和 `pausedRemaining` 实时计算 remaining，**remaining 可为负数表示超时秒数** |
| POST `/api/set-time` | 设置 `{minutes, seconds}`，重置并停止 |
| POST `/api/start` | 开始，记录 `startTime = time.time()*1000` |
| POST `/api/pause` | 暂停，计算已流逝时间保存 `pausedRemaining` |
| POST `/api/resume` | 恢复，重置 `startTime` |
| POST `/api/reset` | 重置为初始时间 |
| POST `/api/warning-time` | 设置警告阈值 `{warningMinutes}` |
| POST `/api/title` | 设置标题 |
| POST `/api/fast-forward` / `/api/fast-backward` | +/-60 秒。运行中时：`pausedRemaining - elapsed + delta`，重置 startTime；暂停时：`pausedRemaining + delta` |
| POST `/api/sound` | 声音开关 `{enabled}` |

**get_state() 负数处理：** remaining < 0 时，minutes 和 seconds 要正确计算超时显示（如 -65 秒 → 显示 超时 01:05）。用 `//` 向下取整除法 + `%` 修正秒数。

静态文件：`/`→302 到 `/control`，`/control`→`public/control.html`，`/countdown`→`public/countdown.html`。CORS 头 `*`。

主函数：TCPServer 监听 `0.0.0.0:3456`，daemon 线程运行，获取本机 IP 并打印，`webbrowser.open` 打开控制面板，Ctrl+C 退出。

## 二、控制面板 public/control.html

单文件，Apple 设计风格，支持深色/浅色模式自动切换。

**卡片布局：**

1. **状态**：状态圆点（绿/黄闪烁/灰）+ 文字 + 实时 `MM:SS`
2. **时间设置**：预设按钮（**5/10/15/20/25/30/45/60 分钟**）+ 自定义输入（分:秒）。**自定义时间不会被轮询自动还原**，始终更新输入框值。判断当前时间是否匹配预设来决定高亮。
3. **控制**：开始/暂停（根据状态切换颜色和文案）+ 快进 + 快退 + 重置
4. **标题**：输入框 + 设置按钮，max 20 字
5. **警告阈值**：1/3/5/10 分钟按钮
6. **声音**：标题 + Toggle Switch（48×28px，绿色）

**JS 关键逻辑：**
- 每 1 秒 fetch 状态更新 UI
- **标题输入保护**：`updateUI` 中 `if (document.activeElement !== titleInput)` 才更新值
- **自定义时间保护**：始终更新 `customMin`/`customSec` 输入框，不因运行状态而停止更新
- **预设高亮**：用 `presetMins.includes(state.minutes) && state.seconds === 0` 判断是否匹配预设
- **超时显示**：`remaining < 0` 时显示「超时 MM:SS」，红色
- **Web Audio 音效**：`AudioContext` + `OscillatorNode` 生成 beep。警告（≤warningTime,>60s）播 2 声，紧急（≤60s 或 ≤0）播 3 声。用 `lastWarningState` 防重复
- Toggle 控制 `POST /api/sound`

## 三、展示页面 public/countdown.html

半透明深色卡片，52px 大号等宽时间。**超时后继续计时显示**，不停止。时间到显示「时间到」，超时显示「超时 MM:SS」。客户端本地计时 200ms 更新 + 1 秒同步服务器。无论是否超时，只要 running 且未 paused 就继续本地计时。

## 四、macOS 浮窗 CountdownOverlay.swift

`NSPanel`，`level = CGShieldingWindowLevel()+1`（覆盖全屏），`collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]`。200×130px 右上角，毛玻璃+半透明黑底，圆角 14px。

`Timer` 每 0.5s fetch 状态。颜色状态：正常白/深灰 → 警告黄/暗黄 → 紧急红/暗红 → **超时红/深红**（显示「超时 MM:SS」或「时间到」）。

**声音**：`AudioToolbox.AudioServicesPlaySystemSound(0x00001000)`，三阶段触发。

`NSApp.activationPolicy = .accessory`（无 Dock 图标）。

## 五、Windows 浮窗 countdown_overlay_win.py

Python tkinter，`overrideredirect(True)` 无边框，`topmost` 置顶。210×140px 右上角。Canvas 绘制。颜色状态同 Swift 版，**超时显示「超时 MM:SS」**。

拖拽：`<Button-1>` + `<B1-Motion>`。右键关闭。daemon 线程每 0.5s urllib 轮询。

**声音**：`winsound.MessageBeep(MB_ICONEXCLAMATION)`。

## 六、启动脚本

**start.command (macOS)**：检查 python3 → 启动 server.py → swiftc 编译 Swift → 启动浮窗 → 打印信息 → trap EXIT 清理 → wait

**start.bat (Windows)**：`chcp 65001` → 查找 Python（py→python→python3）→ `start /MIN` 启动 server.py → ping 等待+验证 → ipconfig 获取 IP → 打开浏览器 → `start /MIN` 启动 tkinter 浮窗 → pause → taskkill 清理

## 七、超时逻辑总结

| 阶段 | 条件 | 显示 |
|------|------|------|
| 正常倒计时 | remaining > warningTime | 白色 MM:SS |
| 警告 | warningTime ≥ remaining > 60 | 黄色 MM:SS |
| 紧急 | 60 ≥ remaining > 0 | 红色 MM:SS |
| 时间到 | remaining = 0 | 「时间到」红色 |
| 超时 | remaining < 0 | 「超时 MM:SS」红色，继续计数 |

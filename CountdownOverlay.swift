import Cocoa
import Foundation
import AudioToolbox

// MARK: - 倒计时悬浮面板
// 使用 NSPanel + 最高窗口层级，覆盖全屏 PPT

class CountdownPanel: NSPanel {
    private var titleLabel: NSTextField!
    private var timeLabel: NSTextField!
    private var statusLabel: NSTextField!
    private var backgroundView: NSView!

    private var state: [String: Any] = [:]
    private var warningTime: Int = 300
    private var timer: Timer?
    private var lastWarningState: (warning: Bool, urgent: Bool, timeEnd: Bool) = (false, false, false)
    private var soundEnabled: Bool = true

    override init(contentRect: NSRect, styleMask style: NSWindow.StyleMask, backing backingStoreType: NSWindow.BackingStoreType, defer flag: Bool) {
        super.init(contentRect: contentRect, styleMask: style, backing: backingStoreType, defer: flag)

        // 关键：设置为浮动面板，窗口层级高于全屏应用
        self.level = NSWindow.Level(Int(CGShieldingWindowLevel()) + 1)
        self.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        self.isOpaque = false
        self.backgroundColor = .clear
        self.hasShadow = true
        self.isMovableByWindowBackground = true
        self.isReleasedWhenClosed = false
        self.ignoresMouseEvents = false
        self.titlebarAppearsTransparent = true
        self.titleVisibility = .hidden
        self.standardWindowButton(.closeButton)?.isHidden = true
        self.standardWindowButton(.miniaturizeButton)?.isHidden = true
        self.standardWindowButton(.zoomButton)?.isHidden = true

        setupUI()
        startPolling()
    }

    private func setupUI() {
        // 背景毛玻璃效果
        let visualEffect = NSVisualEffectView(frame: self.contentView!.bounds)
        visualEffect.material = .hudWindow
        visualEffect.blendingMode = .behindWindow
        visualEffect.state = .active
        visualEffect.wantsLayer = true
        visualEffect.layer?.cornerRadius = 14
        visualEffect.layer?.masksToBounds = true
        visualEffect.autoresizingMask = [.width, .height]
        self.contentView?.addSubview(visualEffect)

        // 半透明深色叠加层
        backgroundView = NSView(frame: visualEffect.bounds)
        backgroundView.wantsLayer = true
        backgroundView.layer?.backgroundColor = NSColor.black.withAlphaComponent(0.55).cgColor
        backgroundView.layer?.cornerRadius = 14
        backgroundView.autoresizingMask = [.width, .height]
        visualEffect.addSubview(backgroundView)

        let containerWidth = self.contentView!.bounds.width

        // 标题
        titleLabel = NSTextField(frame: NSRect(x: 0, y: 108, width: containerWidth, height: 16))
        titleLabel.stringValue = "演讲倒计时"
        titleLabel.font = NSFont.systemFont(ofSize: 10, weight: .medium)
        titleLabel.textColor = NSColor.white.withAlphaComponent(0.6)
        titleLabel.alignment = .center
        titleLabel.isEditable = false
        titleLabel.isBordered = false
        titleLabel.backgroundColor = .clear
        backgroundView.addSubview(titleLabel)

        // 时间
        timeLabel = NSTextField(frame: NSRect(x: 0, y: 42, width: containerWidth, height: 64))
        timeLabel.stringValue = "15:00"
        timeLabel.font = NSFont.monospacedDigitSystemFont(ofSize: 48, weight: .ultraLight)
        timeLabel.textColor = NSColor.white
        timeLabel.alignment = .center
        timeLabel.isEditable = false
        timeLabel.isBordered = false
        timeLabel.backgroundColor = .clear
        backgroundView.addSubview(timeLabel)

        // 状态
        statusLabel = NSTextField(frame: NSRect(x: 0, y: 28, width: containerWidth, height: 14))
        statusLabel.stringValue = "就绪"
        statusLabel.font = NSFont.systemFont(ofSize: 9, weight: .medium)
        statusLabel.textColor = NSColor.white.withAlphaComponent(0.4)
        statusLabel.alignment = .center
        statusLabel.isEditable = false
        statusLabel.isBordered = false
        statusLabel.backgroundColor = .clear
        backgroundView.addSubview(statusLabel)
    }

    // MARK: - 轮询服务器状态
    private func startPolling() {
        fetchState()
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            self?.fetchState()
        }
    }

    private func fetchState() {
        guard let url = URL(string: "http://localhost:3456/api/state") else { return }
        let task = URLSession.shared.dataTask(with: URLRequest(url: url, timeoutInterval: 1)) { [weak self] data, _, error in
            guard let data = data, error == nil,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return }
            DispatchQueue.main.async {
                self?.state = json
                self?.warningTime = json["warningTime"] as? Int ?? 300
                self?.soundEnabled = json["soundEnabled"] as? Bool ?? true
                self?.updateDisplay()
                self?.checkSoundAlerts()
            }
        }
        task.resume()
    }

    // MARK: - 更新显示
    private func updateDisplay() {
        let remaining = state["remaining"] as? Double ?? 900
        let running = state["running"] as? Bool ?? false
        let paused = state["paused"] as? Bool ?? false
        let title = state["title"] as? String ?? "演讲倒计时"
        titleLabel.stringValue = title

        if remaining <= 0 && running {
            // 时间到或超时
            let absRem = Int(abs(remaining))
            let om = absRem / 60
            let os = absRem % 60
            if remaining == 0 {
                timeLabel.stringValue = "时间到"
                timeLabel.font = NSFont.systemFont(ofSize: 22, weight: .bold)
                statusLabel.stringValue = "请结束演讲"
            } else {
                timeLabel.stringValue = String(format: "超时 %02d:%02d", om, os)
                timeLabel.font = NSFont.monospacedDigitSystemFont(ofSize: 32, weight: .medium)
                statusLabel.stringValue = "已超时"
            }
            timeLabel.textColor = NSColor(red: 1.0, green: 0.27, blue: 0.23, alpha: 1.0)
            statusLabel.textColor = NSColor(red: 1.0, green: 0.27, blue: 0.23, alpha: 1.0)
            backgroundView.layer?.backgroundColor = NSColor(red: 0.24, green: 0.0, blue: 0.0, alpha: 0.85).cgColor
        } else {
            let mins = Int(remaining) / 60
            let secs = Int(remaining) % 60
            timeLabel.stringValue = String(format: "%02d:%02d", mins, secs)
            timeLabel.font = NSFont.monospacedDigitSystemFont(ofSize: 48, weight: .ultraLight)

            if running && Int(remaining) <= 60 {
                // 最后一分钟 - 红色
                timeLabel.textColor = NSColor(red: 1.0, green: 0.27, blue: 0.23, alpha: 1.0)
                backgroundView.layer?.backgroundColor = NSColor(red: 0.2, green: 0.0, blue: 0.0, alpha: 0.82).cgColor
            } else if running && Int(remaining) <= warningTime {
                // 警告 - 黄色
                timeLabel.textColor = NSColor(red: 1.0, green: 0.62, blue: 0.04, alpha: 1.0)
                backgroundView.layer?.backgroundColor = NSColor(red: 0.2, green: 0.15, blue: 0.0, alpha: 0.82).cgColor
            } else {
                // 正常
                timeLabel.textColor = NSColor.white
                backgroundView.layer?.backgroundColor = NSColor.black.withAlphaComponent(0.55).cgColor
            }

            if paused {
                statusLabel.stringValue = "已暂停"
                statusLabel.textColor = NSColor(red: 1.0, green: 0.62, blue: 0.04, alpha: 1.0)
            } else if running {
                statusLabel.stringValue = "进行中"
                statusLabel.textColor = NSColor(red: 0.2, green: 0.78, blue: 0.35, alpha: 1.0)
            } else {
                statusLabel.stringValue = "就绪"
                statusLabel.textColor = NSColor.white.withAlphaComponent(0.4)
            }
        }
    }

    // MARK: - 声音提醒
    private func checkSoundAlerts() {
        guard soundEnabled else {
            lastWarningState = (false, false, false)
            return
        }

        let remaining = state["remaining"] as? Double ?? 900
        let running = state["running"] as? Bool ?? false
        let paused = state["paused"] as? Bool ?? false

        guard running && !paused else {
            lastWarningState = (false, false, false)
            return
        }

        let rem = Int(remaining)

        if rem <= 0 && !lastWarningState.timeEnd {
            playBeepSound(frequency: 1000, duration: 0.08, type: "square", repeatCount: 3, interval: 0.15)
            lastWarningState = (true, true, true)
        } else if rem <= 60 && rem > 0 && !lastWarningState.urgent {
            playBeepSound(frequency: 1000, duration: 0.08, type: "square", repeatCount: 3, interval: 0.15)
            lastWarningState = (true, true, false)
        } else if rem <= warningTime && rem > 60 && !lastWarningState.warning {
            playBeepSound(frequency: 660, duration: 0.15, type: "sine", repeatCount: 2, interval: 0.18)
            lastWarningState = (true, false, false)
        }

        // 重置
        if rem > warningTime && lastWarningState.warning {
            lastWarningState = (false, false, false)
        }
    }

    private func playBeepSound(frequency: Double, duration: Double, type: String, repeatCount: Int, interval: Double) {
        // 使用 AudioServicesPlaySystemSound 播放系统音效
        // kSystemSoundID_UserPreferredAlert = 0x00001000
        let systemSoundID: SystemSoundID = 0x00001000
        AudioServicesPlaySystemSound(systemSoundID)
        if repeatCount > 1 {
            DispatchQueue.main.asyncAfter(deadline: .now() + interval) { [weak self] in
                guard self != nil else { return }
                self?.playBeepSound(frequency: frequency, duration: duration, type: type, repeatCount: repeatCount - 1, interval: interval)
            }
        }
    }
}

// MARK: - App Delegate
class AppDelegate: NSObject, NSApplicationDelegate {
    private var panel: CountdownPanel!

    func applicationDidFinishLaunching(_ notification: Notification) {
        // 获取屏幕尺寸，定位到右上角
        guard let screen = NSScreen.main else { return }
        let screenFrame = screen.visibleFrame
        let panelWidth: CGFloat = 200
        let panelHeight: CGFloat = 130
        let panelRect = NSRect(
            x: screenFrame.maxX - panelWidth - 20,
            y: screenFrame.maxY - panelHeight - 20,
            width: panelWidth,
            height: panelHeight
        )

        panel = CountdownPanel(
            contentRect: panelRect,
            styleMask: [.borderless, .nonactivatingPanel],
            backing: .buffered,
            defer: false
        )
        panel.makeKeyAndOrderFront(nil)

        // 激活应用
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }
}

// MARK: - 入口
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.accessory)  // 不显示在 Dock 中
app.run()

using System;
using System.Drawing;
using System.Net;
using System.Text.Json;
using System.Timers;
using System.Windows.Forms;

class CountdownOverlay : Form
{
    private Label titleLabel;
    private Label timeLabel;
    private Label statusLabel;
    private Panel backgroundPanel;
    private System.Timers.Timer fetchTimer;
    private JsonElement state;
    private int warningTime = 300;
    private bool soundEnabled = true;
    private bool warningPlayed = false;
    private bool urgentPlayed = false;
    private bool timeEndPlayed = false;

    public CountdownOverlay()
    {
        // 窗口设置
        this.Text = "PPT倒计时";
        this.Width = 210;
        this.Height = 140;
        this.FormBorderStyle = FormBorderStyle.None;
        this.TopMost = true;
        this.ShowInTaskbar = false;
        this.StartPosition = FormStartPosition.Manual;
        this.BackColor = Color.Black;
        this.AllowTransparency = true;

        // 定位到右上角
        var screen = Screen.PrimaryScreen.WorkingArea;
        this.Left = screen.Width - this.Width - 20;
        this.Top = 20;

        // 使窗口在所有虚拟桌面可见（Windows 10+）
        try { this.ShowInTaskbar = false; } catch { }

        SetupUI();
        StartPolling();
    }

    protected override CreateParams CreateParams
    {
        get
        {
            var cp = base.CreateParams;
            cp.ExStyle |= 0x80;  // WS_EX_TOOLWINDOW - 不在任务栏显示
            cp.ExStyle |= 0x8;   // WS_EX_TOPMOST
            return cp;
        }
    }

    private void SetupUI()
    {
        // 圆角背景
        backgroundPanel = new Panel
        {
            Bounds = new Rectangle(8, 8, this.Width - 16, this.Height - 16),
            BackColor = Color.FromArgb(200, 30, 30, 30),
        };
        this.Controls.Add(backgroundPanel);

        // 使用 region 做圆角
        var path = new System.Drawing.Drawing2D.GraphicsPath();
        int r = 14;
        path.AddArc(0, 0, r * 2, r * 2, 180, 90);
        path.AddArc(backgroundPanel.Width - r * 2, 0, r * 2, r * 2, 270, 90);
        path.AddArc(backgroundPanel.Width - r * 2, backgroundPanel.Height - r * 2, r * 2, r * 2, 0, 90);
        path.AddArc(0, backgroundPanel.Height - r * 2, r * 2, r * 2, 90, 90);
        path.CloseFigure();
        backgroundPanel.Region = new Region(path);

        int w = backgroundPanel.Width;

        // 标题
        titleLabel = new Label
        {
            Text = "演讲倒计时",
            Font = new Font("Microsoft YaHei UI", 9, FontStyle.Regular),
            ForeColor = Color.FromArgb(150, 150, 150),
            TextAlign = ContentAlignment.MiddleCenter,
            Bounds = new Rectangle(0, 10, w, 16),
            BackColor = Color.Transparent,
        };

        // 时间
        timeLabel = new Label
        {
            Text = "15:00",
            Font = new Font("Consolas", 42, FontStyle.Regular),
            ForeColor = Color.White,
            TextAlign = ContentAlignment.MiddleCenter,
            Bounds = new Rectangle(0, 26, w, 60),
            BackColor = Color.Transparent,
        };

        // 状态
        statusLabel = new Label
        {
            Text = "就绪",
            Font = new Font("Microsoft YaHei UI", 8, FontStyle.Regular),
            ForeColor = Color.FromArgb(120, 120, 120),
            TextAlign = ContentAlignment.MiddleCenter,
            Bounds = new Rectangle(0, 86, w, 14),
            BackColor = Color.Transparent,
        };

        backgroundPanel.Controls.Add(titleLabel);
        backgroundPanel.Controls.Add(timeLabel);
        backgroundPanel.Controls.Add(statusLabel);

        // 拖拽支持
        this.MouseDown += (s, e) => { if (e.Button == MouseButtons.Left) { NativeMethods.ReleaseCapture(); NativeMethods.SendMessage(this.Handle, 0xA1, 0x2, 0); } };
        backgroundPanel.MouseDown += (s, e) => { if (e.Button == MouseButtons.Left) { NativeMethods.ReleaseCapture(); NativeMethods.SendMessage(this.Handle, 0xA1, 0x2, 0); } };
        titleLabel.MouseDown += (s, e) => { if (e.Button == MouseButtons.Left) { NativeMethods.ReleaseCapture(); NativeMethods.SendMessage(this.Handle, 0xA1, 0x2, 0); } };
        timeLabel.MouseDown += (s, e) => { if (e.Button == MouseButtons.Left) { NativeMethods.ReleaseCapture(); NativeMethods.SendMessage(this.Handle, 0xA1, 0x2, 0); } };
    }

    private void StartPolling()
    {
        FetchState();
        fetchTimer = new System.Timers.Timer(500);
        fetchTimer.Elapsed += (s, e) => { try { FetchState(); } catch { } };
        fetchTimer.AutoReset = true;
        fetchTimer.Start();
    }

    private void FetchState()
    {
        try
        {
            using (var client = new WebClient())
            {
                client.Encoding = System.Text.Encoding.UTF8;
                var json = client.DownloadString("http://localhost:3456/api/state");
                using (var doc = JsonDocument.Parse(json))
                {
                    state = doc.RootElement.Clone();
                }
                warningTime = 300;
                if (state.TryGetProperty("warningTime", out var wt))
                    warningTime = wt.GetInt32();

                soundEnabled = true;
                if (state.TryGetProperty("soundEnabled", out var se))
                    soundEnabled = se.GetBoolean();

                this.BeginInvoke(new Action(UpdateDisplay));
            }
        }
        catch { }
    }

    private void UpdateDisplay()
    {
        try
        {
            double remaining = 900;
            bool running = false, paused = false;
            string title = "演讲倒计时";

            if (state.TryGetProperty("remaining", out var r)) remaining = r.GetDouble();
            if (state.TryGetProperty("running", out var rn)) running = rn.GetBoolean();
            if (state.TryGetProperty("paused", out var ps)) paused = ps.GetBoolean();
            if (state.TryGetProperty("title", out var tl)) title = tl.GetString();

            titleLabel.Text = title;

            if (remaining <= 0 && running)
            {
                // 时间到或超时
                double absRem = Math.Abs(remaining);
                int om = (int)absRem / 60;
                int os = (int)absRem % 60;
                if (remaining == 0)
                {
                    timeLabel.Text = "时间到";
                    timeLabel.Font = new Font("Microsoft YaHei UI", 20, FontStyle.Bold);
                    statusLabel.Text = "请结束演讲";
                }
                else
                {
                    timeLabel.Text = $"超时 {om:D2}:{os:D2}";
                    timeLabel.Font = new Font("Consolas", 32, FontStyle.Regular);
                    statusLabel.Text = "已超时";
                }
                timeLabel.ForeColor = Color.FromArgb(255, 69, 58);
                statusLabel.ForeColor = Color.FromArgb(255, 69, 58);
                backgroundPanel.BackColor = Color.FromArgb(220, 60, 0, 0);
            }
            else
            {
                int mins = (int)remaining / 60;
                int secs = (int)remaining % 60;
                timeLabel.Text = $"{mins:D2}:{secs:D2}";
                timeLabel.Font = new Font("Consolas", 42, FontStyle.Regular);

                if (running && (int)remaining <= 60)
                {
                    timeLabel.ForeColor = Color.FromArgb(255, 69, 58);
                    backgroundPanel.BackColor = Color.FromArgb(210, 50, 0, 0);
                }
                else if (running && (int)remaining <= warningTime)
                {
                    timeLabel.ForeColor = Color.FromArgb(255, 159, 10);
                    backgroundPanel.BackColor = Color.FromArgb(210, 50, 38, 0);
                }
                else
                {
                    timeLabel.ForeColor = Color.White;
                    backgroundPanel.BackColor = Color.FromArgb(200, 30, 30, 30);
                }

                if (paused)
                {
                    statusLabel.Text = "已暂停";
                    statusLabel.ForeColor = Color.FromArgb(255, 159, 10);
                }
                else if (running)
                {
                    statusLabel.Text = "进行中";
                    statusLabel.ForeColor = Color.FromArgb(52, 199, 89);
                }
                else
                {
                    statusLabel.Text = "就绪";
                    statusLabel.ForeColor = Color.FromArgb(120, 120, 120);
                }
            }

            // 声音提醒检查（超时/正常都触发）
            if (soundEnabled && running && !paused)
            {
                if (remaining <= 0 && !timeEndPlayed)
                {
                    PlayAlertSound(3, 150);
                    timeEndPlayed = true; urgentPlayed = true; warningPlayed = true;
                }
                else if (remaining <= 60 && remaining > 0 && !urgentPlayed)
                {
                    PlayAlertSound(3, 150);
                    urgentPlayed = true; warningPlayed = true;
                }
                else if (remaining <= warningTime && remaining > 60 && !warningPlayed)
                {
                    PlayAlertSound(2, 200);
                    warningPlayed = true;
                }

                if (remaining > warningTime && warningPlayed)
                {
                    warningPlayed = false; urgentPlayed = false; timeEndPlayed = false;
                }
            }
            else if (!running || paused)
            {
                warningPlayed = false; urgentPlayed = false; timeEndPlayed = false;
            }
        }
        catch { }
    }

    private async void PlayAlertSound(int count, int intervalMs)
    {
        for (int i = 0; i < count; i++)
        {
            System.Media.SystemSounds.Beep.Play();
            if (i < count - 1)
                await System.Threading.Tasks.Task.Delay(intervalMs);
        }
    }
}

internal static class NativeMethods
{
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern bool ReleaseCapture();
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern int SendMessage(IntPtr hWnd, int Msg, int wParam, int lParam);
}

class Program
{
    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new CountdownOverlay());
    }
}

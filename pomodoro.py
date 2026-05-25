import tkinter as tk
from tkinter import ttk


# 单位都是秒：25 分钟专注、5 分钟短休息、15 分钟长休息。
WORK_SECONDS = 25 * 60
SHORT_BREAK_SECONDS = 5 * 60
LONG_BREAK_SECONDS = 15 * 60

# 每完成 4 个番茄钟后进入一次长休息。
POMODOROS_BEFORE_LONG_BREAK = 4

# 阶段配置：键是内部状态名，值是界面显示文字和该阶段持续时间。
PHASES = {
    "work": ("专注时间", WORK_SECONDS),
    "short_break": ("短休息", SHORT_BREAK_SECONDS),
    "long_break": ("长休息", LONG_BREAK_SECONDS),
}


class PomodoroApp:
    def __init__(self, root):
        # 保存 Tk 根窗口，后续所有界面组件和定时器都基于它创建。
        self.root = root
        self.root.title("番茄钟")
        self.root.geometry("360x300")
        self.root.resizable(False, False)

        # 当前阶段，默认从专注时间开始。
        self.phase = "work"
        # 当前阶段剩余秒数。
        self.remaining_seconds = WORK_SECONDS
        # 计时器是否正在运行。
        self.is_running = False
        # 已完成的专注番茄数量，只在专注阶段结束时增加。
        self.completed_pomodoros = 0
        # root.after 返回的任务 ID，用于暂停、重置或跳过时取消下一次 tick。
        self.timer_job = None

        # StringVar 会自动驱动 Label 文本刷新，避免手动逐个配置 Label。
        self.phase_var = tk.StringVar()
        self.time_var = tk.StringVar()
        self.count_var = tk.StringVar()
        self.status_var = tk.StringVar()

        self.build_ui()
        self.update_display()

    def build_ui(self):
        self.root.configure(bg="#b71c1c")

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Red.TFrame", background="#b71c1c")
        style.configure("Title.TLabel", background="#b71c1c", foreground="#fff5f5", font=("Helvetica", 20, "bold"))
        style.configure("Timer.TLabel", background="#b71c1c", foreground="#ffffff", font=("Helvetica", 48, "bold"))
        style.configure("Info.TLabel", background="#b71c1c", foreground="#ffd7d7", font=("Helvetica", 13))
        style.configure("Status.TLabel", background="#b71c1c", foreground="#ffebee", font=("Helvetica", 12))
        style.configure("Red.TButton", background="#e53935", foreground="#ffffff", borderwidth=0, padding=(10, 6))
        style.map("Red.TButton", background=[("active", "#ff5252"), ("pressed", "#c62828")])

        # 主容器负责统一设置窗口内边距，并填满整个窗口。
        main = ttk.Frame(self.root, padding=24, style="Red.TFrame")
        main.pack(fill="both", expand=True)

        # 当前阶段标题，例如“专注时间”“短休息”“长休息”。
        phase_label = ttk.Label(main, textvariable=self.phase_var, style="Title.TLabel")
        phase_label.pack(pady=(0, 16))

        # 倒计时主显示，格式为 MM:SS。
        time_label = ttk.Label(main, textvariable=self.time_var, style="Timer.TLabel")
        time_label.pack(pady=(0, 16))

        # 显示已经完成的番茄数量。
        count_label = ttk.Label(main, textvariable=self.count_var, style="Info.TLabel")
        count_label.pack(pady=(0, 12))

        # 显示当前状态，例如“计时中”或“已暂停”。
        status_label = ttk.Label(main, textvariable=self.status_var, style="Status.TLabel")
        status_label.pack(pady=(0, 20))

        # 按钮区域使用 grid 横向排列四个操作按钮。
        buttons = ttk.Frame(main, style="Red.TFrame")
        buttons.pack()

        # 开始：如果当前没有运行，就启动倒计时。
        self.start_button = ttk.Button(buttons, text="开始", command=self.start, style="Red.TButton")
        self.start_button.grid(row=0, column=0, padx=4)

        # 暂停：停止后续 tick，但保留当前剩余时间。
        self.pause_button = ttk.Button(buttons, text="暂停", command=self.pause, style="Red.TButton")
        self.pause_button.grid(row=0, column=1, padx=4)

        # 重置：把当前阶段恢复到完整时长。
        self.reset_button = ttk.Button(buttons, text="重置", command=self.reset, style="Red.TButton")
        self.reset_button.grid(row=0, column=2, padx=4)

        # 跳过：立即切换到下一个阶段。
        self.skip_button = ttk.Button(buttons, text="跳过", command=self.skip, style="Red.TButton")
        self.skip_button.grid(row=0, column=3, padx=4)

    def start(self):
        # 已经运行时再次点击“开始”不做任何事，避免创建多个并行定时器。
        if self.is_running:
            return

        self.is_running = True
        self.status_var.set("计时中")
        self.tick()

    def pause(self):
        # 暂停时只停止计时，不改变阶段和剩余时间。
        self.is_running = False
        self.cancel_timer()
        self.update_display()

    def reset(self):
        # 重置当前阶段：停止计时，并把剩余时间恢复为当前阶段的默认时长。
        self.is_running = False
        self.cancel_timer()
        self.remaining_seconds = PHASES[self.phase][1]
        self.update_display()

    def skip(self):
        # 跳过当前阶段：停止计时，切换阶段，再刷新界面。
        self.is_running = False
        self.cancel_timer()
        self.advance_phase()
        self.update_display()

    def tick(self):
        # 如果已经暂停或停止，不再继续倒计时。
        if not self.is_running:
            return

        # 剩余时间用完时，响铃提醒用户，并切换到下一个阶段。
        if self.remaining_seconds <= 0:
            self.root.bell()
            self.advance_phase()
            self.update_display()
            # 如果仍处于运行状态，继续安排下一秒的 tick，实现自动进入下一阶段。
            if self.is_running:
                self.timer_job = self.root.after(1000, self.tick)
            return

        # 每次 tick 减少 1 秒，刷新显示，然后安排 1 秒后再次执行 tick。
        self.remaining_seconds -= 1
        self.update_display()
        self.timer_job = self.root.after(1000, self.tick)

    def advance_phase(self):
        # 专注阶段结束后，累计已完成番茄数量，并根据数量决定短休息或长休息。
        if self.phase == "work":
            self.completed_pomodoros += 1
            if self.completed_pomodoros % POMODOROS_BEFORE_LONG_BREAK == 0:
                self.phase = "long_break"
            else:
                self.phase = "short_break"
        else:
            # 任意休息阶段结束后，都回到专注阶段。
            self.phase = "work"

        # 切换阶段后，把剩余时间设置为新阶段的完整时长。
        self.remaining_seconds = PHASES[self.phase][1]

    def cancel_timer(self):
        # 如果存在已安排但尚未执行的 after 任务，就取消它，避免暂停后继续倒计时。
        if self.timer_job is not None:
            self.root.after_cancel(self.timer_job)
            self.timer_job = None

    def update_display(self):
        # 从阶段配置中取出当前阶段的中文名称。
        phase_name = PHASES[self.phase][0]
        # 把剩余秒数转换成分钟和秒，便于显示为 MM:SS。
        minutes, seconds = divmod(self.remaining_seconds, 60)

        # 更新所有绑定到 Label 的 StringVar，界面会随之自动刷新。
        self.phase_var.set(phase_name)
        self.time_var.set(f"{minutes:02d}:{seconds:02d}")
        self.count_var.set(f"已完成番茄：{self.completed_pomodoros}")
        self.status_var.set("计时中" if self.is_running else "已暂停")


def main():
    # 创建 Tk 应用根窗口，实例化番茄钟应用，然后进入事件循环。
    root = tk.Tk()
    PomodoroApp(root)
    root.mainloop()


if __name__ == "__main__":
    # 只有直接运行该文件时才启动图形界面；被其他文件导入时不会自动启动。
    main()

import argparse
import json
import queue
import tkinter as tk
import tkinter.messagebox as messagebox
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import pystray
from PIL import Image, ImageDraw


# =========================
# 基本配置
# =========================

DEFAULT_GAOKAO_MONTH = 6
DEFAULT_GAOKAO_DAY = 7

BASE_WINDOW_WIDTH = 300
BASE_WINDOW_HEIGHT = 100
BASE_FONT_SIZE = 16

WINDOW_MARGIN = 20

MIN_SCALE = 0.5
MAX_SCALE = 2.0
SCALE_STEP = 0.05

MIN_TRANSPARENCY = 0.1
MAX_TRANSPARENCY = 1.0

# 配置文件保存在当前 Python 文件同级目录
CONFIG_FILE = Path(__file__).resolve().parent / "gaokao_countdown_config.json"


class ConfigManager:
    """负责读取和保存程序配置。"""

    DEFAULT_CONFIG = {
        "transparency": 0.85,
        "topmost": True,
        "window_scale": 1.0,
        "window_x": None,
        "window_y": None,
        "window_visible": True,

        # 高考日期：按月/日循环，例如 6 月 7 日
        "gaokao_month": DEFAULT_GAOKAO_MONTH,
        "gaokao_day": DEFAULT_GAOKAO_DAY,
    }

    @classmethod
    def load(cls) -> dict[str, Any]:
        """读取配置文件；文件不存在或损坏时使用默认配置。"""
        config = cls.DEFAULT_CONFIG.copy()

        if not CONFIG_FILE.exists():
            return config

        try:
            with CONFIG_FILE.open("r", encoding="utf-8") as file:
                saved_config = json.load(file)

            if isinstance(saved_config, dict):
                config.update(saved_config)

        except (OSError, json.JSONDecodeError) as error:
            print(f"读取配置文件失败，将使用默认设置：{error}")

        return config

    @classmethod
    def save(cls, config: dict[str, Any]):
        """保存配置文件。使用临时文件避免写入中断造成配置损坏。"""
        temp_file = CONFIG_FILE.with_suffix(".tmp")

        try:
            with temp_file.open("w", encoding="utf-8") as file:
                json.dump(config, file, ensure_ascii=False, indent=4)

            temp_file.replace(CONFIG_FILE)

        except OSError as error:
            print(f"保存配置文件失败：{error}")

            if temp_file.exists():
                try:
                    temp_file.unlink()
                except OSError:
                    pass


class GaokaoCountdownWidget:
    def __init__(
        self,
        root: tk.Tk,
        transparency: float = 0.85,
        topmost: bool = True,
        hide_window: bool = False,
        window_scale: float = 1.0,
        window_x: Optional[int] = None,
        window_y: Optional[int] = None,
        gaokao_month: int = DEFAULT_GAOKAO_MONTH,
        gaokao_day: int = DEFAULT_GAOKAO_DAY,
    ):
        self.root = root

        self.transparency = self.clamp(
            transparency,
            MIN_TRANSPARENCY,
            MAX_TRANSPARENCY,
        )
        self.topmost = topmost
        self.window_scale = self.clamp(window_scale, MIN_SCALE, MAX_SCALE)

        # 自定义高考日期（月/日，每年循环）
        self.gaokao_month, self.gaokao_day = self.normalize_gaokao_date(
            gaokao_month,
            gaokao_day,
        )

        self.window_visible = not hide_window
        self.is_quitting = False

        # 启动时恢复的位置；没有位置时自动靠右上角
        self.saved_x = window_x
        self.saved_y = window_y

        self.settings_window: Optional[tk.Toplevel] = None
        self.topmost_var: Optional[tk.BooleanVar] = None
        self.scale_text_var: Optional[tk.StringVar] = None
        self.transparency_text_var: Optional[tk.StringVar] = None
        self.gaokao_month_var: Optional[tk.StringVar] = None
        self.gaokao_day_var: Optional[tk.StringVar] = None

        # pystray 在后台线程运行，使用队列通知 Tk 主线程操作界面
        self.command_queue: queue.Queue[str] = queue.Queue()

        # 拖动窗口偏移量
        self.x_offset = 0
        self.y_offset = 0

        self._setup_main_window()
        self._create_widgets()

        self.icon = self.create_tray_icon()
        self.icon.run_detached()

        self.process_tray_commands()
        self.update_countdown()

    @staticmethod
    def clamp(value: float, min_value: float, max_value: float) -> float:
        """将数值限制在指定范围内。"""
        return max(min_value, min(float(value), max_value))

    @staticmethod
    def normalize_gaokao_date(month: Any, day: Any) -> tuple[int, int]:
        """校验高考日期；无效时回退为默认 6 月 7 日。"""
        try:
            month = int(month)
            day = int(day)

            # 使用 2000 年校验，允许 2 月 29 日
            date(2000, month, day)
            return month, day

        except (TypeError, ValueError):
            return DEFAULT_GAOKAO_MONTH, DEFAULT_GAOKAO_DAY

    def get_next_gaokao_date(self, now: Optional[datetime] = None) -> datetime:
        """
        获取下一次目标日期。
        日期按照“每年循环”处理，例如设置 6 月 7 日，
        本年度已过则自动计算下一年度。
        """
        now = now or datetime.now()
        year = now.year

        while True:
            try:
                target_date = date(
                    year,
                    self.gaokao_month,
                    self.gaokao_day,
                )
            except ValueError:
                # 例如选择 2 月 29 日时，自动跳过非闰年
                year += 1
                continue

            # 保留原有逻辑：到达目标日期当天后，自动进入下一年倒计时
            if now.date() < target_date:
                return datetime(
                    year,
                    self.gaokao_month,
                    self.gaokao_day,
                )

            year += 1

    @property
    def current_window_width(self) -> int:
        """当前缩放后的窗口宽度。"""
        return round(BASE_WINDOW_WIDTH * self.window_scale)

    @property
    def current_window_height(self) -> int:
        """当前缩放后的窗口高度。"""
        return round(BASE_WINDOW_HEIGHT * self.window_scale)

    @property
    def current_font_size(self) -> int:
        """当前缩放后的字体大小。"""
        return max(8, round(BASE_FONT_SIZE * self.window_scale))

    def _setup_main_window(self):
        """初始化倒计时主窗口。"""
        self.root.overrideredirect(True)
        self.root.configure(bg="black")
        self.root.attributes("-alpha", self.transparency)
        self.root.attributes("-topmost", self.topmost)

        # 如果配置中有上次的位置，则优先恢复。
        if self.is_valid_position(self.saved_x, self.saved_y):
            self.set_window_geometry(self.saved_x, self.saved_y)
        else:
            self.set_position_to_top_right()

        if not self.window_visible:
            self.root.withdraw()

    def _create_widgets(self):
        """创建倒计时文本控件。"""
        self.label = tk.Label(
            self.root,
            text="计算中...",
            font=("微软雅黑", self.current_font_size, "bold"),
            fg="white",
            bg="black",
            justify="center",
        )
        self.label.pack(expand=True, fill="both")

        # 左键拖动
        self.label.bind("<Button-1>", self.on_drag_start)
        self.label.bind("<B1-Motion>", self.on_drag_motion)
        self.label.bind("<ButtonRelease-1>", self.on_drag_end)

        # 右键打开设置
        self.label.bind("<Button-3>", lambda event: self.show_settings_window())

    def create_tray_icon(self) -> pystray.Icon:
        """创建系统托盘图标。"""
        image = Image.new("RGB", (64, 64), color=(30, 30, 30))
        draw = ImageDraw.Draw(image)

        draw.rounded_rectangle(
            (12, 12, 52, 52),
            radius=8,
            fill=(220, 50, 50),
        )
        draw.text((24, 20), "考", fill="white")

        menu = pystray.Menu(
            pystray.MenuItem(
                lambda item: "隐藏窗口" if self.window_visible else "显示窗口",
                lambda icon, item: self.command_queue.put("toggle_window"),
            ),
            pystray.MenuItem(
                "打开设置",
                lambda icon, item: self.command_queue.put("show_settings"),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "退出程序",
                lambda icon, item: self.command_queue.put("quit"),
            ),
        )

        return pystray.Icon(
            "gaokao_countdown",
            image,
            "高考倒计时",
            menu,
        )

    def process_tray_commands(self):
        """在 Tkinter 主线程中处理托盘菜单指令。"""
        try:
            while True:
                command = self.command_queue.get_nowait()

                if command == "toggle_window":
                    self.toggle_window()
                elif command == "show_settings":
                    self.show_settings_window()
                elif command == "quit":
                    self.quit_app()

        except queue.Empty:
            pass

        if not self.is_quitting:
            self.root.after(100, self.process_tray_commands)

    def is_valid_position(
        self,
        x: Optional[int],
        y: Optional[int],
    ) -> bool:
        """检查保存的位置是否有效。"""
        if not isinstance(x, int) or not isinstance(y, int):
            return False

        # 防止配置异常导致窗口出现在极端屏幕外的位置
        return -5000 <= x <= 5000 and -5000 <= y <= 5000

    def set_window_geometry(self, x: int, y: int):
        """设置窗口尺寸和位置。"""
        self.root.geometry(
            f"{self.current_window_width}x{self.current_window_height}+{x}+{y}"
        )

    def set_position_to_top_right(self):
        """将窗口放到屏幕右上角。"""
        screen_width = self.root.winfo_screenwidth()

        x = screen_width - self.current_window_width - WINDOW_MARGIN
        y = WINDOW_MARGIN

        self.set_window_geometry(x, y)

    def save_config(self):
        """保存当前窗口配置。"""
        if self.is_quitting:
            return

        # Tkinter 的窗口位置可能在 geometry 操作后稍晚更新
        self.root.update_idletasks()

        config = {
            "transparency": round(self.transparency, 2),
            "topmost": self.topmost,
            "window_scale": round(self.window_scale, 2),
            "window_x": self.root.winfo_x(),
            "window_y": self.root.winfo_y(),
            "window_visible": self.window_visible,
            "gaokao_month": self.gaokao_month,
            "gaokao_day": self.gaokao_day,
        }

        ConfigManager.save(config)

    def update_countdown(self):
        """更新倒计时文本。"""
        if self.is_quitting:
            return

        now = datetime.now()
        gaokao_date = self.get_next_gaokao_date(now)

        total_seconds = max(0, int((gaokao_date - now).total_seconds()))

        days, remainder = divmod(total_seconds, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)

        # 修改为主窗口只显示 "距离高考还有：X天" 及 时:分:秒
        countdown_text = (
            f"距离高考还有：{days}天\n"
            f"{hours:02d}时 {minutes:02d}分 {seconds:02d}秒"
        )

        self.label.configure(text=countdown_text)

        # 尽可能对齐到下一整秒，避免长时间运行后出现累计误差
        next_delay = max(100, 1000 - now.microsecond // 1000)
        self.root.after(next_delay, self.update_countdown)

    def on_drag_start(self, event: tk.Event):
        """开始拖动时记录鼠标坐标。"""
        self.x_offset = event.x
        self.y_offset = event.y

    def on_drag_motion(self, event: tk.Event):
        """拖动倒计时窗口。"""
        x = self.root.winfo_x() + event.x - self.x_offset
        y = self.root.winfo_y() + event.y - self.y_offset

        self.root.geometry(f"+{x}+{y}")

    def on_drag_end(self, event: tk.Event):
        """用户松开鼠标时保存新的窗口位置。"""
        self.save_config()

    def toggle_window(self):
        """隐藏或显示主窗口。"""
        if self.window_visible:
            self.root.withdraw()
            self.window_visible = False
        else:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", self.topmost)
            self.window_visible = True

        self.save_config()

        try:
            self.icon.update_menu()
        except Exception:
            pass

    def show_settings_window(self):
        """打开倒计时设置窗口。"""
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.deiconify()
            self.settings_window.lift()
            self.settings_window.focus_force()
            return

        window = tk.Toplevel(self.root)
        self.settings_window = window

        window.title("倒计时设置")
        window.resizable(False, False)
        window.attributes("-topmost", True)
        window.protocol("WM_DELETE_WINDOW", self.close_settings_window)

        self.center_window(window, width=340, height=445)

        # ---------- 高考日期 ----------
        tk.Label(
            window,
            text="高考日期（每年循环）",
            font=("微软雅黑", 10),
        ).pack(pady=(16, 4))

        date_frame = tk.Frame(window)
        date_frame.pack()

        self.gaokao_month_var = tk.StringVar(
            master=window,
            value=str(self.gaokao_month),
        )
        self.gaokao_day_var = tk.StringVar(
            master=window,
            value=str(self.gaokao_day),
        )

        tk.Spinbox(
            date_frame,
            from_=1,
            to=12,
            width=5,
            textvariable=self.gaokao_month_var,
            font=("微软雅黑", 10),
            justify="center",
        ).pack(side="left")

        tk.Label(
            date_frame,
            text="月",
            font=("微软雅黑", 10),
        ).pack(side="left", padx=(3, 8))

        tk.Spinbox(
            date_frame,
            from_=1,
            to=31,
            width=5,
            textvariable=self.gaokao_day_var,
            font=("微软雅黑", 10),
            justify="center",
        ).pack(side="left")

        tk.Label(
            date_frame,
            text="日",
            font=("微软雅黑", 10),
        ).pack(side="left", padx=(3, 8))

        tk.Button(
            date_frame,
            text="应用",
            font=("微软雅黑", 9),
            command=self.change_gaokao_date,
        ).pack(side="left")

        tk.Label(
            window,
            text="例如：6 月 7 日。日期已过时将自动计算下一年。",
            font=("微软雅黑", 8),
            fg="#666666",
        ).pack(pady=(3, 2))

        # ---------- 透明度 ----------
        tk.Label(
            window,
            text="窗口透明度",
            font=("微软雅黑", 10),
        ).pack(pady=(18, 2))

        self.transparency_text_var = tk.StringVar(
            master=window,
            value=f"{int(self.transparency * 100)}%",
        )

        tk.Label(
            window,
            textvariable=self.transparency_text_var,
            font=("微软雅黑", 9),
            fg="#666666",
        ).pack()

        transparency_scale = tk.Scale(
            window,
            from_=MIN_TRANSPARENCY,
            to=MAX_TRANSPARENCY,
            resolution=0.05,
            orient="horizontal",
            length=230,
            command=self.change_transparency,
        )
        transparency_scale.set(self.transparency)
        transparency_scale.pack()

        # ---------- 窗口大小 ----------
        tk.Label(
            window,
            text="倒计时窗口大小",
            font=("微软雅黑", 10),
        ).pack(pady=(12, 2))

        self.scale_text_var = tk.StringVar(
            master=window,
            value=f"{int(self.window_scale * 100)}%",
        )

        tk.Label(
            window,
            textvariable=self.scale_text_var,
            font=("微软雅黑", 9),
            fg="#666666",
        ).pack()

        scale_slider = tk.Scale(
            window,
            from_=MIN_SCALE,
            to=MAX_SCALE,
            resolution=SCALE_STEP,
            orient="horizontal",
            length=230,
            command=self.change_window_scale,
        )
        scale_slider.set(self.window_scale)
        scale_slider.pack()

        # ---------- 置顶 ----------
        self.topmost_var = tk.BooleanVar(master=window, value=self.topmost)

        tk.Checkbutton(
            window,
            text="主窗口始终置顶",
            font=("微软雅黑", 10),
            variable=self.topmost_var,
            command=self.toggle_topmost,
        ).pack(pady=12)

        # ---------- 退出 ----------
        tk.Button(
            window,
            text="退出程序",
            bg="#e74c3c",
            fg="white",
            activebackground="#c0392b",
            activeforeground="white",
            font=("微软雅黑", 10),
            width=16,
            command=self.quit_app,
        ).pack(pady=4)

    def change_gaokao_date(self):
        """应用用户设置的高考日期。"""
        if self.gaokao_month_var is None or self.gaokao_day_var is None:
            return

        try:
            month = int(self.gaokao_month_var.get())
            day = int(self.gaokao_day_var.get())

            # 使用 2000 年校验，以兼容 2 月 29 日
            date(2000, month, day)

        except ValueError:
            messagebox.showerror(
                "日期错误",
                "请输入有效日期，例如：6 月 7 日。",
                parent=self.settings_window or self.root,
            )
            return

        self.gaokao_month = month
        self.gaokao_day = day

        self.save_config()

        messagebox.showinfo(
            "设置成功",
            f"高考日期已设置为每年 {month} 月 {day} 日。",
            parent=self.settings_window or self.root,
        )

    @staticmethod
    def center_window(window: tk.Toplevel, width: int, height: int):
        """将窗口放在屏幕中央。"""
        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()

        x = (screen_width - width) // 2
        y = (screen_height - height) // 2

        window.geometry(f"{width}x{height}+{x}+{y}")

    def close_settings_window(self):
        """关闭设置窗口。"""
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.destroy()

        self.settings_window = None
        self.topmost_var = None
        self.scale_text_var = None
        self.transparency_text_var = None
        self.gaokao_month_var = None
        self.gaokao_day_var = None

    def change_transparency(self, value: str):
        """通过滑块修改主窗口透明度。"""
        self.transparency = float(value)
        self.root.attributes("-alpha", self.transparency)

        if self.transparency_text_var:
            self.transparency_text_var.set(f"{int(self.transparency * 100)}%")

        self.save_config()

    def change_window_scale(self, value: str):
        """通过滑块修改倒计时窗口的大小和字体。"""
        self.window_scale = self.clamp(
            float(value),
            MIN_SCALE,
            MAX_SCALE,
        )

        # 保持缩放前的窗口左上角位置不变
        x = self.root.winfo_x()
        y = self.root.winfo_y()

        self.label.configure(
            font=("微软雅黑", self.current_font_size, "bold")
        )

        self.set_window_geometry(x, y)

        if self.scale_text_var:
            self.scale_text_var.set(f"{int(self.window_scale * 100)}%")

        self.save_config()

    def toggle_topmost(self):
        """切换主窗口是否置顶。"""
        if self.topmost_var is None:
            return

        self.topmost = self.topmost_var.get()
        self.root.attributes("-topmost", self.topmost)

        self.save_config()

    def quit_app(self):
        """退出程序前保存配置。"""
        if self.is_quitting:
            return

        if not messagebox.askyesno(
            "退出确认",
            "确定要退出高考倒计时吗？",
            parent=self.settings_window or self.root,
        ):
            return

        # 先保存，再标记退出；否则 save_config 会直接返回
        self.save_config()
        self.is_quitting = True

        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.destroy()

        try:
            self.icon.stop()
        except Exception:
            pass

        self.root.destroy()


def transparency_value(value: str) -> float:
    """校验命令行透明度参数。"""
    try:
        result = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("透明度必须是数字。") from error

    if not MIN_TRANSPARENCY <= result <= MAX_TRANSPARENCY:
        raise argparse.ArgumentTypeError(
            f"透明度必须在 {MIN_TRANSPARENCY} 到 {MAX_TRANSPARENCY} 之间。"
        )

    return result


def scale_value(value: str) -> float:
    """校验命令行缩放比例参数。"""
    try:
        result = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("窗口缩放比例必须是数字。") from error

    if not MIN_SCALE <= result <= MAX_SCALE:
        raise argparse.ArgumentTypeError(
            f"窗口缩放比例必须在 {MIN_SCALE} 到 {MAX_SCALE} 之间。"
        )

    return result


def gaokao_date_value(value: str) -> tuple[int, int]:
    """
    校验高考日期参数。
    支持格式：6-7、06-07、6/7、06/07。
    """
    normalized_value = value.strip().replace("/", "-")

    try:
        month_text, day_text = normalized_value.split("-")
        month = int(month_text)
        day = int(day_text)

        # 2000 年为闰年，可校验 2 月 29 日
        date(2000, month, day)
        return month, day

    except (ValueError, TypeError) as error:
        raise argparse.ArgumentTypeError(
            "日期格式应为 MM-DD，例如 6-7 或 06-07。"
        ) from error


def parse_arguments():
    parser = argparse.ArgumentParser(description="高考倒计时桌面挂件")

    parser.add_argument(
        "-t",
        "--transparency",
        type=transparency_value,
        default=None,
        help="窗口透明度，范围为 0.1～1.0。指定后将覆盖配置文件。",
    )

    parser.add_argument(
        "-s",
        "--scale",
        type=scale_value,
        default=None,
        help="窗口缩放比例，范围为 0.5～2.0。1.0 即 100%%。",
    )

    parser.add_argument(
        "-d",
        "--gaokao-date",
        type=gaokao_date_value,
        default=None,
        metavar="MM-DD",
        help="高考日期（月/日，每年循环），例如 6-7。指定后将覆盖配置文件。",
    )

    topmost_group = parser.add_mutually_exclusive_group()

    topmost_group.add_argument(
        "-T",
        "--topmost",
        dest="topmost",
        action="store_true",
        default=None,
        help="启动时窗口置顶，并覆盖配置文件设置。",
    )

    topmost_group.add_argument(
        "--no-topmost",
        dest="topmost",
        action="store_false",
        default=None,
        help="启动时不置顶，并覆盖配置文件设置。",
    )

    parser.add_argument(
        "-H",
        "--hide",
        action="store_true",
        default=None,
        help="启动时隐藏窗口，并覆盖配置文件设置。",
    )

    return parser.parse_args()


def main():
    args = parse_arguments()

    # 先读取上次保存的配置
    config = ConfigManager.load()

    # 如果命令行指定了参数，则命令行参数优先
    transparency = (
        args.transparency
        if args.transparency is not None
        else config["transparency"]
    )

    window_scale = (
        args.scale
        if args.scale is not None
        else config["window_scale"]
    )

    topmost = (
        args.topmost
        if args.topmost is not None
        else config["topmost"]
    )

    hide_window = (
        args.hide
        if args.hide is not None
        else not config["window_visible"]
    )

    config_month, config_day = GaokaoCountdownWidget.normalize_gaokao_date(
        config.get("gaokao_month", DEFAULT_GAOKAO_MONTH),
        config.get("gaokao_day", DEFAULT_GAOKAO_DAY),
    )

    if args.gaokao_date is not None:
        gaokao_month, gaokao_day = args.gaokao_date
    else:
        gaokao_month, gaokao_day = config_month, config_day

    root = tk.Tk()

    GaokaoCountdownWidget(
        root=root,
        transparency=transparency,
        topmost=topmost,
        hide_window=hide_window,
        window_scale=window_scale,
        window_x=config.get("window_x"),
        window_y=config.get("window_y"),
        gaokao_month=gaokao_month,
        gaokao_day=gaokao_day,
    )

    root.mainloop()


if __name__ == "__main__":
    main()
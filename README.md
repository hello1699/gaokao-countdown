# 高考倒计时桌面挂件

一个基于 Python、Tkinter 和系统托盘的高考倒计时桌面小工具。

程序会在桌面显示距离下一次高考的剩余时间，并支持窗口拖动、透明度调节、窗口缩放、窗口置顶以及系统托盘控制等功能。

[软件样式图片](gaokao.png)

> 默认高考日期为每年 **6 月 7 日**。

## 功能特性

- 实时显示高考倒计时
- 倒计时精确到秒
- 无边框桌面悬浮窗口
- 支持鼠标左键拖动窗口
- 支持鼠标右键打开设置
- 支持系统托盘运行
- 支持隐藏和显示倒计时窗口
- 支持调整窗口透明度
- 支持调整窗口大小和字体大小
- 支持窗口始终置顶
- 支持自由调整高考时间
- 自动保存窗口位置和用户配置
- 支持通过命令行参数覆盖配置
- 配置文件损坏时自动恢复默认设置

## 运行效果

主窗口默认显示在屏幕右上角：

```text
距离高考还有：XXX天
XX时 XX分 XX秒
```

窗口支持无边框显示，不会遮挡传统窗口边框。

## 环境要求

- Python 3.9 及以上
- Windows、macOS 或 Linux
- 支持 Tkinter
- 支持系统托盘功能

## 安装依赖

项目使用了以下第三方库：

- [Pillow](https://pypi.org/project/Pillow/)
- [pystray](https://pypi.org/project/pystray/)

执行以下命令安装：

```bash
pip install pillow pystray
```

如果系统中没有 Tkinter，还需要额外安装。

### Windows

Windows 版本的 Python 安装包通常已经自带 Tkinter。

### Ubuntu / Debian

```bash
sudo apt install python3-tk
```

### Fedora

```bash
sudo dnf install python3-tkinter
```

## 使用方法

将代码文件命名为 `gaokao.py`，然后执行：

```bash
python gaokao.py
```

启动后，倒计时窗口会默认显示在屏幕右上角。

## 操作说明

| 操作          | 功能      |
| ----------- | ------- |
| 鼠标左键拖动      | 移动倒计时窗口 |
| 鼠标右键点击      | 打开设置窗口  |
| 托盘菜单 → 隐藏窗口 | 隐藏倒计时窗口 |
| 托盘菜单 → 显示窗口 | 显示倒计时窗口 |
| 托盘菜单 → 打开设置 | 打开设置窗口  |
| 托盘菜单 → 退出程序 | 退出应用    |

## 设置选项

### 窗口透明度

透明度范围：

```text
0.1 ～ 1.0
```

- `0.1`：非常透明
- `1.0`：完全不透明
- 默认值：`0.85`

### 倒计时窗口大小

缩放范围：

```text
0.5 ～ 2.0
```

- `0.5`：50%
- `1.0`：100%
- `2.0`：200%

调整窗口大小时，窗口左上角位置保持不变。

### 主窗口始终置顶

开启后，倒计时窗口会始终显示在其他窗口上方。

## 命令行参数

程序支持通过命令行参数设置启动选项。

### 查看帮助

```bash
python gaokao.py --help
```

### 设置透明度

```bash
python gaokao.py --transparency 0.7
```

透明度必须在 `0.1` 到 `1.0` 之间。

也可以使用简写：

```bash
python gaokao.py -t 0.7
```

### 设置窗口缩放比例

```bash
python gaokao.py --scale 1.5
```

缩放比例必须在 `0.5` 到 `2.0` 之间。

也可以使用简写：

```bash
python gaokao.py -s 1.5
```

### 启动时置顶

```bash
python gaokao.py --topmost
```

也可以使用简写：

```bash
python gaokao.py -T
```

### 启动时不置顶

```bash
python gaokao.py --no-topmost
```

### 启动时隐藏窗口

```bash
python gaokao.py --hide
```

也可以使用简写：

```bash
python gaokao.py -H
```

启动后仍然可以通过系统托盘菜单显示窗口。

### 组合使用

```bash
python gaokao.py --transparency 0.75 --scale 1.2 --topmost
```

## 配置文件

程序首次运行或修改设置后，会在 `gaokao.py` 所在目录生成：

```text
gaokao_countdown_config.json
```

配置文件示例：

```json
{
    "transparency": 0.85,
    "topmost": true,
    "window_scale": 1.0,
    "window_x": 1500,
    "window_y": 20,
    "window_visible": true,
    "gaokao_month": 6,
    "gaokao_day": 7
}
```

配置项说明：

| 配置项              | 类型      | 说明                     |
| ---------------- | ------- | ---------------------- |
| `transparency`   | `float` | 窗口透明度，范围为 `0.1 ～ 1.0`  |
| `topmost`        | `bool`  | 是否始终置顶                 |
| `window_scale`   | `float` | 窗口缩放比例，范围为 `0.5 ～ 2.0` |
| `window_x`       | `int`   | 窗口横坐标                  |
| `window_y`       | `int`   | 窗口纵坐标                  |
| `window_visible` | `bool`  | 程序启动时是否显示窗口            |

命令行参数的优先级高于配置文件。

例如：

```bash
python gaokao.py --scale 1.5
```

本次启动会使用 `1.5` 倍缩放，但不会永久修改配置文件中的启动参数，后续设置仍会根据程序运行时保存的配置进行更新。

## 高考日期逻辑

程序默认使用每年的 **6 月 7 日** 作为高考日期。

- 在当年 6 月 7 日之前，倒计时目标为当年 6 月 7 日
- 从当年 6 月 7 日开始，倒计时目标切换为下一年 6 月 7 日

也就是说，程序会在每年高考当天开始计算下一次高考。

如需修改高考日期，可以直接在设置中更改，支持闰年自动识别。


## 项目结构

```text
.
├── gaokao.py
├── gaokao_countdown_config.json  # 运行后自动生成
└── README.md
```

## 技术实现

项目主要使用以下 Python 模块：

| 模块         | 用途            |
| ---------- | ------------- |
| `tkinter`  | 创建倒计时窗口和设置窗口  |
| `datetime` | 计算高考剩余时间      |
| `argparse` | 处理命令行参数       |
| `json`     | 保存和读取配置       |
| `queue`    | 在线程之间传递托盘操作指令 |
| `pystray`  | 创建系统托盘图标      |
| `Pillow`   | 绘制托盘图标        |
| `pathlib`  | 管理配置文件路径      |

系统托盘运行在后台线程中，托盘菜单通过线程安全队列通知 Tkinter 主线程，从而避免跨线程直接操作 Tkinter 界面。

## 开机启动

### Windows

可以将程序快捷方式放入启动文件夹。

按下：

```text
Win + R
```

输入：

```text
shell:startup
```

然后将 `gaokao.py` 的快捷方式放入该目录。

如果希望后台启动，可以使用以下命令创建快捷方式目标：

```bash
pythonw.exe gaokao.py
```

### 使用任务计划程序

也可以使用 Windows“任务计划程序”创建登录时自动启动任务。

建议配置：

- 触发器：用户登录时
- 操作：启动程序
- 程序：`pythonw.exe`
- 参数：`gaokao.py`
- 起始位置：项目所在目录

## 打包为可执行文件

可以使用 PyInstaller 将程序打包为 Windows 可执行文件。

安装 PyInstaller：

```bash
pip install pyinstaller
```

执行打包：

```bash
pyinstaller --onefile --noconsole gaokao.py
```

打包完成后，可执行文件通常位于：

```text
dist/gaokao.exe
```

如果希望保留控制台窗口，方便查看错误信息，可以去掉 `--noconsole`：

```bash
pyinstaller --onefile gaokao.py
```

> 配置文件会保存在程序文件所在目录。使用打包版本运行时，请确保程序目录具有写入权限。

## 注意事项

1. 程序需要系统支持 Tkinter。
2. 不同操作系统对系统托盘的支持方式可能有所不同。
3. 如果程序窗口无法显示，请检查系统是否安装了 Tkinter。
4. 如果托盘图标无法正常显示，请确认 `pystray` 和 `Pillow` 已正确安装。
5. 删除 `gaokao_countdown_config.json` 后重新启动，可以恢复默认配置。
6. 如果窗口移动到屏幕外，可以删除配置文件中的位置配置，或直接删除整个配置文件。

## 恢复默认设置

关闭程序后，删除配置文件：

```text
gaokao_countdown_config.json
```

然后重新运行：

```bash
python gaokao.py
```

程序会自动使用以下默认配置：

```json
{
    "transparency": 0.85,
    "topmost": true,
    "window_scale": 1.0,
    "window_x": null,
    "window_y": null,
    "window_visible": true,
    "gaokao_month": 6,
    "gaokao_day": 7
}
```

## License

本项目仅供学习和个人使用。采用MIT许可证书。

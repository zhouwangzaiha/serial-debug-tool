# Serial Debug Tool — 开发思考日志

> 项目：PySide6 串口调试助手  
> 日期：2026-05-03  
> 作者：Claude Code 协助开发

---

## 1. 项目动机与目标

嵌入式开发中，串口调试是高频需求。市面上有 SSCOM、PuTTY、AccessPort 等工具，但普遍存在以下痛点：

- **无法自定义协议解析**（如 Modbus CRC 校验需手动计算）
- **HEX/ASCII 切换繁琐**
- **没有定时发送功能**（或配置不灵活）
- **不支持批量测试**（需要脚本化发送）

目标：做一个 **开发人员友好** 的串口工具，支持自定义发送格式、CRC 校验、定时发送和日志记录。

---

## 2. 技术选型

### 2.1 为什么选择 PySide6 而不是 tkinter / wxPython？

| 方案 | 优点 | 缺点 |
|---|---|---|
| tkinter | Python 自带，零依赖 | 控件少、样式丑、高分屏支持差 |
| wxPython | 原生控件 | 文档差、社区小 |
| PySide6 (Qt) | 控件丰富、信号/槽机制、高分屏完美、QSS 样式 | 包体积大 (~100MB) |

**结论：** 串口工具需要复杂控件（ComboBox、Splitter、PlainTextEdit），Qt 是最佳选择。PySide6 是 Qt 的官方 Python 绑定，LGPL 许可，适合商业使用。

### 2.2 为什么用 pyserial？

Python 串口通信的事实标准，API 简洁，跨平台（Windows/Linux/Mac）。

### 2.3 为什么用 QThread 而不是 asyncio？

串口读取是阻塞 I/O（`serial.read()`），asyncio 不原生支持 pyserial。Qt 的信号/槽天然适合线程间数据传递，QThread 是最直接的方案。

---

## 3. 架构设计

```
main.py (入口)
  └─ MainWindow (主窗口)
       ├─ ConfigPanel (串口配置)
       │    └─ SerialManager.open() / close()
       │         └─ SerialWorker (后台线程 — 读写)
       ├─ DisplayWidget × 2 (RX / TX 显示)
       │    └─ formatter.py (数据格式化)
       ├─ SendPanel (发送面板)
       │    ├─ crc.py (CRC-16 计算)
       │    └─ QTimer (定时发送)
       └─ DataLogger (可选，文件日志)
```

### 3.1 核心设计决策

**SerialManager → 单一入口管理串口**

不直接暴露 `serial.Serial` 对象，而是通过 SerialManager 封装所有操作。理由：

- 集中管理连接状态（避免 UI 层直接操作硬件）
- 信号统一广播（`data_received`、`error_occurred`、`connection_changed`）
- 未来可无缝切换到模拟串口（测试模式）

**SerialWorker → 后台线程非阻塞读写**

GUI 线程绝对不能阻塞。SerialWorker 在独立 QThread 中执行 `run()` 循环：

```
loop:
  flush_write_buffer()   # 发送积压数据
  if serial.in_waiting:
    read() → emit data_received
  sleep(10ms)            # 避免空转占满 CPU
```

`msleep(10)` 的权衡：
- 10ms = 最大 100Hz 刷新率，对于 115200bps 以下的串口完全够用
- 更短的间隔会浪费 CPU，更长的间隔会有 UI 延迟感
- 注意：串口硬件有 FIFO 缓冲（通常 16~256 字节），10ms 不会丢数据

**DisplayWidget → 缓冲批量刷新**

高频串口数据（例如 100Hz 传感器数据）如果每包都直接更新 QPlainTextEdit，会导致 UI 卡顿。解决方案：

```
on_data_received() → append to buffer → start 50ms timer
timer fires → flush all buffered data at once → stop timer
```

50ms 刷新一次 = 20FPS，人眼流畅阈值，同时避免频繁 DOM 操作。

---

## 4. 开发过程（按时间线）

### Phase 1 — 项目脚手架 (09:15)

**思考：目录结构的粒度**

```
core/   — 纯逻辑，无 UI 依赖
ui/     — Qt 组件
utils/  — 通用工具函数
```

这种分层的好处：
- `core/` 可以被命令行脚本复用
- `ui/` 可以单独替换为其他框架（例如文本 UI）
- `utils/` 保持纯函数，不引用项目状态

### Phase 2 — 核心模块 (09:21 ~ 09:27)

#### 2.1 formatter.py — 数据格式化

**设计问题：hex 到 bytes 转换时，如何处理无效输入？**

- 宽松模式：忽略非法字符 → 对调试友好但可能隐藏错误
- 严格模式：抛出 ValueError → 立即反馈用户

选择 **严格模式**，因为串口通信中错误的十六进制可能导致设备行为异常。用户应该立即知道输入有误。

**设计问题：ASCII 模式编码用什么？**

选择 UTF-8（`text.encode("utf-8", errors="replace")`），而不是 Latin-1 或 ASCII。理由：
- 现代 MCU 固件常用的中文字符需要 UTF-8
- `errors="replace"` 确保不会崩溃
- 用户可以在 HEX 模式下精确发送任意字节

#### 2.2 serial_manager.py — 串口管理

**设计问题：打开时如果端口已占用怎么办？**

Python 的 `serial.Serial()` 在 Windows 上会抛出 `PermissionError`（被其他程序占用）或 `SerialException`（端口不存在）。统一捕获 `SerialException`，显示友好错误信息。

**设计问题：DTR/RTS 应该在打开前还是打开后设置？**

pyserial 的 `serial.Serial()` 构造时不支持设置 DTR/RTS。只能在 `open()` 之后设置：

```python
self._serial = serial.Serial(port=config.port, **kwargs)
self._serial.dtr = config.dtr  # 必须在 open 后
self._serial.rts = config.rts
```

这符合大多数串口调试工具的行为（先打开连接，再控制信号线）。

#### 2.3 config_panel.py — 配置面板

**设计问题：波特率应该给固定选项还是完全自定义？**

两者都要：QComboBox + `setEditable(True)` + QIntValidator(50, 4000000)。

常见波特率（9600/115200 等）快速选择，非标准波特率（如 500000 CAN 总线）可以直接输入。

**设计问题：打开/关闭切换时的 UI 状态**

连接后：
- 所有配置控件 disabled（防止误修改）
- 按钮文字变为 "Close"，颜色变红
- DTR/RTS 实时切换保持 enabled

断连后全部恢复。用 `connection_changed` 信号驱动状态切换，而不是手动控制每个控件。

#### 2.4 logger.py — DataLogger

设计为独立类，通过 `log_rx()` / `log_tx()` 接收数据。写入时立即 `flush()`，确保程序崩溃时不会丢失日志。

#### 2.5 file_io.py — 文件读写

保持最简单的接口：`save_text_file()` / `load_text_file()` / `load_binary_file()`。返回 `bool` 表示成功/失败，不抛异常，简化调用方代码。

### Phase 3 — CRC-16/Modbus (10:29)

**为什么是 CRC-16/Modbus？**

Modbus 协议在工业控制中广泛使用，CRC-16 是最常见的校验方式。实现参考标准：

- 多项式：0x8005（反转：0xA001）
- 初始值：0xFFFF
- 输出：低字节在前

**设计权衡：CRC 应该是数据的一部分还是分离的？**

选项 A：`send_panel` 中手动追加 → 用户决定是否加 CRC
选项 B：在 `serial_manager.send()` 中自动计算 → 不灵活

选择 **选项 A**，通过 CheckBox 让用户控制。因为不是所有协议都需要 CRC，有些设备有自己的校验方式。

### Phase 4 — UI 主体 (10:55)

#### 4.1 send_panel.py — 发送面板

**设计问题：定时发送的实现方式**

QTimer + CheckBox 控制：
- 勾选 → 启动定时器 + 禁用单次发送按钮 + 禁用间隔修改
- 取消 → 停止定时器 + 恢复

避免了两个独立的"发送"按钮（容易误触）。

**设计问题：换行符追加时机**

`\r\n` vs `\n` vs `\r` — 不同设备的换行约定不同：
- Windows 命令行：`\r\n`
- Linux 终端：`\n`
- 某些 MCU 固件：`\r`
- GPS 模块（NMEA）：`\r\n`

提供下拉选择，默认 None（不做任何追加），让用户显式选择。

#### 4.2 display_widget.py — 显示组件

**行数限制（MAX_LINES = 5000）**

如果连续接收数据（如 1ms 一条），PlainTextEdit 会无限增长直到内存耗尽。5000 行限制在功能和性能间取平衡 — 大约 200KB 文本，滚动流畅。

**修剪策略：从头部删除**

使用 QTextCursor 从文档开头删除超出限制的行，避免 `setPlainText()` 导致的闪烁和选区丢失。

#### 4.3 main.py — 入口

**高分屏支持**

```python
QApplication.setHighDpiScaleFactorRoundingPolicy(
    Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
)
```

必须在使用 `QApplication` 构造函数之前调用。`PassThrough` 而非 `Round`，因为现代高分屏（200% 缩放）用 Round 会导致控件边界模糊。

**字体选择**

Microsoft YaHei UI — Windows 11 默认 UI 字体，中文渲染质量好，等宽数字对齐。

### Phase 5 — 最终集成 (11:18 ~ 11:19)

#### 5.1 serial_worker.py — 后台线程

**写缓冲 + 互斥锁**

写操作来自两个来源：
1. 用户点击 Send → 主线程调用 `enqueue_write()`
2. 工作线程定时 `_flush_writes()` → 消费缓冲

用 `QMutex` 保护 `_write_buffer`，避免竞态条件。

**错误处理**

如果读取时发生 `SerialException`（如设备被拔出），emit `error_occurred` 信号并退出循环。SerialManager 收到信号后调用 `close()` 清理资源。

#### 5.2 main_window.py — 主窗口

**Splitter 布局权重分配**

```python
splitter.setStretchFactor(0, 0)   # config: 固定
splitter.setStretchFactor(1, 2)   # RX: 较大
splitter.setStretchFactor(2, 1)   # TX: 较小
splitter.setStretchFactor(3, 1)   # send: 较小
```

RX 数据区获得最多的拉伸空间，因为接收数据是主要关注内容。配置面板固定高度。

**关闭时的清理顺序**

```python
def closeEvent(self, event):
    if self._manager.is_open:
        self._manager.close()  # 停止线程 → 关闭串口
    event.accept()
```

确保线程先停止，再销毁窗口。否则 Qt 可能报 "QThread destroyed while still running" 警告。

---

## 5. 设计反思

### 做得好的

1. **信号/槽解耦** — UI 与业务逻辑通过 Qt 信号连接，不直接依赖
2. **Worker 线程隔离** — 串口 I/O 完全在后台，UI 不卡顿
3. **缓冲刷新** — DisplayWidget 的 50ms 批量刷新避免了高频数据导致的 UI 卡死
4. **严格输入验证** — HEX 输入校验、端口存在检查，防止静默错误

### 可以改进的

1. **DataLogger 集成** — 代码已写好但未接入主窗口，应添加菜单开关
2. **file_io.py 复用** — `main_window._save_received()` 应使用 `utils/file_io.py` 中的通用函数
3. **缺少单元测试** — formatter、crc 模块是纯函数，非常适合写单测
4. **配置持久化** — 用户的端口参数应该在下次启动时恢复（QSettings）
5. **错误恢复** — 设备拔出后应尝试自动重连而不是直接断开

---

## 6. 后续规划

- [ ] 集成 DataLogger — 菜单开关 + 日志文件路径选择
- [ ] 重构文件 I/O 使用 utils/file_io.py
- [ ] 添加 Modbus RTU 协议解析面板
- [ ] QSettings 保存/恢复配置
- [ ] 自动重连机制
- [ ] 插件化协议解析（JSON 配置文件定义数据格式）

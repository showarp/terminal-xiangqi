# 终端象棋（上班摸鱼版）设计文档

**日期**：2026-06-12  
**目标**：做一个可以和朋友联机的终端中国象棋，界面低调，伪装成终端调试输出。

---

## 1. 背景与目标

用户希望在不购买任何服务器/云服务的前提下，与朋友联机下中国象棋。使用场景是“上班摸鱼”，因此界面必须低调，远看应像普通终端日志或调试信息，不能显眼。

关键约束：
- 零成本（不购买服务器、云服务）。
- 双方不在同一局域网。
- 终端运行，不弹窗，不 flashy。
- 看起来像 debug / 服务日志。

---

## 2. 运行方式

一个 Python 程序 `main.py` 同时承担主机（红方）和客户端（黑方）两种角色。

启动菜单：

```
[1] 创建对局（红方）
[2] 加入对局（黑方）
[q] 退出
```

- 选 **1**：启动本地 WebSocket 服务，并通过 `cloudflared tunnel --url ws://localhost:PORT` 暴露到公网。程序捕获 Cloudflare 提供的 URL 并展示，等待黑方加入。
- 选 **2**：提示输入 URL，连接主机。

主机下线则对局中断，这是零成本方案的合理限制。

---

## 3. 终端界面布局

使用 `curses` 分窗布局。整个窗口分为三个区域：

```
┌───────────────────┬──────────────┐
│                   │ 伪装状态栏    │
│     棋盘区         │  conn=ok     │
│   9 列 × 10 行     │  pool=12     │
│                   │  heartbeat   │
├───────────────────┴──────────────┤
│  滚动日志区（伪装 debug）         │
│  INFO move parsed: ...           │
│  DEBUG board hash=0x3f2a...      │
└──────────────────────────────────┘
```

### 3.1 棋盘区

- 尺寸：9 列 × 10 行。
- 棋子使用中文：
  - 红方：`車 馬 相 仕 帥 砲 兵`
  - 黑方：`車 馬 象 士 將 炮 卒`
- 颜色低调：红方使用淡色/灰色属性，黑方使用正常白色，避免大红大黑引起注意。
- 当前选中棋子高亮显示（反色或下划线）。
- 合法落子点用浅色 `.` 或 `+` 标记。
- 棋盘线条使用 ASCII/Unicode 制表符简化绘制。

### 3.2 伪装状态栏

位于棋盘右侧或上方，固定 3-5 行，内容包括：

```
DEBUG conn=established peer=remote
INFO worker-3 heartbeat=ok
DEBUG thread_pool.size=12 queue=0
```

内容循环或随机变化，看起来像服务监控面板。

### 3.3 滚动日志区

位于棋盘下方，每发生事件时追加：

```
INFO  move parsed src=(7,1) dst=(7,4) valid=true
DEBUG board.hash=0x3f2a1c58 state=consistent
INFO  turn=red side=local
```

日志自动滚动，限制最大行数，不会覆盖棋盘区。

---

## 4. 操作方式

- **方向键**：移动光标。
- **回车**：
  1. 光标在己方棋子上：选中该棋子，高亮所有合法落点。
  2. 光标在合法落点上：直接走棋。
- **ESC / q**：退出，返回主菜单或退出程序。
- 非己方回合：输入被忽略，界面提示“等待对方”。

---

## 5. 联机协议（JSON over WebSocket）

使用 `websockets` 库建立 WebSocket 连接。

### 5.1 消息类型

```json
{"type": "join", "side": "black"}
{"type": "move", "from": [7,1], "to": [7,4]}
{"type": "chat", "text": "hello"}
{"type": "sync", "board": "<FEN-like string>", "turn": "red"}
{"type": "error", "message": "illegal move"}
{"type": "disconnect"}
```

### 5.2 流程

1. 主机启动 WebSocket 服务并等待连接。
2. 客户端连接后发送 `join`。
3. 主机回复 `sync`，发送完整棋盘。
4. 双方轮流走棋，发送 `move`。
5. 收到 `move` 后，本地校验合法性；非法则本地拒绝并显示低调错误日志。
6. 任一方断开时，显示连接断开提示。

### 5.3 棋盘状态表示

使用简化 FEN 风格字符串：

```
rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR r
```

- 小写表示黑方，大写表示红方。
- 数字表示连续空格数。
- 末尾 `r` 或 `b` 表示当前回合。

---

## 6. 中国象棋规则

实现完整对弈所需规则：

- **车**：直线移动，不可跨越棋子。
- **马**：日字走法，受“别马腿”限制。
- **炮**：移动时直线；吃子时需隔一个棋子。
- **象/相**：田字走法，不能过河，受“塞象眼”限制。
- **士/仕**：斜向一格，限在九宫内。
- **将/帅**：九宫内直线一格，不能与对方将/帅照面。
- **兵/卒**：过河前只能前进，过河后可横走或前进，不能后退。
- **将军检测**：检测将/帅是否被将军，可选提示。
- **胜负判定**：将死、困毙、认输、对方断线。

暂不做功能：AI 对战、悔棋、计时、残局库、历史记录。

---

## 7. Cloudflare Tunnel 集成

### 7.1 自动模式

程序启动主机模式时：

1. 检查 `cloudflared` 是否在 PATH 中。
2. 启动本地 WebSocket 服务。
3. 调用子进程：
   ```bash
   cloudflared tunnel --url ws://localhost:PORT
   ```
4. 解析 `cloudflared` 输出中的 `https://*.trycloudflare.com` URL。
5. 将 URL 转换为 `wss://*.trycloudflare.com` 并展示给用户。

### 7.2 手动模式

如果 `cloudflared` 未安装：

- 提示用户安装 `cloudflared`。
- 或提供同一局域网直连地址 `ws://<local-ip>:PORT` 作为备用（仅适用于同一网络）。

### 7.3 安全性说明

Cloudflare Tunnel 免费版提供临时公网 URL，适合短时联机。URL 随机生成，不对外公开则难以被扫描到。

---

## 8. 项目结构

```
终端象棋/
├── main.py              # 程序入口，启动菜单
├── ui.py                # curses 界面渲染
├── board.py             # 棋盘数据结构与规则校验
├── game.py              # 对局状态管理
├── network.py           # WebSocket 主机/客户端
├── protocol.py          # JSON 消息序列化/反序列化
├── cloudflare.py        # cloudflared 子进程管理
├── debug.py             # 伪装日志生成器
└── README.md            # 使用说明
```

---

## 9. 依赖

- Python 3.8+
- `websockets`
- `curses`（Python 标准库，Windows 需安装 `windows-curses`）
- `cloudflared`（可选，用于公网联机）

安装命令：

```bash
pip install websockets
# Windows 额外安装
pip install windows-curses
```

---

## 10. 验证方式

1. 本地启动主机，确认 Cloudflare URL 能获取。
2. 同一台机器启动两个终端，一个主机、一个客户端，完成一局对弈。
3. 测试非法走子是否被阻止。
4. 测试断线时界面提示是否正常。
5. 与朋友在不同网络下各启动程序，通过 Cloudflare URL 联机对弈。

---

## 11. 后续可扩展

- 局域网直连模式（不依赖 cloudflared）。
- 历史记录保存。
- 悔棋请求。
- 聊天消息快捷键。
- 观战模式。


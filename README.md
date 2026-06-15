# 终端象棋（上班摸鱼版）

一个零成本、跨网络联机的终端中国象棋。

## 安装

```bash
pip install -r requirements.txt
```

Windows 用户还需要：

```bash
pip install windows-curses
```

安装 Cloudflare Tunnel（用于跨网联机）：

```bash
# macOS
brew install cloudflared

# Linux
# 参见 https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
```

## 使用

### 创建对局（红方）

```bash
python main.py
```

选择 `[1] 创建对局`，程序会输出一个 `wss://...` 的 URL，把 URL 发给朋友。

### 加入对局（黑方）

```bash
python main.py
```

选择 `[2] 加入对局`，粘贴对方发来的 URL。

## 操作

- 方向键移动光标
- 回车选中棋子并走到目标位置
- `q` / ESC 退出

## 注意事项

- 主机下线则对局中断。
- 伪装 debug 信息不会覆盖棋盘。
- 窗口建议至少 24 行 × 70 列。

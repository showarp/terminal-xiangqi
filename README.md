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

### macOS

```bash
brew install cloudflared
```

### Linux

参见官方文档：https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/

### Windows

1. 下载官方可执行文件

   访问 https://github.com/cloudflare/cloudflared/releases/latest，下载 `cloudflared-windows-amd64.exe`。

2. 重命名并放到固定目录

   将下载的文件重命名为 `cloudflared.exe`，放到例如 `C:\tools\` 目录下。

3. 添加到系统 PATH

   - 右键“此电脑” → 属性 → 高级系统设置 → 环境变量
   - 在“系统变量”中找到 `Path`，点击“编辑”
   - 新建一行，输入 `C:\tools`
   - 点击“确定”保存

4. 验证安装

   打开新的 CMD 或 PowerShell，运行：

   ```powershell
   cloudflared --version
   ```

   看到版本号即表示安装成功。

#### 一键 PowerShell 安装（可选）

以管理员身份打开 PowerShell，运行：

```powershell
Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile "$env:TEMP\cloudflared.exe"
New-Item -ItemType Directory -Force -Path "C:\tools"
Move-Item -Path "$env:TEMP\cloudflared.exe" -Destination "C:\tools\cloudflared.exe"
[Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\tools", "User")
```

关闭并重新打开 PowerShell，运行 `cloudflared --version` 验证。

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
- `r` 发送就绪（双方都需按 `r` 才能开始对局）
- `c` 打开聊天输入
- `u` 请求悔棋（每方限 3 次）
- `q` / ESC 退出

## 注意事项

- 双方进入对局后都需要按 `r` 就绪，才能开始走棋。
- 主机下线则对局中断。
- 伪装 debug 信息不会覆盖棋盘。
- 窗口建议至少 26 行 × 80 列。

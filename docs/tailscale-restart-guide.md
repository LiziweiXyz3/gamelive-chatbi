# ChatBI：使用 Tailscale 后，电脑重启后的启动与关闭指南

> 适用场景：本项目使用 Tailscale Funnel，让 Dify 云端访问本机的 FastAPI 查询服务。
>
> 本项目当前固定公网地址为：`https://your-public-api.example.com`

## 先记住这两个角色

| 服务 | 做什么 | 重启电脑后是否需要处理 |
| --- | --- | --- |
| FastAPI | 查询 DuckDB、校验 SQL、生成图表 | **需要重新启动** |
| Tailscale | 让 Dify 能通过公网地址访问你的电脑 | 通常会自动启动，但要检查是否已登录、Funnel 是否仍开启 |

## 一、电脑重启后：推荐启动顺序

### 第 1 步：确认 Tailscale 已启动并登录

1. 查看 Windows 右下角任务栏隐藏图标，找到 Tailscale 图标。
2. 如果图标存在且显示已连接，说明 Tailscale 已经启动。
3. 如果没有图标：在开始菜单搜索并打开 **Tailscale**。
4. 如果提示登录，使用你原来的 Tailscale 账号登录。

也可以打开 PowerShell，执行下面命令检查：

```powershell
& "D:\Tools\Tailscale\tailscale.exe" status
```

看到本机设备状态而不是登录提示，说明 Tailscale 已连接。

### 第 2 步：启动 FastAPI

打开 PowerShell，**先进入项目目录**：

```powershell
cd <项目根目录>
```

再执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1
```

保持这个窗口开启，不要关闭。

FastAPI 服务运行在：

```text
http://127.0.0.1:8000
```

> FastAPI 目前不是 Windows 开机自启动服务，所以电脑重启后，你需要手动执行这一条命令。

### 第 3 步：检查 Tailscale Funnel 是否仍开启

在另一个 PowerShell 窗口执行：

```powershell
& "D:\Tools\Tailscale\tailscale.exe" funnel status
```

正常时应看到类似内容：

```text
https://your-public-api.example.com (Funnel on)
|-- / proxy http://127.0.0.1:8000
```

这代表 Dify 可以通过固定的 Tailscale 地址访问你的 FastAPI。

### 第 4 步：如果 Funnel 没有开启

如果上一步没有显示 `Funnel on`，执行：

```powershell
& "D:\Tools\Tailscale\tailscale.exe" funnel --bg http://127.0.0.1:8000
```

`--bg` 的意思是让 Funnel 在后台持续运行。成功后再次执行：

```powershell
& "D:\Tools\Tailscale\tailscale.exe" funnel status
```

确认出现固定公网地址。

## 二、Dify 中需要保留的配置

Tailscale 地址固定，因此**电脑重启后通常不需要修改 Dify 环境变量**。

确认 Dify 的环境变量为：

```text
chatbi_api_base_url=https://your-public-api.example.com
```

不要修改：

```text
chatbi_api_key
```

如果你之前改成了 Cloudflare 地址，请手动将 `chatbi_api_base_url` 改回上面的 Tailscale 地址，并点击 Dify 的「发布」。

## 三、本地 `.env` 也要改回 Tailscale 地址

`.env` 文件的准确位置是：

```text
<项目根目录>\.env
```

它位于项目的**最外层目录**，与下面这些文件在同一层：

```text
<项目根目录>\README.md
<项目根目录>\pyproject.toml
<项目根目录>\.env
```

在 VS Code 中查找的方法：

1. 先确认你打开的文件夹是 `<项目根目录>`；
2. 查看左侧「资源管理器」最上层的 `CHATBI` 文件列表；
3. 找到名为 `.env` 的文件并点击打开；
4. 如果看不到 `.env`，按 `Ctrl + P`，输入 `.env`，再按回车即可直接打开。

打开 `<项目根目录>\.env` 后，确认这一行是：

```env
CHATBI_PUBLIC_BASE_URL=https://your-public-api.example.com
```

它决定 ChatBI 返回的图表链接使用哪个公网地址。

如果你修改了 `.env`，需要停止并重新启动 FastAPI，修改才会生效。

原因：FastAPI 启动时会读取 `.env` 中的配置；服务已经运行时，即使你保存了文件，它也不会自动读取新地址。

## 四、验证是否全部正常

### 1. 验证本机 FastAPI

浏览器打开：

```text
http://127.0.0.1:8000/api/health
```

出现 `"status":"ok"` 即表示 FastAPI 正常。

### 2. 验证 Tailscale 公网访问

浏览器打开：

```text
https://your-public-api.example.com/api/health
```

同样出现 `"status":"ok"` 即表示 Funnel 已连通。

### 3. 验证 Dify

在 Dify 预览或正式聊天页提问：

```text
最近7天每天的平台收入是多少？
```

正常结果：返回 7 天数据和图表，不出现 `Reached maximum retries`。

## 五、如何手动关闭

### 只关闭 ChatBI 数据服务（FastAPI）

#### 方式一：正常停止（推荐）

在运行 `run.ps1` 的 PowerShell 窗口按：

```text
Ctrl + C
```

看到类似 `Shutting down` 或 `Finished server process` 的提示，说明 FastAPI 已停止。

#### 方式二：找不到原来的 PowerShell 窗口

新开一个 PowerShell，先查询占用 8000 端口的 FastAPI 进程：

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object OwningProcess
```

记下显示的进程号，再执行：

```powershell
Stop-Process -Id 进程号
```

例如进程号显示为 `12345`，则执行：

```powershell
Stop-Process -Id 12345
```

这会停止查询服务。此时 Dify 无法查数据，但 Tailscale 仍可能保持连接。

### 如何重新启动 FastAPI

1. 先按上面任一方式确认旧 FastAPI 已停止；
2. 打开 PowerShell；
3. 先进入项目目录：

```powershell
cd <项目根目录>
```

4. 执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1
```

5. 保持该窗口开启。

如果旧服务没有停止就直接启动，可能会出现「8000 端口已被占用」的提示；此时先回到「方式二」关闭旧进程，再重新执行启动命令。

> 为什么必须先执行 `cd <项目根目录>`：启动脚本内部需要访问项目中的 `.venv\Scripts\python.exe`。如果你直接在 `<任意非项目目录>` 运行脚本，它会错误地去 C 盘寻找 `.venv`，并报“无法将 `.\.venv\Scripts\python.exe` 识别为命令”的错误。

### 关闭对公网的 Funnel 转发

执行：

```powershell
& "D:\Tools\Tailscale\tailscale.exe" funnel reset
```

再检查：

```powershell
& "D:\Tools\Tailscale\tailscale.exe" funnel status
```

确认不再显示 `Funnel on`。

> `funnel reset` 会清除本机当前的 Funnel 配置。下次要重新公开 ChatBI，需要再执行本指南中的「第 4 步」。

### 完全退出 Tailscale

1. 先执行上面的 `funnel reset`，关闭公网转发；
2. 在任务栏右下角找到 Tailscale 图标；
3. 右键后选择 **Exit / 退出**。

完全退出后，Dify 将无法访问本机服务。这是正常现象。

## 六、常见问题

### Dify 显示 `Reached maximum retries`

按顺序检查：

1. FastAPI 的 PowerShell 窗口是否还开着；
2. `http://127.0.0.1:8000/api/health` 是否正常；
3. `tailscale funnel status` 是否显示 `Funnel on`；
4. `https://your-public-api.example.com/api/health` 是否正常；
5. Dify 的 `chatbi_api_base_url` 是否仍是 Tailscale 固定地址；
6. `.env` 中的 `CHATBI_PUBLIC_BASE_URL` 是否仍是同一个 Tailscale 地址。

### FastAPI 启动后图表不显示

检查 `.env` 的：

```env
CHATBI_PUBLIC_BASE_URL=https://your-public-api.example.com
```

修改后要重新启动 FastAPI。

## 安全提醒

- Tailscale Funnel 会把指定服务暴露到公网；
- 保留 `CHATBI_API_KEY`，不要为了省事删除 API Key 校验；
- 不要上传真实公司数据到当前演示项目；
- 不使用 ChatBI 时，建议先关闭 Funnel，再退出 Tailscale。

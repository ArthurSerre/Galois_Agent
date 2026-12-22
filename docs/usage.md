# 安装、运行与模型后端

## 安装和展示

需要 Python 3.11+。Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m mathbranch serve
```

打开 [本地工作台](http://127.0.0.1:8848)，默认加载 Galois 记录。点击分支卡片或移动时间轴即可逐步讲解。安装完成后也可以运行 `Start-Workbench.ps1`。

如需使用交付时的精确依赖版本，先安装 `requirements-lock.txt`，再执行 `pip install -e . --no-deps`。

离线核查、逐步讲解和重建报告：

```powershell
.\.venv\Scripts\python.exe -m mathbranch verify runs/galois-initial
.\.venv\Scripts\python.exe -m mathbranch replay runs/galois-initial --interactive
.\.venv\Scripts\python.exe -m mathbranch report runs/galois-initial
.\.venv\Scripts\python.exe -m pytest -q
```

报告默认使用 Windows 黑体。其他系统可通过 `MATHBRANCH_CJK_FONT` 指定可嵌入的中文 TTF；无此字体时使用 ReportLab 的中文 CID 字体，阅读器可能需要对应字体支持。

## 输入新的数学问题

默认后端调用已安装、已登录的 Codex CLI，沿用 CLI 默认模型，不读取或复制凭证。可用 `--model` 选择本机账户可用的模型。

```powershell
.\.venv\Scripts\python.exe -m mathbranch investigate --problem-file examples/galois.txt --steps 11
.\.venv\Scripts\python.exe -m mathbranch investigate --problem "研究正整数平方和公式，先测试再构造归纳证书" --steps 6
.\.venv\Scripts\python.exe -m mathbranch investigate --problem-file examples/general-linear.txt --steps 3
```

也支持 Chat Completions API；默认使用 JSON Schema，DeepSeek 官方地址自动使用 JSON Object 模式：

```powershell
$env:OPENAI_API_KEY = "你的密钥"
$env:MATHBRANCH_MODEL = "服务实际支持的模型名"
# 可选：兼容服务的 API 根地址，默认 https://api.openai.com/v1
# $env:MATHBRANCH_API_BASE = "https://your-provider.example/v1"
.\.venv\Scripts\python.exe -m mathbranch investigate --backend api --problem-file examples/galois.txt
# 工作台在线研究也可选择 API
.\.venv\Scripts\python.exe -m mathbranch serve --backend api
```

API 适配器已实现并经本地模拟服务检查；仓库中发布的真实模型研究均使用 Codex CLI，未用真实 API 密钥测试 API 后端。模型失败会明确停止，不会退回伪造的演示动作。CLI 用量按其实际可观测数据记录，内部请求次数与费用未知。

### 接入 DeepSeek

先更新到本仓库最新版，获取 [DeepSeek 开放平台 API Key](https://platform.deepseek.com/)，确保 API 账户余额可用。停止旧工作台（在服务终端按 Ctrl+C），在同一个 PowerShell 窗口设置：

```powershell
$deepseekKey = Read-Host "输入 DeepSeek API Key" -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new("", $deepseekKey).Password
$env:MATHBRANCH_API_BASE = "https://api.deepseek.com"
$env:MATHBRANCH_MODEL = "deepseek-flash"
$env:MATHBRANCH_API_FORMAT = "auto"
.\.venv\Scripts\python.exe -m mathbranch serve --backend api
```

浏览器打开 http://127.0.0.1:8848，输入问题并点击“启动新研究”。终端应显示 `backend=api`。此时模型请求发送给 DeepSeek；`OPENAI_API_KEY` 仅是兼容接口沿用的变量名，不需要 OpenAI 账号或 Codex 登录。

这些变量只对当前终端及其启动的程序有效。关闭终端后，需要重新设置。旧的 `Start-Workbench.ps1` 使用默认 Codex 后端，接入 DeepSeek 时请使用上面的 `--backend api` 命令。

模型名与接口参照 [DeepSeek 官方快速开始](https://api-docs.deepseek.com/)。程序为官方域名自动选择 [JSON Object 输出](https://api-docs.deepseek.com/guides/json_mode/)，在提示中提供完整行动结构，并继续由宿主验证字段及执行工具；它不等于服务端严格 JSON Schema 验证。其他兼容服务也可手动设置 `MATHBRANCH_API_FORMAT=json_object`。

默认显式关闭 DeepSeek thinking 模式，单次输出上限 8192 tokens，便于先验证连通与流程。若要启用，可在启动服务前设置 `$env:MATHBRANCH_DEEPSEEK_THINKING="enabled"`，此时单次输出上限为 16384 tokens，调用可能更慢、费用更高；内部 reasoning_content 不写入公开记录。公开决策摘要和迭代展示在两种模式下都保留。

常见错误：HTTP 401 检查 API Key；402 检查 API 余额；429 稍后重试或降低频率；400 检查模型名和输出格式。接入适配已用本地模拟服务检查，未使用真实 DeepSeek 密钥执行收费调用。


已有安装更新时，在项目目录执行 git pull --ff-only，然后停止并重启服务。

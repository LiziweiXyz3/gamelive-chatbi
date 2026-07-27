$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -e ".[dev]"
Copy-Item ".env.example" ".env" -ErrorAction SilentlyContinue
& ".\.venv\Scripts\python.exe" "scripts\init_database.py"

Write-Host "安装完成。运行 scripts\run.ps1 启动服务。"

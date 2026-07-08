# TestHub 发布打包脚本（排除敏感/运行时文件）
param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
    [string]$OutputDir = ''
)

$ErrorActionPreference = 'Stop'
$dateTag = Get-Date -Format 'yyyyMMdd_HHmm'
if (-not $OutputDir) {
    $OutputDir = Join-Path $ProjectRoot 'release'
}
$staging = Join-Path $OutputDir "_staging_$dateTag"
$zipPath = Join-Path $OutputDir "testhub_deploy_$dateTag.zip"

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
New-Item -ItemType Directory -Force -Path $staging | Out-Null

$excludeDirs = @(
    'venv', '.venv', 'node_modules', '__pycache__', '.git', '.idea', '.vscode',
    '.cursor', '.claude', '.trae', '.pytest_cache', 'release', 'frontend\dist',
    'media\ai_recording', 'media\allure-static', 'media\requirement_docs',
    'media\testcase_imports', 'media\testcase_import_failures',
    'media\api-testing\allure-results', 'media\api-testing\allure-reports',
    'media\api-testing\allure-static', 'media\app-automation\allure-results',
    'media\app-automation\allure-reports', 'media\app-automation\screenshots',
    'media\recording_proxy', 'media\ai_browser_profile', 'static_files\img'
)

$excludeFiles = @('.env', '*.pyc', '*.pyo', '*.sql', '*.log', '*.bak', '备注笔记.txt')

$xd = ($excludeDirs | ForEach-Object { "/XD"; (Join-Path $ProjectRoot $_) }) -join ' '
$xf = ($excludeFiles | ForEach-Object { "/XF"; $_ }) -join ' '

$robocopyArgs = @(
    $ProjectRoot, $staging,
    '/MIR', '/NFL', '/NDL', '/NJH', '/NJS', '/NC', '/NS', '/NP'
)
foreach ($d in $excludeDirs) {
    $robocopyArgs += '/XD'
    $robocopyArgs += (Join-Path $ProjectRoot $d)
}
foreach ($f in $excludeFiles) {
    $robocopyArgs += '/XF'
    $robocopyArgs += $f
}

& robocopy @robocopyArgs | Out-Null
# robocopy exit codes 0-7 are success
if ($LASTEXITCODE -gt 7) {
    throw "robocopy failed with exit code $LASTEXITCODE"
}

# 清空 logs 下运行时日志，保留目录结构
$logsPath = Join-Path $staging 'logs'
if (Test-Path $logsPath) {
    Get-ChildItem $logsPath -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -ne '.gitkeep' } |
        Remove-Item -Force -ErrorAction SilentlyContinue
}

# 附带运维说明
$readme = @"
TestHub 部署包
生成时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')

【本包已排除】
- .env（含密钥，运维需在服务器自行 cp .env.example .env 后填写）
- venv / node_modules / __pycache__ / .git
- logs 运行时日志、media 下运行时产物
- *.sql 数据库备份

【本包已包含】
- 全部源代码与 apps/*/migrations/（数据库表结构由 migrate 自动创建）
- .env.example、docs/DOCKER_DEPLOY.md

【首次部署（空库）】
1. 创建 MySQL 空库，配置 .env 中 DB_*
2. pip install -r requirements.txt && cd frontend && npm install && npm run build
3. python manage.py migrate
4. python manage.py createsuperuser
5. （可选）python manage.py init_ai_platform_configs --username admin
   需先在 .env 配置 OPENROUTER_API_KEY，或在页面配置中心填写 AI Key

【不打包数据库的影响】
- 表结构：无影响，migrate 会根据 migrations 自动建表/升级
- 业务数据：新环境为空，需重新建用户、项目、AI 配置、测试用例等
- 若需迁移现有数据：单独 mysqldump 备份，在目标库恢复（与代码包分开保管）

详见 docs/DOCKER_DEPLOY.md
"@
Set-Content -Path (Join-Path $staging 'DEPLOY_README.txt') -Value $readme -Encoding UTF8

if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Compress-Archive -Path (Join-Path $staging '*') -DestinationPath $zipPath -CompressionLevel Fastest

# 异步清理 staging，避免大目录删除阻塞
$stagingToRemove = $staging
Start-Job -ScriptBlock {
    param($p)
    Start-Sleep -Seconds 2
    if (Test-Path $p) { Remove-Item $p -Recurse -Force -ErrorAction SilentlyContinue }
} -ArgumentList $stagingToRemove | Out-Null

$sizeMb = [math]::Round((Get-Item $zipPath).Length / 1MB, 2)
Write-Host "OK: $zipPath ($sizeMb MB)"

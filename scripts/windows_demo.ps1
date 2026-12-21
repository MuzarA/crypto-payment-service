# Запуск финального проекта на Windows одним двойным кликом (через .bat рядом).
#   windows_demo.ps1 start  — запустить сервис и открыть кабинет магазина в браузере
#   windows_demo.ps1 tests  — запустить Selenium-тесты с видимым окном Chrome
#
# Если скрипт лежит в папке scripts/ проекта, используется этот проект.
# Иначе проект скачивается с GitHub в %USERPROFILE%\crypto-payment-service-final.
# Docker и Bitcoin Core не нужны: используется имитация кошелька (WALLET_BACKEND=fake).

param([ValidateSet("start", "tests")][string]$Mode = "start")

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$LogFile = Join-Path $PSScriptRoot "last_run_log.txt"
try { Start-Transcript -Path $LogFile -Force | Out-Null } catch {}

function Step($text) { Write-Host ""; Write-Host "=== $text ===" -ForegroundColor Cyan }
function Done($code) {
    try { Stop-Transcript | Out-Null } catch {}
    Write-Host ""
    Read-Host "Нажмите Enter, чтобы закрыть окно"
    exit $code
}
function Fail($text) { Write-Host ""; Write-Host $text -ForegroundColor Red; Done 1 }

# ---------- 1. Python ----------
Step "1/3 Проверяю Python"
function Test-Python($exe, $prefix) {
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $false }
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { $ver = & $exe @prefix --version 2>&1 } catch { $ver = "" } finally { $ErrorActionPreference = $old }
    if ("$ver" -match "Python 3\.(\d+)" -and [int]$Matches[1] -ge 10) { Write-Host "Найден $ver"; return $true }
    return $false
}
function Find-Python {
    if (Test-Python "py" @("-3")) { $script:PyExe = "py"; $script:PyPrefix = @("-3"); return $true }
    if (Test-Python "python" @()) { $script:PyExe = "python"; $script:PyPrefix = @(); return $true }
    return $false
}
$PyExe = $null; $PyPrefix = @()
if (-not (Find-Python)) {
    Write-Host "Python 3.10+ не найден. Устанавливаю Python 3.12 только для текущего пользователя (без прав администратора)..." -ForegroundColor Yellow
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
    }
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not (Find-Python)) {
        try {
            Write-Host "Скачиваю установщик Python с python.org..."
            $inst = Join-Path $env:TEMP "python-3.12.8-amd64.exe"
            Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe" -OutFile $inst
            Write-Host "Устанавливаю (1-2 минуты)..."
            Start-Process -FilePath $inst -ArgumentList @("/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_test=0") -Wait
        } catch { Write-Host "Не удалось скачать или установить Python: $_" -ForegroundColor Red }
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
        $localPy = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312"
        if (Test-Path (Join-Path $localPy "python.exe")) { $env:Path = "$localPy;" + $env:Path }
    }
    $ErrorActionPreference = $old
    if (-not (Find-Python)) {
        Fail "Не удалось установить Python. Установите его с https://www.python.org/downloads/ (галочка 'Add python.exe to PATH') и запустите этот файл ещё раз."
    }
}

# ---------- 2. Проект ----------
Step "2/3 Готовлю проект"
$repoRoot = Split-Path $PSScriptRoot -Parent
if (Test-Path (Join-Path $repoRoot "app\main.py")) {
    $Proj = $repoRoot
    Write-Host "Использую проект: $Proj"
} else {
    $Root = Join-Path $env:USERPROFILE "crypto-payment-service-final"
    $Proj = Join-Path $Root "crypto-payment-service-main"
    New-Item -ItemType Directory -Force -Path $Root | Out-Null
    try {
        Write-Host "Скачиваю свежую версию с GitHub..."
        $zip = Join-Path $Root "project.zip"
        Invoke-WebRequest -UseBasicParsing "https://github.com/MuzarA/crypto-payment-service/archive/refs/heads/main.zip" -OutFile $zip
        Expand-Archive -Force $zip -DestinationPath $Root
        Remove-Item $zip -Force
    } catch {
        if (-not (Test-Path (Join-Path $Proj "app\main.py"))) { Fail "Не удалось скачать проект: $_" }
        Write-Host "Нет связи с GitHub, использую уже скачанную версию." -ForegroundColor Yellow
    }
    Write-Host "Проект: $Proj"
}

$Venv = Join-Path $Proj ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"
$old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
if (-not (Test-Path $Py)) {
    Write-Host "Создаю виртуальное окружение (.venv)..."
    & $PyExe @PyPrefix -m venv $Venv
}
Write-Host "Устанавливаю зависимости (первый раз это 1-2 минуты)..."
& $Py -m pip install --disable-pip-version-check -q -r (Join-Path $Proj "requirements-ui.txt")
$pipCode = $LASTEXITCODE
$ErrorActionPreference = $old
if ($pipCode -ne 0) { Fail "Не удалось установить зависимости (pip, код $pipCode). Пришлите этот текст." }
Write-Host "Зависимости установлены." -ForegroundColor Green

Set-Location $Proj

# ---------- 3. Запуск ----------
if ($Mode -eq "tests") {
    Step "3/3 Selenium-тесты (откроется Chrome и сам пройдёт все сценарии)"
    $env:HEADLESS = "0"
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $Py -m pytest ui_tests -v -p no:cacheprovider
    $code = $LASTEXITCODE
    $ErrorActionPreference = $old
    if ($code -eq 0) { Write-Host "`nВСЕ ТЕСТЫ ПРОШЛИ" -ForegroundColor Green }
    else { Write-Host "`nЕсть упавшие тесты. Скриншоты: $Proj\ui_tests\screenshots" -ForegroundColor Red }
    Done $code
}

Step "3/3 Запускаю сервис"
$port = 8000
while (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { $port++ }
$env:WALLET_BACKEND = "fake"
$env:MERCHANT_API_KEYS = "demo-shop:demo-key,another-shop:another-key"
$env:DB_PATH = Join-Path $Proj "demo_payments.db"
Remove-Item $env:DB_PATH -ErrorAction SilentlyContinue   # каждый показ с чистой базой

$srv = Start-Process -FilePath $Py -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$port") `
    -WorkingDirectory $Proj -NoNewWindow -PassThru
$url = "http://127.0.0.1:$port"
$up = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 500
    if ($srv.HasExited) { break }
    try { if ((Invoke-WebRequest -UseBasicParsing "$url/health" -TimeoutSec 2).StatusCode -eq 200) { $up = $true; break } } catch {}
}
if (-not $up) { Fail "Сервис не запустился. Пришлите текст выше." }

Start-Process "$url/"
Write-Host ""
Write-Host "Сервис работает: $url/" -ForegroundColor Green
Write-Host "  API-ключ магазина:  demo-key   (второй магазин: another-key)"
Write-Host "  Клиенты:  alice = 1 BTC (успех),  bob = 0.001 BTC (не хватает денег),  carol = нет кошелька"
Write-Host "  Swagger:  $url/docs"
Write-Host ""
Write-Host "Не закрывайте это окно, пока идёт показ." -ForegroundColor Yellow
try { Stop-Transcript | Out-Null } catch {}
Read-Host "Нажмите Enter, чтобы остановить сервис"
Stop-Process -Id $srv.Id -Force -ErrorAction SilentlyContinue

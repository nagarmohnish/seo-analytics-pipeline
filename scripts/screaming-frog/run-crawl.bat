@echo off
REM Screaming Frog Integration Script for SEO Analytics Pipeline
REM Usage: run-crawl.bat <domain> <base_url> [max_urls]

if "%1"=="" (
    echo Usage: run-crawl.bat ^<domain^> ^<base_url^> [max_urls]
    echo Example: run-crawl.bat www.hothardware.com https://www.hothardware.com 500
    exit /b 1
)

set DOMAIN=%1
set BASE_URL=%2
set MAX_URLS=%3
if "%MAX_URLS%"=="" set MAX_URLS=500

set TIMESTAMP=%date:~-4%_%date:~3,2%_%date:~0,2%_%time:~0,2%_%time:~3,2%_%time:~6,2%
set TIMESTAMP=%TIMESTAMP::=%
set TIMESTAMP=%TIMESTAMP: =%
set OUTPUT_DIR=%~dp0..\..\data\sf-exports\%DOMAIN%_%TIMESTAMP%
set SF_PATH="C:\Program Files (x86)\Screaming Frog SEO Spider\ScreamingFrogSEOSpider.exe"

echo ================================================
echo SEO Analytics Pipeline - Screaming Frog Crawl
echo ================================================
echo Domain: %DOMAIN%
echo URL: %BASE_URL%
echo Max URLs: %MAX_URLS%
echo Output: %OUTPUT_DIR%
echo ================================================

REM Create output directory
mkdir "%OUTPUT_DIR%" 2>nul

REM Check Screaming Frog installation
if not exist %SF_PATH% (
    echo ERROR: Screaming Frog not found at %SF_PATH%
    echo Please install Screaming Frog SEO Spider
    pause
    exit /b 1
)

echo Starting Screaming Frog crawl...
echo Please wait, this may take several minutes...

REM Run Screaming Frog
%SF_PATH% ^
    --crawl "%BASE_URL%" ^
    --headless ^
    --output-folder "%OUTPUT_DIR%" ^
    --export-tabs "Internal:All,Images:All,External:All,Response Codes:All" ^
    --export-format csv ^
    --max-crawl-depth 5 ^
    --max-external-links %MAX_URLS% ^
    --bulk-export

if %errorlevel% neq 0 (
    echo ERROR: Screaming Frog crawl failed with error %errorlevel%
    echo Check your URL and internet connection
    pause
    exit /b 1
)

echo ================================================
echo Crawl completed successfully!
echo ================================================
echo Output directory: %OUTPUT_DIR%

REM List generated files
echo Generated files:
dir "%OUTPUT_DIR%\*.csv" /b 2>nul

echo ================================================
echo Next Steps:
echo 1. Process the results with:
echo    python scripts\sf_processor.py "%OUTPUT_DIR%\internal_all.csv" %DOMAIN%
echo 2. View results in pgAdmin or Airflow dashboard
echo ================================================

pause
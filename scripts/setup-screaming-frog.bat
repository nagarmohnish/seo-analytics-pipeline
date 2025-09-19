@echo off
echo Setting up Screaming Frog integration...

REM Check if Screaming Frog is installed
set SF_PATH="C:\Program Files (x86)\Screaming Frog SEO Spider\ScreamingFrogSEOSpider.exe"

if not exist %SF_PATH% (
    echo WARNING: Screaming Frog not found at %SF_PATH%
    echo Please download and install from: https://www.screamingfrog.co.uk/seo-spider/
    echo.
)

REM Install Python dependencies
echo Installing Python dependencies...
pip install pandas psycopg2-binary pathlib

REM Create required directories
echo Creating directories...
mkdir data\sf-exports 2>nul
mkdir data\sf-commands 2>nul

REM Test database connection
echo Testing database connection...
python -c "
import psycopg2
try:
    conn = psycopg2.connect(host='localhost', port=5433, database='seo_analytics', user='seo_user', password='SecurePass123!')
    print('Database connection: SUCCESS')
    conn.close()
except Exception as e:
    print(f'Database connection: FAILED - {e}')
"

echo.
echo Setup completed!
echo.
echo Usage:
echo 1. Crawl a website: scripts\screaming-frog\run-crawl.bat www.example.com https://www.example.com
echo 2. Process results: python scripts\sf_processor.py data\sf-exports\[export_folder]\internal_all.csv www.example.com
echo.
pause
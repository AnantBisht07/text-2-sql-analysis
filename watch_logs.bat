@echo off
REM Watch container logs for Gmail sync activity

echo ==================================================
echo WATCHING TEXT2SQL-APP LOGS
echo ==================================================
echo.
echo Press Ctrl+C to stop
echo.

docker-compose -f docker-compose.yml logs -f --tail=100 text2sql-app | findstr /I "Gmail MCP Fetcher Step Sync"

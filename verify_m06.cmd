@echo off
setlocal
cd /d "%~dp0"
set "PY=C:\Python312\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m unittest apps.api.tests.test_m06_recovery_bridge apps.api.tests.test_m06_recovery_routes -v || exit /b 1
"%PY%" -m unittest discover -s apps/api/tests -q || exit /b 1
"%PY%" -m unittest discover -s services/indexer/tests -q || exit /b 1
"%PY%" -m unittest discover -s services/patcher/tests -q || exit /b 1
call verify_m05_pipe.cmd || exit /b 1
echo M06_OFFLINE_VERIFICATION_PASSED
exit /b 0

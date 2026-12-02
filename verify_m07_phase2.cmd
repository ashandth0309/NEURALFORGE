@echo off
setlocal
python -m unittest benchmarks.tests.test_real_repo_benchmark -v
if errorlevel 1 exit /b 1
python -m unittest benchmarks.tests.test_benchmark -q
if errorlevel 1 exit /b 1
python -m unittest discover -s services/indexer/tests -p "test_*.py" -q
if errorlevel 1 exit /b 1
echo M07_PHASE2_RUNNER_VERIFIED_REAL_REPO_SCORES_PENDING
endlocal

@echo off
setlocal
python -m unittest benchmarks.tests.test_benchmark -v
if errorlevel 1 exit /b 1
python -m benchmarks.run_benchmark --repetitions 20
if errorlevel 1 exit /b 1
python -m unittest discover -s apps/api/tests -p "test_*.py" -q
if errorlevel 1 exit /b 1
python -m unittest discover -s services/indexer/tests -p "test_*.py" -q
if errorlevel 1 exit /b 1
echo M07_SYNTHETIC_BENCHMARK_VERIFICATION_PASSED
endlocal

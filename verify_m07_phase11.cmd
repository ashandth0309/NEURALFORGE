@echo off
setlocal
python -m unittest benchmarks.tests.test_phase11_holdout -v
if errorlevel 1 exit /b 1
python -m unittest benchmarks.tests.test_phase10_windows_utf8 benchmarks.tests.test_phase10_ast_retrieval -q
if errorlevel 1 exit /b 1
echo M07_PHASE11_EXTERNAL_VALIDATION_TESTS_PASSED_SCORES_PENDING

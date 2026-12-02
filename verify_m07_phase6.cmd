@echo off
setlocal
python -m unittest benchmarks.tests.test_phase6_zod_evaluate -v
if errorlevel 1 exit /b 1
python -m unittest benchmarks.tests.test_phase5_zod_cases benchmarks.tests.test_phase4_candidates benchmarks.tests.test_phase3_curator benchmarks.tests.test_real_repo_benchmark benchmarks.tests.test_benchmark
if errorlevel 1 exit /b 1
echo M07_PHASE6_PREPARATION_TESTS_PASSED_REAL_SCORES_PENDING

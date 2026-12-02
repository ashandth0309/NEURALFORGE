@echo off
setlocal
python -m unittest benchmarks.tests.test_phase5_zod_cases benchmarks.tests.test_phase4_candidates benchmarks.tests.test_phase3_curator benchmarks.tests.test_real_repo_benchmark benchmarks.tests.test_benchmark
if errorlevel 1 (echo M07_PHASE5_TEST_FAILED & exit /b 1)
echo M07_PHASE5_CURATION_TOOL_VERIFIED_REAL_ZOD_SCORES_PENDING

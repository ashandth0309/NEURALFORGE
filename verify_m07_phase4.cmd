@echo off
setlocal
python -m unittest benchmarks.tests.test_phase4_candidates -v || exit /b 1
python -m unittest benchmarks.tests.test_phase3_curator -q || exit /b 1
python -m unittest benchmarks.tests.test_real_repo_benchmark -q || exit /b 1
python -m unittest benchmarks.tests.test_benchmark -q || exit /b 1
echo M07_PHASE4_DISCOVERY_VERIFIED_REAL_BUG_SCORES_PENDING

@echo off
setlocal
python -m unittest benchmarks.tests.test_phase8_diagnostics -q || exit /b 1
python -m unittest benchmarks.tests.test_phase7_hybrid -q || exit /b 1
python -m unittest benchmarks.tests.test_phase6_zod_evaluate -q || exit /b 1
python -m unittest benchmarks.tests.test_phase5_zod_cases -q || exit /b 1
python -m unittest benchmarks.tests.test_phase4_candidates -q || exit /b 1
python -m unittest benchmarks.tests.test_phase3_curator -q || exit /b 1
python -m unittest benchmarks.tests.test_real_repo_benchmark -q || exit /b 1
python -m unittest benchmarks.tests.test_benchmark -q || exit /b 1
python -m unittest services.indexer.tests.test_retrieval -q || exit /b 1
echo M07_PHASE8_DIAGNOSTICS_TESTS_PASSED_REAL_ZOD_DIAGNOSTICS_PENDING

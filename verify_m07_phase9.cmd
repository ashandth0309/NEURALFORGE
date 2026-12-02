@echo off
setlocal
python -m unittest benchmarks.tests.test_phase9_locality -v || exit /b 1
python -m unittest benchmarks.tests.test_phase8_diagnostics benchmarks.tests.test_phase7_hybrid benchmarks.tests.test_phase6_zod_evaluate benchmarks.tests.test_phase5_zod_cases benchmarks.tests.test_phase4_candidates benchmarks.tests.test_phase3_curator benchmarks.tests.test_real_repo_benchmark benchmarks.tests.test_benchmark services.indexer.tests.test_retrieval -q || exit /b 1
echo M07_PHASE9_LOCALITY_RANKER_TESTS_PASSED

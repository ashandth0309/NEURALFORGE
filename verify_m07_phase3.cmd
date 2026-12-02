@echo off
setlocal
python -m unittest benchmarks.tests.test_phase3_curator -v || exit /b 1
python -m unittest benchmarks.tests.test_real_repo_benchmark -q || exit /b 1
python -m unittest benchmarks.tests.test_benchmark -q || exit /b 1
python -m unittest discover -s services/indexer/tests -p "test_*.py" -q || exit /b 1
echo M07_PHASE3_CURATION_PIPELINE_VERIFIED_REAL_BUG_SCORES_PENDING

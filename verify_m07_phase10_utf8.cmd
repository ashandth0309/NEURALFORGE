@echo off
python -m unittest benchmarks.tests.test_phase10_windows_utf8 benchmarks.tests.test_phase10_ast_retrieval -v || exit /b 1
echo M07_PHASE10_WINDOWS_UTF8_FIX_TESTS_PASSED

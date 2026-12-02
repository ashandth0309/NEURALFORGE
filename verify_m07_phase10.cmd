@echo off
setlocal
if not exist "apps\web\node_modules\typescript\lib\typescript.js" (
  echo M07_PHASE10_TYPESCRIPT_DEPENDENCY_MISSING
  echo Run: cd apps\web ^&^& npm ci ^&^& cd ..\..
  exit /b 2
)
node -e "require('./apps/web/scripts/m07_ast_spans.cjs').extract('a.ts','const a = 1')" || exit /b 1
python -m unittest benchmarks.tests.test_phase10_ast_retrieval -v || exit /b 1
python -m unittest benchmarks.tests.test_phase9_locality benchmarks.tests.test_phase8_diagnostics benchmarks.tests.test_phase7_hybrid benchmarks.tests.test_phase6_zod_evaluate benchmarks.tests.test_phase5_zod_cases benchmarks.tests.test_phase4_candidates benchmarks.tests.test_phase3_curator benchmarks.tests.test_real_repo_benchmark benchmarks.tests.test_benchmark services.indexer.tests.test_retrieval -q || exit /b 1
echo M07_PHASE10_AST_RETRIEVAL_TESTS_PASSED_REAL_ZOD_SCORES_PENDING

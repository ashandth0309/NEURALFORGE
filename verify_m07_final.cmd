@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "FAIL=0"
echo =========================================================
echo NEURALFORGE M07 FINAL REGRESSION / RELEASE READINESS
 echo =========================================================
if not exist "apps\web\node_modules\typescript\lib\typescript.js" (
  echo [BLOCKED] Missing TypeScript package. Run: cd apps\web ^&^& npm ci ^&^& cd ..\..
  exit /b 2
)
echo.
echo [1/9] M07 benchmark regression suite...
python -m unittest discover -s benchmarks/tests -p "test_*.py" -q
if errorlevel 1 (echo [FAIL] M07 benchmark tests & set "FAIL=1") else echo [PASS] M07 benchmark tests
echo.
echo [2/9] API regression suite...
python -m unittest discover -s apps/api/tests -p "test_*.py" -q
if errorlevel 1 (echo [FAIL] API tests & set "FAIL=1") else echo [PASS] API tests
echo.
echo [3/9] Indexer regression suite...
python -m unittest discover -s services/indexer/tests -p "test_*.py" -q
if errorlevel 1 (echo [FAIL] Indexer tests & set "FAIL=1") else echo [PASS] Indexer tests
echo.
echo [4/9] Patcher regression suite...
python -m unittest discover -s services/patcher/tests -p "test_*.py" -q
if errorlevel 1 (echo [FAIL] Patcher tests & set "FAIL=1") else echo [PASS] Patcher tests
echo.
echo [5/9] Validator regression suite...
python -m unittest discover -s services/validator/tests -p "test_*.py" -q
if errorlevel 1 (echo [FAIL] Validator tests & set "FAIL=1") else echo [PASS] Validator tests
echo.
echo [6/9] M07 AST parser smoke test...
node -e "const x=require('./apps/web/scripts/m07_ast_spans.cjs').extract('example.ts','const answer = 42'); if(!Array.isArray(x)||!x.length)process.exit(1);"
if errorlevel 1 (echo [FAIL] AST parser & set "FAIL=1") else echo [PASS] AST parser
echo.
echo [7/9] Frontend lint...
pushd apps\web
call npm run lint
if errorlevel 1 (echo [FAIL] Frontend lint & set "FAIL=1") else echo [PASS] Frontend lint
echo.
echo [8/9] Frontend production build...
call npm run build
if errorlevel 1 (echo [FAIL] Frontend build & set "FAIL=1") else echo [PASS] Frontend build
echo.
echo [9/9] npm production dependency audit (HIGH and CRITICAL)...
call npm audit --omit=dev --audit-level=high
if errorlevel 1 (echo [REVIEW REQUIRED] Production dependency security audit & set "FAIL=1") else echo [PASS] Production dependency security audit
popd
echo.
echo ---------------------------------------------------------
echo [INFO] npm FULL dependency audit including dev packages
pushd apps\web
call npm audit --audit-level=high
if errorlevel 1 (echo [REVIEW REQUIRED] Full dependency audit & set "FAIL=1") else echo [PASS] Full dependency audit
popd
echo ---------------------------------------------------------
echo [INFO] Git branch and working tree; NOT staging or pushing
 git branch --show-current
 git status --short
 echo [INFO] Real benchmark JSON remains outside this project:
 echo C:\NF_BENCH\m07_phase10_results\comparison.json
 echo C:\NF_BENCH\m07_phase11_results\comparison.json
if "%FAIL%"=="0" (
  echo M07_FINAL_REGRESSION_AND_AUDIT_PASSED
  exit /b 0
)
echo M07_FINAL_VERIFICATION_REQUIRES_REVIEW
exit /b 1

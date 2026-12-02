# M07 final lint correction

This patch corrects ESLint errors in the CommonJS AST parser only.

Changes:
- Explicitly allow require() syntax in this .cjs file.
- Remove unused `fs` import.
- Replace unused catch binding with `catch {}`.

No ranking, benchmark queries, ground truth, tests, or Git history are altered.
Install over the existing NEURALFORGE tree, then run:

  cd apps\web
  npm run lint
  npm run build
  npm audit --omit=dev --audit-level=high
  npm audit --audit-level=high
  npm explain cross-spawn
  npm audit fix --dry-run
  cd ..\..

The full audit can still flag an existing dev dependency, cross-spawn.
Inspect the dry run before updating lockfiles; do not run `npm audit fix --force`
without reviewing breaking changes. Re-run `verify_m07_final.cmd` after
any dependency update.

Do not stage or push this patch until the security review is complete.

/* M07 AST-only source span extraction. Does not import/execute indexed source. */
/* eslint-disable @typescript-eslint/no-require-imports -- This script is CommonJS (.cjs). */
'use strict';
const ts = require('typescript');
const MAX_BYTES = 1024 * 1024;
const MAX_BATCH_BYTES = 24 * 1024 * 1024;
function extract(filePath, source) {
  if (typeof filePath !== 'string' || !/\.tsx?$/i.test(filePath) ||
      typeof source !== 'string' || Buffer.byteLength(source, 'utf8') > MAX_BYTES) {
    throw Error('Invalid TypeScript input or file exceeds limit');
  }
  const file = ts.createSourceFile(filePath, source, ts.ScriptTarget.Latest, true,
    filePath.toLowerCase().endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  const symbols = [];
  function add(name, kind, node) {
    const start = node.getStart(file);
    const end = node.end;
    const loc = file.getLineAndCharacterOfPosition(start);
    const text = source.slice(start, end);
    symbols.push({name, kind, line: loc.line + 1, start, end, text});
  }
  for (const stmt of file.statements) {
    if (ts.isFunctionDeclaration(stmt)) add(stmt.name?.text ?? 'default', 'function', stmt);
    else if (ts.isClassDeclaration(stmt)) add(stmt.name?.text ?? 'default', 'class', stmt);
    else if (ts.isInterfaceDeclaration(stmt)) add(stmt.name.text, 'interface', stmt);
    else if (ts.isTypeAliasDeclaration(stmt)) add(stmt.name.text, 'type', stmt);
    else if (ts.isEnumDeclaration(stmt)) add(stmt.name.text, 'enum', stmt);
    else if (ts.isVariableStatement(stmt)) {
      for (const decl of stmt.declarationList.declarations) {
        if (ts.isIdentifier(decl.name)) add(decl.name.text, 'variable', decl);
      }
    }
  }
  return symbols;
}
function aliases(path) {
  const m = /(?:^|\/)locales\/([a-z]{2,3}(?:-[A-Za-z0-9]+)?)\.tsx?$/.exec(path);
  if (!m) return [];
  try {
    const display = new Intl.DisplayNames(['en'], {type:'language'});
    const name = display.of(m[1]);
    return name && name.toLowerCase() !== m[1].toLowerCase() ? [name] : [];
  } catch { return []; }
}
function main() {
  const length = Number(process.env.M07_AST_INPUT_LIMIT || MAX_BATCH_BYTES);
  let body = '';
  process.stdin.setEncoding('utf8');
  process.stdin.on('data', chunk => {
    body += chunk;
    if (Buffer.byteLength(body, 'utf8') > Math.min(length,MAX_BATCH_BYTES)) {
      console.error('AST request exceeds batch size'); process.exit(1);
    }
  });
  process.stdin.on('end', () => {
    try {
      const files = JSON.parse(body);
      if (!Array.isArray(files) || files.length > 4000) throw Error('Expected bounded array');
      const out = files.map(f => ({path:f.path, symbols:extract(f.path,f.source), aliases:aliases(f.path)}));
      process.stdout.write(JSON.stringify(out));
    } catch (err) { console.error(String(err.message || err));process.exitCode = 1; }
  });
}
if (require.main === module) main();
module.exports = {extract, aliases};

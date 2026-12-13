#!/usr/bin/env node
'use strict';
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const version = require('../package.json').version;
const args = process.argv.slice(2);
if (['--version', '-v'].includes(args[0])) {
  console.log(version);
  process.exit(0);
}
if (!args.length || args.some(x => ['--help', '-h', 'help'].includes(x))) {
  console.log(`Google Flow MCP ${version} • Windows
  npx @hadukem/google-flow-mcp install                    Codex
  npx @hadukem/google-flow-mcp install --agent claude     Claude Code
  npx @hadukem/google-flow-mcp install --agent both       Ambos
  npx @hadukem/google-flow-mcp install --dry-run          Simular sem alterar arquivos
  npx @hadukem/google-flow-mcp doctor                     Conferir a instalação
  --fonts   Baixar as fontes opcionais do Google Fonts na instalação
  --agent   codex (padrão), claude ou both

Requer Python 3.11+ e Edge. O login é feito depois pelo usuário.
Documentação: https://github.com/hadukemvv-ux/skill-google-flow`);
  process.exit(0);
}
function fail(msg) { console.error(msg); process.exit(1); }
if (process.platform !== 'win32') fail('Esta versão requer Windows.');
for (const [cmd, ...prefix] of [['py', '-3'], ['python'], ['python3']]) {
  const check = spawnSync(cmd, [...prefix, '-I', '-B', '-c',
    'import sys,venv,tomllib;sys.exit(0 if sys.version_info >= (3,11) else 1)'],
    {stdio: 'ignore', timeout: 15000, windowsHide: true});
  if (check.status !== 0) continue;
  const proc = spawnSync(cmd, [...prefix, '-I', '-B', path.join(__dirname, '..', 'installer', 'install.py'), ...args],
    {stdio: 'inherit', windowsHide: true});
  if (proc.error) fail('Não consegui iniciar o instalador Python.');
  process.exit(proc.status ?? 1);
}
fail('Instale o Python 3.11+ com venv e pip, reabra o terminal e repita o comando. Exemplo: winget install -e --id Python.Python.3.12');

import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const backend = fileURLToPath(new URL('../backend/', import.meta.url));
const venv = fileURLToPath(
  new URL(process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python',
    new URL('../backend/', import.meta.url)),
);
const python = process.env.CHIETA_PYTHON || (existsSync(venv) ? venv : 'python');
const subprocess = spawn(
  python,
  ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000'],
  { cwd: backend, stdio: 'inherit' },
);

subprocess.on('error', (error) => {
  console.error(error.message);
  process.exitCode = 1;
});
subprocess.on('exit', (code) => { process.exitCode = code ?? 1; });
process.on('SIGTERM', () => subprocess.kill());
process.on('SIGINT', () => subprocess.kill('SIGINT'));

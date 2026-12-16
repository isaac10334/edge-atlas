import { spawn } from 'node:child_process';
const python = process.env.PYTHON || 'python';
const child = spawn(python, ['scripts/server.py'], { cwd: new URL('..', import.meta.url), stdio: 'inherit' });
child.on('error', error => { console.error(error.message); process.exitCode = 1; });
child.on('exit', code => { process.exitCode = code || 0; });
process.on('SIGINT', () => child.kill('SIGINT'));
process.on('SIGTERM', () => child.kill('SIGTERM'));

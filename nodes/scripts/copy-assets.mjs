import { cpSync, readdirSync } from 'node:fs';
for (const d of readdirSync('nodes')) for (const f of readdirSync(`nodes/${d}`)) if (f.endsWith('.svg')) cpSync(`nodes/${d}/${f}`, `dist/nodes/${d}/${f}`);

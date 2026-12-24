// Lecteur N-Triples (W3C, 2014) : chaque ligne est vérifiée en entier ; une ligne non conforme est signalée, jamais devinée.
import { spawn } from 'node:child_process';
const IRI = '<((?:[^\\x00-\\x20<>"{}|^`\\\\]|\\\\u[0-9A-Fa-f]{4}|\\\\U[0-9A-Fa-f]{8})*)>', BL = '(_:[\\p{L}\\p{N}_][\\p{L}\\p{N}_.\\-\\u00B7]*)', LIT = '"((?:[^"\\\\\\n\\r]|\\\\[tbnrf"\'\\\\]|\\\\u[0-9A-Fa-f]{4}|\\\\U[0-9A-Fa-f]{8})*)"(?:\\^\\^' + IRI + '|@([a-zA-Z]+(?:-[a-zA-Z0-9]+)*))?';
const RE = new RegExp('^[ \\t]*(?:' + IRI + '|' + BL + ')[ \\t]*' + IRI + '[ \\t]*(?:' + IRI + '|' + BL + '|' + LIT + ')[ \\t]*\\.[ \\t]*(?:#.*)?$', 'u');
const ECH = { t: '\t', b: '\b', n: '\n', r: '\r', f: '\f', '"': '"', "'": "'", '\\': '\\' };
export const plat = s => s.length < 13 ? s : Buffer.from(s).toString(); /* copie : ne garde pas le bloc lu en mémoire */
export const clair = s => s.includes('\\') ? s.replace(/\\(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|(.))/g, (_, a, b, c) => a ? String.fromCharCode(parseInt(a, 16)) : b ? String.fromCodePoint(parseInt(b, 16)) : ECH[c]) : plat(s);
export function triplet(l) { const m = RE.exec(l); if (!m) return null; return { s: m[1] ?? m[2], p: m[3], o: m[4] ?? m[5] ?? m[6], lit: m[6] !== undefined, type: m[7] || '', langue: m[8] || '' }; }
export async function lire(zip, suite) { /* zip (contrôle CRC par unzip) ou .nt ; rend { triplets, malFormees, exemples } */
  const p = /\.zip$/.test(zip) ? spawn('unzip', ['-p', zip], { stdio: ['ignore', 'pipe', 'inherit'] }) : spawn(/\.gz$/.test(zip) ? 'gunzip' : 'cat', /\.gz$/.test(zip) ? ['-c', zip] : [zip], { stdio: ['ignore', 'pipe', 'inherit'] }), fin = new Promise(k => p.on('close', k)), d = new TextDecoder('utf-8', { fatal: true }), R = { triplets: 0, malFormees: 0, exemples: [] };
  const une = l => { if (l.endsWith('\r')) l = l.slice(0, -1); if (!l || /^[ \t]*(#|$)/.test(l)) return; const t = triplet(l); if (!t) { R.malFormees++; if (R.exemples.length < 20) R.exemples.push(l.slice(0, 200)); return; } R.triplets++; suite(t); };
  let r = ''; for await (const b of p.stdout) { const L = (r + d.decode(b, { stream: true })).split('\n'); r = L.pop(); for (const l of L) une(l); } r += d.decode(); const c = await fin; if (c) throw new Error('lecture interrompue ou archive abîmée (code ' + c + ')'); if (r) throw new Error('fichier coupé : la dernière ligne n\'est pas terminée'); return R; }

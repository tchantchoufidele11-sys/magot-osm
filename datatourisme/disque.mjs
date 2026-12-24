// Accès disque pour la lecture, et contrôle des empreintes d'une génération.
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto'; import { base } from './lecture.mjs';
export const sha = b => crypto.createHash('sha256').update(b).digest('hex');
export const surDisque = (...dossiers) => async c => { for (const d of dossiers) { const p = path.join(d, c); if (fs.existsSync(p)) return fs.readFileSync(p); } return null; };
export const autour = async (d, la, lo, r, roles, opt) => base(surDisque(d), opt).chercher(la, lo, r, roles);
export const objets = S => [...Object.entries(S.tuiles).flatMap(([g, L]) => L.map(([c, , h]) => 'objets/' + g + '/' + c + '-' + h + '.json')), ...(S.positions ? ['objets/positions/' + S.positions + '.json'] : [])];
export const abimes = (S, ...dossiers) => objets(S).filter(n => { const p = dossiers.map(d => path.join(d, n)).find(q => fs.existsSync(q)); return !p || !sha(fs.readFileSync(p)).startsWith(n.match(/([0-9a-f]{16})\.json$/)[1]); });

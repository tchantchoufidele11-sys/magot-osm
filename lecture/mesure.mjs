// MAGOT-INTERNATIONAL-1, INT-2 — mesure de lecture sur la base pilote réelle. Usage : node mesure.mjs <dossier base/osm/VERSION>
// Pour chaque lieu, rayon et jeu : première page (ce que le voyageur attend) puis lecture complète ; fichiers lus, octets bruts et compressés, temps de calcul.
// Deux façons de lire sont comparées avec le même lecteur : « sans mémoire » (Worker : chaque appel relit ses fichiers) et « avec mémoire » (téléphone : un fichier lu une fois).
import fs from 'node:fs'; import zlib from 'node:zlib'; import { page, tout } from './lecteur.mjs';
const V = process.argv[2];
const LIEUX = [['Saint-Valery-sur-Somme', 50.1869, 1.6283], ['Abbeville', 50.1054, 1.8338], ['Amiens', 49.8942, 2.2957], ['Paris (Châtelet)', 48.8586, 2.3470], ['Lyon', 45.7640, 4.8357], ['Marseille', 43.2965, 5.3698], ['Chamonix', 45.9237, 6.8694], ['Guéret (Creuse)', 46.1687, 1.8714], ['Biarritz', 43.4832, -1.5586], ['Lille', 50.6292, 3.0573],
  ['Bruxelles', 50.8467, 4.3525], ['Bruges', 51.2093, 3.2247], ['Bastogne', 50.0003, 5.7156], ['Genève', 46.2044, 6.1432], ['Bâle', 47.5596, 7.5886], ['Zermatt', 46.0207, 7.7491], ['Zurich', 47.3769, 8.5417]];
const RAYONS = [1, 5, 10, 25, 50];
const gz = new Map(), brut = new Map();
function ctxDe(memoire) {
  const st = { fichiers: 0, octets: 0, gz: 0, msLecture: 0, cache: new Map(), idx: new Map() };
  return { st, index: async jeu => { if (!st.idx.has(jeu)) st.idx.set(jeu, JSON.parse(fs.readFileSync(`${V}/${jeu}/index.json`, 'utf8'))); return st.idx.get(jeu); },
    lireCase: async (jeu, k) => { const cle = jeu + '/' + k; if (memoire && st.cache.has(cle)) return { lignes: st.cache.get(cle), octets: 0 };
      const b = fs.readFileSync(`${V}/${jeu}/${k}.json`); if (!gz.has(cle)) { gz.set(cle, zlib.gzipSync(b).length); brut.set(cle, b.length); }
      const t = performance.now(); const o = JSON.parse(b.toString('utf8')); st.msLecture += performance.now() - t; st.fichiers++; st.octets += b.length; st.gz += gz.get(cle); if (memoire) st.cache.set(cle, o.lignes); return { lignes: o.lignes, octets: b.length }; } };
}
const ko = n => Math.round(n / 1024);
const L = [], R = [];
L.push('jeu | lieu | rayon | PREMIÈRE PAGE : fiches, fichiers, ko bruts, ko compressés, ms | LISTE COMPLÈTE : fiches, pages, fichiers distincts, sans mémoire (lectures, ko compressés, ms), avec mémoire (lectures, ko compressés, ms)');
for (const jeu of ['heb', 'lieux']) for (const [nom, lat, lng] of LIEUX) for (const r of RAYONS) {
  const a = ctxDe(false); let t = performance.now(); const p1 = await page(a, { lat, lng, km: r, jeu }); const ms1 = performance.now() - t;
  const s1 = { n: p1.lignes.length, f: a.st.fichiers, o: a.st.octets, g: a.st.gz, ms: ms1, etat: p1.etat };
  const b = ctxDe(false); t = performance.now(); const Tb = await tout(b, { lat, lng, km: r, jeu }); const msB = performance.now() - t;
  const c = ctxDe(true); t = performance.now(); const Tc = await tout(c, { lat, lng, km: r, jeu }); const msC = performance.now() - t;
  const pireB = Math.max(...Tb.pages.map(p => p.lues.length));
  if (Tb.lignes.length !== Tc.lignes.length || Tb.etat !== Tc.etat) { console.log('ECART entre les deux lectures', jeu, nom, r); process.exit(1); }
  R.push({ jeu, nom, r, s1, n: Tb.lignes.length, pages: Tb.pages.length, distincts: c.st.fichiers, sm: { f: b.st.fichiers, g: b.st.gz, ms: msB, pire: pireB }, am: { f: c.st.fichiers, g: c.st.gz, ms: msC }, etat: Tb.etat });
  L.push(`${jeu} | ${nom} | ${r} km | ${s1.etat} ${s1.n} fiches, ${s1.f} fichiers, ${ko(s1.o)} ko, ${ko(s1.g)} ko, ${ms1.toFixed(1)} ms | ${Tb.lignes.length} fiches, ${Tb.pages.length} pages, ${c.st.fichiers} fichiers | ${b.st.fichiers} lectures (au plus ${pireB} par appel), ${ko(b.st.gz)} ko, ${msB.toFixed(0)} ms | ${c.st.fichiers} lectures, ${ko(c.st.gz)} ko, ${msC.toFixed(0)} ms`);
}
const q = (a, p) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };
const S = ['', '== Résumé =='];
for (const jeu of ['heb', 'lieux']) for (const r of RAYONS) { const X = R.filter(x => x.jeu === jeu && x.r === r);
  S.push(`${jeu} ${r} km — première page : fichiers médiane ${q(X.map(x => x.s1.f), .5)}, maximum ${Math.max(...X.map(x => x.s1.f))} ; compressé médiane ${ko(q(X.map(x => x.s1.g), .5))} ko, maximum ${ko(Math.max(...X.map(x => x.s1.g)))} ko ; calcul médiane ${q(X.map(x => x.s1.ms), .5).toFixed(1)} ms, maximum ${Math.max(...X.map(x => x.s1.ms)).toFixed(1)} ms | liste complète : fiches maximum ${Math.max(...X.map(x => x.n))}, pages maximum ${Math.max(...X.map(x => x.pages))} ; sans mémoire lectures maximum ${Math.max(...X.map(x => x.sm.f))} (pire appel ${Math.max(...X.map(x => x.sm.pire))} fichiers), compressé maximum ${ko(Math.max(...X.map(x => x.sm.g)))} ko ; avec mémoire lectures maximum ${Math.max(...X.map(x => x.am.f))}, compressé maximum ${ko(Math.max(...X.map(x => x.am.g)))} ko`); }
/* poids total de la base, brut et compressé (ce qui circule réellement) */
for (const jeu of ['heb', 'lieux']) { const I = JSON.parse(fs.readFileSync(`${V}/${jeu}/index.json`, 'utf8')); let o = 0, g = 0, gmax = 0; for (const c of I.cases) { const b = fs.readFileSync(`${V}/${jeu}/${c.case}.json`); const z = zlib.gzipSync(b).length; o += b.length; g += z; gmax = Math.max(gmax, z); }
  const ib = fs.readFileSync(`${V}/${jeu}/index.json`); S.push(`base « ${jeu} » : ${I.cases.length} fichiers, ${(o / 1048576).toFixed(1)} Mo bruts, ${(g / 1048576).toFixed(1)} Mo compressés, plus gros fichier compressé ${ko(gmax)} ko ; index ${ko(ib.length)} ko bruts, ${ko(zlib.gzipSync(ib).length)} ko compressés`); }
/* temps de lecture pure d'un fichier (analyse JSON), le poste qui compte pour la limite de 10 ms du Worker gratuit */
{ const I = JSON.parse(fs.readFileSync(`${V}/lieux/index.json`, 'utf8')); const gros = [...I.cases].sort((a, b) => b.octets - a.octets).slice(0, 20); const T = [];
  for (const c of gros) { const s = fs.readFileSync(`${V}/lieux/${c.case}.json`, 'utf8'); let m = Infinity; for (let i = 0; i < 5; i++) { const t = performance.now(); JSON.parse(s); m = Math.min(m, performance.now() - t); } T.push(m); }
  const ib = fs.readFileSync(`${V}/lieux/index.json`, 'utf8'); let mi = Infinity; for (let i = 0; i < 5; i++) { const t = performance.now(); JSON.parse(ib); mi = Math.min(mi, performance.now() - t); }
  S.push(`analyse des 20 plus gros fichiers « lieux » (~300 ko) : médiane ${q(T, .5).toFixed(2)} ms, maximum ${Math.max(...T).toFixed(2)} ms par fichier ; analyse de l'index « lieux » : ${mi.toFixed(2)} ms (machine GitHub, pas un Worker : ordre de grandeur seulement)`); }
console.log(S.join('\n')); console.log(''); console.log(L.join('\n'));

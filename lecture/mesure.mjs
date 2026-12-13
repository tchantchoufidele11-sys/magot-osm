// MAGOT-INTERNATIONAL-1, INT-2 r1 — mesure de lecture sur la base pilote réelle. Usage : node mesure.mjs <dossier base/osm/VERSION>
// A. première page et liste complète, Worker (sans mémoire) et téléphone (mémoire sans plafond, pour référence) ;
// B. téléphone avec la VRAIE mémoire bornée du lecteur : 16, 32, 64, 128 cases, et 64 cases avec plafond de 8 Mo ; rayons jusqu'à 150 km ;
// C. catégories rares (filtre), rayons jusqu'à 150 km.
// Les comptes de fichiers et d'octets sont exacts ; les temps dépendent de la machine (ordre de grandeur).
import fs from 'node:fs'; import zlib from 'node:zlib'; import { page, memoire } from './lecteur.mjs';
const V = process.argv[2];
const LIEUX = [['Saint-Valery-sur-Somme', 50.1869, 1.6283], ['Abbeville', 50.1054, 1.8338], ['Amiens', 49.8942, 2.2957], ['Paris (Châtelet)', 48.8586, 2.3470], ['Lyon', 45.7640, 4.8357], ['Marseille', 43.2965, 5.3698], ['Chamonix', 45.9237, 6.8694], ['Guéret (Creuse)', 46.1687, 1.8714], ['Biarritz', 43.4832, -1.5586], ['Lille', 50.6292, 3.0573],
  ['Bruxelles', 50.8467, 4.3525], ['Bruges', 51.2093, 3.2247], ['Bastogne', 50.0003, 5.7156], ['Genève', 46.2044, 6.1432], ['Bâle', 47.5596, 7.5886], ['Zermatt', 46.0207, 7.7491], ['Zurich', 47.3769, 8.5417]];
const SIX = LIEUX.filter(l => /Saint-Valery|Paris|Lyon|Guéret|Bruxelles|Zurich/.test(l[0]));
const HORS = [['Kehl (Allemagne, face à Strasbourg)', 48.5747, 7.8130], ['Francfort (Allemagne)', 50.1109, 8.6821], ['Vintimille (Italie)', 43.7912, 7.6076], ['Manche, au large', 50.4, 0.3], ['Douvres (Royaume-Uni)', 51.1279, 1.3134]];
const gzT = new Map(), txt = new Map(), IDX = new Map(); let CV = null;
const brut = (jeu, k) => { const cle = jeu + '/' + k; if (!txt.has(cle)) { const b = fs.readFileSync(`${V}/${jeu}/${k}.json`); txt.set(cle, b); gzT.set(cle, zlib.gzipSync(b).length); } return txt.get(cle); };
/* un lecteur de fichiers qui compte : lectures, octets compressés (ce qui circule), temps d'analyse */
function source() { const st = { lectures: 0, gz: 0, brut: 0, msAnalyse: 0 };
  const lire = async (jeu, k) => { const b = brut(jeu, k); const t = performance.now(); const o = JSON.parse(b.toString('utf8')); st.msAnalyse += performance.now() - t; st.lectures++; st.gz += gzT.get(jeu + '/' + k); st.brut += b.length; return { lignes: o.lignes, octets: b.length }; };
  return { st, lire }; }
function ctxDe(lireCase) { return { index: async jeu => { if (!IDX.has(jeu)) IDX.set(jeu, JSON.parse(fs.readFileSync(`${V}/${jeu}/index.json`, 'utf8'))); return IDX.get(jeu); }, couverture: async () => (CV = CV || JSON.parse(fs.readFileSync(`${V}/couverture.json`, 'utf8'))), lireCase }; }
/* enchaîne les appels jusqu'à « assez » de fiches (ou la fin) ; rend fiches, appels, pire nombre de cases lues par un appel, état */
async function suite(ctx, req, assez = Infinity) { let cur = null, n = 0, appels = 0, pire = 0, p;
  for (;;) { p = await page(ctx, Object.assign({}, req, { curseur: cur })); appels++; n += p.lignes.length; pire = Math.max(pire, p.lues.length); if (p.etat !== 'ok' || !p.curseur || n >= assez) break; cur = p.curseur; }
  return { n, appels, pire, etat: p.etat, couverture: p.couverture }; }
const ko = n => Math.round(n / 1024), Mo = n => (n / 1048576).toFixed(1), q = (a, p) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };
const S = [], A = [], B = [], C = [], D = [];

/* ---- A ---- */
A.push('A | jeu | lieu | rayon | couverture | PREMIÈRE PAGE (un appel) : fiches, fichiers, ko compressés, ms | LISTE COMPLÈTE : fiches, appels | Worker sans mémoire : lectures (pire appel), ko compressés, ms | téléphone, mémoire sans plafond : lectures, ko compressés, ms');
const RA = [];
for (const jeu of ['heb', 'lieux']) for (const [nom, lat, lng] of LIEUX) for (const r of [1, 5, 10, 25, 50]) {
  const a = source(); let t = performance.now(); const p1 = await page(ctxDe(a.lire), { lat, lng, km: r, jeu }); const ms1 = performance.now() - t;
  const b = source(); t = performance.now(); const Tb = await suite(ctxDe(b.lire), { lat, lng, km: r, jeu }); const msB = performance.now() - t;
  const c = source(), mc = memoire(c.lire, Infinity); t = performance.now(); const Tc = await suite(ctxDe(mc), { lat, lng, km: r, jeu }); const msC = performance.now() - t;
  if (Tb.n !== Tc.n || Tb.etat !== Tc.etat) { console.log('ECART entre les deux lectures', jeu, nom, r); process.exit(1); }
  RA.push({ jeu, r, f1: a.st.lectures, g1: a.st.gz, ms1, n: Tb.n, appels: Tb.appels, smf: b.st.lectures, smp: Tb.pire, smg: b.st.gz, amf: c.st.lectures, amg: c.st.gz });
  A.push(`A | ${jeu} | ${nom} | ${r} km | ${p1.couverture} | ${p1.etat} ${p1.lignes.length} fiches, ${a.st.lectures} fichiers, ${ko(a.st.gz)} ko, ${ms1.toFixed(1)} ms | ${Tb.n} fiches, ${Tb.appels} appels | ${b.st.lectures} lectures (${Tb.pire}), ${ko(b.st.gz)} ko, ${msB.toFixed(0)} ms | ${c.st.lectures} lectures, ${ko(c.st.gz)} ko, ${msC.toFixed(0)} ms`);
}
S.push('== A. Résumé, 17 lieux ==');
for (const jeu of ['heb', 'lieux']) for (const r of [1, 5, 10, 25, 50]) { const X = RA.filter(x => x.jeu === jeu && x.r === r);
  S.push(`${jeu} ${r} km — première page : fichiers médiane ${q(X.map(x => x.f1), .5)}, maximum ${Math.max(...X.map(x => x.f1))} ; compressé médiane ${ko(q(X.map(x => x.g1), .5))} ko, maximum ${ko(Math.max(...X.map(x => x.g1)))} ko ; calcul médiane ${q(X.map(x => x.ms1), .5).toFixed(1)} ms, maximum ${Math.max(...X.map(x => x.ms1)).toFixed(1)} ms | liste complète : fiches maximum ${Math.max(...X.map(x => x.n))}, appels maximum ${Math.max(...X.map(x => x.appels))} ; Worker sans mémoire : lectures maximum ${Math.max(...X.map(x => x.smf))} (pire appel ${Math.max(...X.map(x => x.smp))} fichiers), ${ko(Math.max(...X.map(x => x.smg)))} ko ; téléphone sans plafond : lectures maximum ${Math.max(...X.map(x => x.amf))}, ${ko(Math.max(...X.map(x => x.amg)))} ko`); }

/* ---- B : mémoire bornée ---- */
const MEM = [['16 cases', 16, Infinity], ['32 cases', 32, Infinity], ['64 cases', 64, Infinity], ['128 cases', 128, Infinity], ['64 cases, plafond 8 Mo', 64, 8 * 1048576], ['sans plafond', Infinity, Infinity]];
B.push('B | jeu | lieu | rayon | fiches | appels | par mémoire : lectures (dont relectures), Mo compressés lus, pic de mémoire en Mo (fichiers bruts), ms');
const RB = [];
for (const jeu of ['heb', 'lieux']) for (const [nom, lat, lng] of SIX) for (const r of [10, 50, 100, 150]) {
  const cols = []; let n0 = null, ap = 0;
  for (const [lib, nc, no] of MEM) { const s = source(), m = memoire(s.lire, nc, no); const t = performance.now(); const T = await suite(ctxDe(m), { lat, lng, km: r, jeu }); const ms = performance.now() - t;
    if (n0 === null) n0 = T.n; else if (n0 !== T.n) { console.log('ECART selon la mémoire', jeu, nom, r, lib, n0, T.n); process.exit(1); } ap = T.appels;
    cols.push(`${lib} : ${m.st.lectures} (${m.st.relectures}), ${Mo(s.st.gz)} Mo, pic ${Mo(m.st.pic)} Mo, ${ms.toFixed(0)} ms`); RB.push({ jeu, r, lib, lect: m.st.lectures, rel: m.st.relectures, gz: s.st.gz, pic: m.st.pic }); }
  B.push(`B | ${jeu} | ${nom} | ${r} km | ${n0} fiches | ${ap} appels | ` + cols.join(' | '));
}
S.push('', '== B. Téléphone, mémoire bornée, LISTE COMPLÈTE sans filtre (pire cas), 6 lieux : maximum par rayon ==');
for (const jeu of ['heb', 'lieux']) for (const r of [10, 50, 100, 150]) S.push(`${jeu} ${r} km — ` + MEM.map(([lib]) => { const X = RB.filter(x => x.jeu === jeu && x.r === r && x.lib === lib); return `${lib} : ${Math.max(...X.map(x => x.lect))} lectures (${Math.max(...X.map(x => x.rel))} relectures), ${Mo(Math.max(...X.map(x => x.gz)))} Mo lus, pic ${Mo(Math.max(...X.map(x => x.pic)))} Mo`; }).join(' | '));

/* ---- C : catégories ---- */
const a1 = (l, k, v) => String(l[6][k] || '').split(';').some(x => x.trim() === v) && !l[14];
const CAT = [['restaurant (courant)', l => a1(l, 'amenity', 'restaurant')], ['musée', l => a1(l, 'tourism', 'museum')], ['cinéma', l => a1(l, 'amenity', 'cinema')], ['point de vue', l => a1(l, 'tourism', 'viewpoint')], ['zoo (rare)', l => a1(l, 'tourism', 'zoo')], ['théâtre', l => a1(l, 'amenity', 'theatre')]];
C.push('C | catégorie | lieu | rayon | JUSQU\'À 400 FICHES : fiches, appels | Worker sans mémoire : lectures (pire appel), ko compressés | téléphone 32 cases : lectures (relectures), ko compressés, pic Mo, ms | LISTE COMPLÈTE, téléphone sans plafond : fiches, appels, lectures, ko compressés');
const RC = [];
for (const [cat, filtre] of CAT) for (const [nom, lat, lng] of SIX) for (const r of [10, 50, 100, 150]) {
  const req = { lat, lng, km: r, jeu: 'lieux', filtre };
  const w = source(); const Tw = await suite(ctxDe(w.lire), req, 400);
  const s = source(), m = memoire(s.lire, 32); const t = performance.now(); const T = await suite(ctxDe(m), req, 400); const ms = performance.now() - t;
  const s2 = source(), m2 = memoire(s2.lire, Infinity); const T2 = await suite(ctxDe(m2), req);
  if (Tw.n !== T.n) { console.log('ECART catégorie', cat, nom, r); process.exit(1); }
  RC.push({ cat, r, n: T.n, appels: T.appels, wl: w.st.lectures, wp: Tw.pire, wg: w.st.gz, l: m.st.lectures, rel: m.st.relectures, g: s.st.gz, ms, n2: T2.n, l2: m2.st.lectures, g2: s2.st.gz });
  C.push(`C | ${cat} | ${nom} | ${r} km | ${T.n} fiches, ${T.appels} appels | ${w.st.lectures} lectures (${Tw.pire}), ${ko(w.st.gz)} ko | ${m.st.lectures} (${m.st.relectures}), ${ko(s.st.gz)} ko, pic ${Mo(m.st.pic)} Mo, ${ms.toFixed(0)} ms | ${T2.n} fiches, ${T2.appels} appels, ${m2.st.lectures}, ${ko(s2.st.gz)} ko`);
}
S.push('', '== C. Catégories, jusqu\'à 400 fiches, 6 lieux : maximum par catégorie et rayon ==');
for (const [cat] of CAT) for (const r of [10, 50, 100, 150]) { const X = RC.filter(x => x.cat === cat && x.r === r);
  S.push(`${cat} ${r} km — fiches ${Math.min(...X.map(x => x.n))} à ${Math.max(...X.map(x => x.n))} ; appels maximum ${Math.max(...X.map(x => x.appels))} ; Worker : ${Math.max(...X.map(x => x.wl))} lectures (pire appel ${Math.max(...X.map(x => x.wp))}), ${ko(Math.max(...X.map(x => x.wg)))} ko ; téléphone 32 cases : ${Math.max(...X.map(x => x.l))} lectures (${Math.max(...X.map(x => x.rel))} relectures), ${ko(Math.max(...X.map(x => x.g)))} ko, ${Math.max(...X.map(x => x.ms)).toFixed(0)} ms ; liste complète : ${Math.max(...X.map(x => x.n2))} fiches, ${Math.max(...X.map(x => x.l2))} lectures, ${ko(Math.max(...X.map(x => x.g2)))} ko`); }

/* ---- D : couverture sur des lieux réels ---- */
D.push('D | lieu | rayon | hébergement : état, couverture, fiches en première page | Explore : état, couverture, fiches en première page');
for (const [nom, lat, lng] of HORS.concat(LIEUX.filter(l => /Genève|Bâle|Lille|Guéret|Saint-Valery/.test(l[0])))) for (const r of [1, 10, 50]) {
  const h = await page(ctxDe(source().lire), { lat, lng, km: r, jeu: 'heb' }), e = await page(ctxDe(source().lire), { lat, lng, km: r, jeu: 'lieux' });
  D.push(`D | ${nom} | ${r} km | ${h.etat}, ${h.couverture}, ${h.lignes.length} | ${e.etat}, ${e.couverture}, ${e.lignes.length}`); }

/* ---- poids ---- */
S.push('', '== Poids de la base ==');
for (const jeu of ['heb', 'lieux']) { const I = IDX.get(jeu); let o = 0, g = 0, gmax = 0; for (const c of I.cases) { const b = brut(jeu, c.case); const z = gzT.get(jeu + '/' + c.case); o += b.length; g += z; gmax = Math.max(gmax, z); }
  const ib = fs.readFileSync(`${V}/${jeu}/index.json`); S.push(`base « ${jeu} » : ${I.cases.length} fichiers, ${Mo(o)} Mo bruts, ${Mo(g)} Mo compressés, plus gros fichier compressé ${ko(gmax)} ko ; index ${ko(ib.length)} ko bruts, ${ko(zlib.gzipSync(ib).length)} ko compressés`); }
{ const cb = fs.readFileSync(`${V}/couverture.json`); const cv = JSON.parse(cb); S.push(`couverture : ${cv.polygones.length} contour(s), ${cv.polygones.reduce((a, R) => a + R.length, 0)} points, ${ko(cb.length)} ko bruts, ${ko(zlib.gzipSync(cb).length)} ko compressés, pays ${cv.pays.join(', ')}`); }
console.log(S.join('\n')); for (const X of [D, A, B, C]) { console.log(''); console.log(X.join('\n')); }

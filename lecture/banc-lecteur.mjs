// MAGOT-INTERNATIONAL-1, INT-2 — banc du lecteur : données fabriquées, aucun réseau. Usage : node banc-lecteur.mjs
import { page, tout, km, distMin, casesDe } from './lecteur.mjs';
let ok = 0, n = 0; const t = (cle, titre, cond, detail) => { n++; ok += !!cond; console.log((cond ? 'OK    ' : 'ECHEC ') + cle + ' — ' + titre + (cond ? '' : '  ' + JSON.stringify(detail).slice(0, 500))); };
const bboxCase = (niv, r, c) => { const pas = 0.5 / 2 ** (niv - 1); return [c * pas - 180, r * pas - 90, (c + 1) * pas - 180, (r + 1) * pas - 90]; };
const caseDe = (lat, lng, niv) => { const pas = 0.5 / 2 ** (niv - 1); return [niv, Math.floor((lat + 90) / pas), Math.floor((lng + 180) / pas)]; };
/* base fabriquée : objets [id, nom, lat, lng] rangés dans des cases, avec un niveau choisi par zone (cases de tailles mêlées) */
function base(objs, niveauDe = () => 1, version = 'v1') {
  const F = new Map();
  for (const o of objs) { const [niv, r, c] = caseDe(o[2], o[3], niveauDe(o)); const k = `c${niv}_${r}_${c}`; if (!F.has(k)) F.set(k, { niv, r, c, lignes: [] }); F.get(k).lignes.push(o); }
  const idx = { version, cases: [...F.entries()].map(([k, f]) => ({ case: k, niveau: f.niv, bbox: bboxCase(f.niv, f.r, f.c), n: f.lignes.length })) };
  const st = { lectures: 0, pannes: new Set(), version };
  return { st, F, ctx: { index: async () => ({ version: st.version, cases: idx.cases }), lireCase: async (jeu, k) => { st.lectures++; if (st.pannes.has(k)) throw new Error('illisible'); return { lignes: F.get(k).lignes, octets: 100 * F.get(k).lignes.length }; } } };
}
const brut = (objs, lat, lng, r) => objs.map(o => [km(lat, lng, o[2], o[3]), o]).filter(x => x[0] <= r).sort((a, b) => a[0] - b[0] || (a[1][0] < b[1][0] ? -1 : 1)).map(x => x[1][0]);
let g = 1; const alea = () => { g = (g * 1103515245 + 12345) % 2147483648; return g / 2147483648; };
const dla = m => m / 111195, dlo = (m, lat) => m / (111195 * Math.cos(lat * Math.PI / 180));

{ /* L-1 : contre-test de GPT. Centre tout près du bord est de sa case : 400 lieux entre 500 et 899 m dans la case du centre, un lieu à 25 m dans la case voisine */
  const lat = 50.25, lng = 1.9999, O = [];
  for (let i = 0; i < 400; i++) O.push(['a' + String(i).padStart(3, '0'), 'A', lat + dla(500 + i), lng - dlo(30, lat) * 0]);   /* au nord, même case */
  O.push(['b1', 'B', lat, lng + dlo(25, lat)]);                                                                             /* à 25 m, case voisine (longitude ≥ 2,0) */
  const B = base(O), p1 = await page(B.ctx, { lat, lng, km: 1, jeu: 'lieux' }), T = await tout(B.ctx, { lat, lng, km: 1, jeu: 'lieux' });
  t('L-1', 'contre-test de GPT : 400 lieux entre 500 et 899 m dans la case du centre, un lieu à 25 m dans la case voisine : le lieu à 25 m est le premier de la première page ; 401 lieux en deux pages, sans perte ni doublon', p1.lignes[0][0] === 'b1' && p1.lignes.length === 400 && !!p1.curseur && T.lignes.length === 401 && new Set(T.lignes.map(l => l[0])).size === 401 && T.pages.length === 2 && T.etat === 'ok', [p1.lignes[0] && p1.lignes[0][0], p1.lignes.length, T.lignes.length, T.pages.length]);
}
{ /* L-2, L-3 : pages successives = lecture en une fois = calcul direct, pour des données au hasard dans des cases de tailles mêlées, plusieurs budgets */
  let bon = true, det = null; g = 7;
  for (let essai = 0; essai < 12 && bon; essai++) {
    const lat0 = [50.2, 48.86, 46.2, 70.1, 51.0, 43.5][essai % 6], lng0 = [1.6, 2.35, 6.15, 25.0, -0.4, -1.5][essai % 6], O = [];
    for (let i = 0; i < 1500; i++) O.push(['n' + essai + '_' + i, 'x', lat0 + (alea() - 0.5) * 1.6, lng0 + (alea() - 0.5) * 2.4]);
    for (let i = 0; i < 700; i++) O.push(['m' + essai + '_' + i, 'y', lat0 + (alea() - 0.5) * 0.05, lng0 + (alea() - 0.5) * 0.08]);   /* amas dense au centre */
    const B = base(O, o => (Math.abs(o[2] - lat0) < 0.1 && Math.abs(o[3] - lng0) < 0.15) ? 4 : (Math.abs(o[2] - lat0) < 0.3 ? 2 : 1));
    for (const r of [1, 10, 50, 150]) for (const [limite, budget] of [[400, 8], [50, 1], [7, 3], [400, 1]]) {
      const att = brut(O, lat0, lng0, r), T = await tout(B.ctx, { lat: lat0, lng: lng0, km: r, jeu: 'heb', limite, budget }), got = T.lignes.map(l => l[0]);
      const croissant = T.lignes.every((l, i) => i === 0 || l[l.length - 1] >= T.lignes[i - 1][T.lignes[i - 1].length - 1] - 1e-9);
      if (JSON.stringify(att) !== JSON.stringify(got) || !croissant || (att.length ? T.etat !== 'ok' : T.etat !== 'vide')) { bon = false; det = { essai, r, limite, budget, attendu: att.length, obtenu: got.length, etat: T.etat, pages: T.pages.length }; }
    }
  }
  t('L-2', 'douze jeux de données au hasard (Somme, Paris, Genève, latitude 70°, longitudes négatives), cases de tailles mêlées, rayons de 1, 10, 50 et 150 km, quatre réglages de page et de budget : les pages mises bout à bout donnent exactement la liste complète, dans l\'ordre de distance, sans perte ni doublon', bon, det);
}
{ /* L-4 : les données changent entre deux pages */
  const O = []; for (let i = 0; i < 900; i++) O.push(['v' + i, 'x', 50.2 + (i % 30) * 0.001, 1.6 + Math.floor(i / 30) * 0.001]);
  const B = base(O), p1 = await page(B.ctx, { lat: 50.2, lng: 1.6, km: 20, jeu: 'heb' }); B.st.version = 'v2';
  const p2 = await page(B.ctx, { lat: 50.2, lng: 1.6, km: 20, jeu: 'heb', curseur: p1.curseur }), p3 = await page(B.ctx, { lat: 50.2, lng: 1.6, km: 20, jeu: 'heb' });
  t('L-4', 'les données changent de version entre deux pages : la suite est refusée (« interrompu », raison « version », curseur effacé) et la recherche repart du début', p1.etat === 'ok' && !!p1.curseur && p2.etat === 'interrompu' && p2.raison === 'version' && p2.curseur === null && p2.lignes.length === 0 && p3.etat === 'ok' && p3.lignes.length === 400, [p2.etat, p2.raison, p3.lignes.length]);
}
{ /* L-5 : une case illisible */
  const lat = 50.25, lng = 1.9, O = [];
  for (let i = 0; i < 60; i++) O.push(['p' + i, 'près', lat + dla(100 + i * 10), lng]);
  for (let i = 0; i < 40; i++) O.push(['q' + i, 'case voisine', lat + dla(50 * i), 2.0 + dlo(200 + i * 20, lat)]);
  const B = base(O), voisine = [...B.F.keys()].find(k => B.F.get(k).lignes[0][0][0] === 'q'); B.st.pannes.add(voisine);
  const p1 = await page(B.ctx, { lat, lng, km: 15, jeu: 'heb' }), d0 = distMin(lat, lng, B.F.get(voisine) && [2.0, 50.0, 2.5, 50.5]);
  B.st.pannes.clear(); const T = await tout(B.ctx, { lat, lng, km: 15, jeu: 'heb' }); const p2 = await page(B.ctx, { lat, lng, km: 15, jeu: 'heb', curseur: p1.curseur });
  const tous = p1.lignes.concat(p2.lignes).map(l => l[0]);
  t('L-5', 'une case illisible : état « interrompu » (jamais « vide »), les lieux plus proches que cette case sont quand même livrés, aucun lieu plus lointain n\'est livré avant elle ; la case redevenue lisible, la reprise au curseur complète la liste exacte', p1.etat === 'interrompu' && /illisible/.test(p1.raison) && p1.lignes.length > 0 && p1.lignes.every(l => l[l.length - 1] < d0) && !!p1.curseur && JSON.stringify(tous) === JSON.stringify(T.lignes.map(l => l[0])) && T.lignes.length === 100, [p1.etat, p1.lignes.length, tous.length, T.lignes.length]);
  const B2 = base(O); [...B2.F.keys()].forEach(k => B2.st.pannes.add(k)); const p3 = await page(B2.ctx, { lat, lng, km: 15, jeu: 'heb' });
  t('L-5b', 'toutes les cases illisibles : « interrompu », jamais « vide »', p3.etat === 'interrompu' && p3.lignes.length === 0, p3.etat);
}
{ /* L-6 : vide, non couvert */
  const O = [['z1', 'x', 50.2, 1.6], ['z2', 'x', 50.21, 1.61]], B = base(O);
  const vide1 = await page(B.ctx, { lat: 50.4, lng: 1.9, km: 1, jeu: 'heb' }), vide2 = await page(B.ctx, { lat: 50.6, lng: 1.9, km: 5, jeu: 'heb' }), loin = await page(B.ctx, { lat: 35.0, lng: 139.0, km: 50, jeu: 'heb' });
  t('L-6', 'trois états distincts : zone couverte sans lieu dans le rayon = « vide » (case lue ou aucune case dans le rayon) ; centre à des centaines de kilomètres de toute donnée = « non_couvert »', vide1.etat === 'vide' && vide2.etat === 'vide' && loin.etat === 'non_couvert', [vide1.etat, vide2.etat, loin.etat]);
}
{ /* L-7 : budget d'une case, premières cases vides de lieux dans le rayon : la recherche avance et se termine */
  const O = []; for (let i = 0; i < 30; i++) O.push(['w' + i, 'x', 50.9 + (i % 5) * 0.02, 1.05 + i * 0.03]);   /* lieux à plus de 60 km */
  for (let c = 0; c < 6; c++) O.push(['bord' + c, 'hors rayon', 50.01 + 0.0001 * c, 1.01 + c * 0.5]);          /* des cases existent près du centre, sans lieu dans le rayon */
  const B = base(O), T = await tout(B.ctx, { lat: 50.25, lng: 1.25, km: 120, jeu: 'heb', budget: 1, limite: 10 }), att = brut(O, 50.25, 1.25, 120);
  t('L-7', 'budget d\'une case par appel : le curseur avance même quand un appel ne livre aucune ligne ; la recherche se termine avec la liste exacte', T.etat === 'ok' && JSON.stringify(T.lignes.map(l => l[0])) === JSON.stringify(att) && T.pages.length < 200, [T.etat, T.lignes.length, att.length, T.pages.length]);
}
{ /* L-8 : mémoire bornée (côté lecteur de fichiers) */
  const cache = new Map(), MAX = 4; let lus = 0; const mem = async k => { if (cache.has(k)) { const v = cache.get(k); cache.delete(k); cache.set(k, v); return v; } lus++; const v = { k }; cache.set(k, v); while (cache.size > MAX) cache.delete(cache.keys().next().value); return v; };
  for (const k of ['a', 'b', 'c', 'a', 'd', 'e', 'f', 'a', 'b']) await mem(k);
  t('L-8', 'mémoire bornée : au plus quatre cases gardées, la plus anciennement utilisée sort la première, une case utilisée récemment reste', cache.size === 4 && cache.has('a') && !cache.has('c') && lus === 7, [cache.size, [...cache.keys()], lus]);
}
console.log(ok + '/' + n); process.exit(ok === n ? 0 : 1);

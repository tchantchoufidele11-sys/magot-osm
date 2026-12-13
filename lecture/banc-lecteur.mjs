// MAGOT-INTERNATIONAL-1, INT-2 — banc du lecteur : données fabriquées, aucun réseau. Usage : node banc-lecteur.mjs
import { page, tout, km, distMin, casesDe, memoire, couvertureDe } from './lecteur.mjs';
let ok = 0, n = 0; const t = (cle, titre, cond, detail) => { n++; ok += !!cond; console.log((cond ? 'OK    ' : 'ECHEC ') + cle + ' — ' + titre + (cond ? '' : '  ' + JSON.stringify(detail).slice(0, 500))); };
const bboxCase = (niv, r, c) => { const pas = 0.5 / 2 ** (niv - 1); return [c * pas - 180, r * pas - 90, (c + 1) * pas - 180, (r + 1) * pas - 90]; };
const caseDe = (lat, lng, niv) => { const pas = 0.5 / 2 ** (niv - 1); return [niv, Math.floor((lat + 90) / pas), Math.floor((lng + 180) / pas)]; };
/* base fabriquée : objets [id, nom, lat, lng] rangés dans des cases, avec un niveau choisi par zone (cases de tailles mêlées) */
const MONDE = [[[-180, -90], [180, -90], [180, 90], [-180, 90], [-180, -90]]];
function base(objs, niveauDe = () => 1, version = 'v1', polygones = MONDE) {
  const F = new Map();
  for (const o of objs) { const [niv, r, c] = caseDe(o[2], o[3], niveauDe(o)); const k = `c${niv}_${r}_${c}`; if (!F.has(k)) F.set(k, { niv, r, c, lignes: [] }); F.get(k).lignes.push(o); }
  const idx = { version, cases: [...F.entries()].map(([k, f]) => ({ case: k, niveau: f.niv, bbox: bboxCase(f.niv, f.r, f.c), n: f.lignes.length })) };
  const st = { lectures: 0, pannes: new Set(), version };
  return { st, F, ctx: { couverture: async () => ({ polygones }), index: async () => ({ version: st.version, cases: idx.cases }), lireCase: async (jeu, k, version) => { st.lectures++; if (st.pannes.has(k)) throw new Error('illisible'); const L = st.donnees && st.donnees[version] ? st.donnees[version] : F.get(k).lignes; return { lignes: L, octets: 100 * L.length }; } } };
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
{ /* L-6 : vide, non couvert, couverture partielle — d'après les territoires couverts, pas d'après la présence d'établissements (audit GPT d'INT-2) */
  const terr = [[[1, 49], [3, 49], [3, 51], [1, 51], [1, 49]]];   /* territoire couvert : 1°–3° est, 49°–51° nord */
  const O = [['z1', 'x', 50.2, 1.6], ['z2', 'x', 50.21, 1.61], ['z3', 'bord', 50.0, 1.02]], B = base(O, () => 1, 'v1', terr), q = (lat, lng, r) => page(B.ctx, { lat, lng, km: r, jeu: 'heb' });
  const a = await q(50.4, 1.9, 1), b = await q(49.3, 2.7, 5), c = await q(50.2, 0.9, 5), d = await q(50.0, 0.95, 10), e = await q(50.2, 1.7, 10), f = await q(50.2, 1.6, 60), g = await q(35.0, 139.0, 50);
  t('L-6', 'contre-test de GPT : « vide » et « non couvert » décidés par les territoires réellement couverts. Centre couvert sans fiche dans le rayon : « vide », même à plus de 100 km de toute case (ancienne règle : « non couvert ») ; centre hors territoire à 50 km d\'une case, aucune fiche dans le rayon : « non_couvert » (ancienne règle : « vide ») ; centre hors territoire avec des fiches du territoire dans le rayon : « ok », couverture « hors » ; cercle entièrement couvert : « entiere » ; cercle qui déborde la frontière : « partielle »',
    a.etat === 'vide' && b.etat === 'vide' && km(49.3, 2.7, 50.0, 1.02) > 100 && c.etat === 'non_couvert' && c.couverture === 'hors' && d.etat === 'ok' && d.couverture === 'hors' && d.lignes.length === 1 && e.etat === 'ok' && e.couverture === 'entiere' && f.couverture === 'partielle' && g.etat === 'non_couvert',
    [a.etat, b.etat, c.etat, c.couverture, d.etat, d.couverture, d.lignes.length, e.etat, e.couverture, f.couverture, g.etat, km(49.3, 2.7, 50.0, 1.02)]);
}
{ /* L-7 : budget d'une case, premières cases vides de lieux dans le rayon : la recherche avance et se termine */
  const O = []; for (let i = 0; i < 30; i++) O.push(['w' + i, 'x', 50.9 + (i % 5) * 0.02, 1.05 + i * 0.03]);   /* lieux à plus de 60 km */
  for (let c = 0; c < 6; c++) O.push(['bord' + c, 'hors rayon', 50.01 + 0.0001 * c, 1.01 + c * 0.5]);          /* des cases existent près du centre, sans lieu dans le rayon */
  const B = base(O), T = await tout(B.ctx, { lat: 50.25, lng: 1.25, km: 120, jeu: 'heb', budget: 1, limite: 10 }), att = brut(O, 50.25, 1.25, 120);
  t('L-7', 'budget d\'une case par appel : le curseur avance même quand un appel ne livre aucune ligne ; la recherche se termine avec la liste exacte', T.etat === 'ok' && JSON.stringify(T.lignes.map(l => l[0])) === JSON.stringify(att) && T.pages.length < 200, [T.etat, T.lignes.length, att.length, T.pages.length]);
}
{ /* L-8 : mémoire bornée du téléphone (fonction du lecteur, celle que la mesure utilise) */
  const lire = async (jeu, k) => ({ lignes: [], octets: k === 'gros' ? 700 : 100 }), m = memoire(lire, 4, 1000);
  for (const k of ['a', 'b', 'c', 'a', 'd', 'e', 'f', 'a', 'b']) await m('j', k, 'v1');
  const s1 = [m.taille(), m.st.lectures, m.st.relectures]; await m('j', 'gros', 'v1'); const s2 = [m.taille(), m.st.octets <= 1000];
  const m2 = memoire(async () => ({ lignes: [1], octets: 5000 }), 4, 1000), v = await m2('j', 'enorme', 'v1'), s3 = [v.lignes.length, m2.taille(), m2.st.octets];
  t('L-8', 'mémoire bornée : au plus quatre cases gardées, la plus anciennement utilisée sort la première, une case utilisée récemment reste (neuf demandes : sept lectures dont une relecture) ; plafond en octets : une grosse case fait sortir les autres jusqu\'à repasser sous le plafond ; contre-test de GPT : un fichier qui dépasse à lui seul le plafond est rendu mais n\'est pas gardé', s1[0] === 4 && s1[1] === 7 && s1[2] === 1 && s2[0] <= 4 && s2[1] === true && s3.join() === '1,0,0', [s1, s2, s3]);
}
{ /* L-9 : contre-test de GPT — panne sur la première case, un lieu exactement au centre */
  const lat = 50.25, lng = 1.75, O = [['c0', 'au centre', lat, lng], ['c1', 'à côté', lat + dla(40), lng]], B = base(O), k0 = [...B.F.keys()][0];
  B.st.pannes.add(k0); const p1 = await page(B.ctx, { lat, lng, km: 1, jeu: 'heb' }); B.st.pannes.clear(); const p2 = await page(B.ctx, { lat, lng, km: 1, jeu: 'heb', curseur: p1.curseur });
  t('L-9', 'contre-test de GPT : la seule case est momentanément illisible, un établissement est exactement au centre de la recherche (distance 0) : « interrompu », puis reprise au curseur : les deux établissements sont livrés (2/2), celui du centre en premier', p1.etat === 'interrompu' && p1.lignes.length === 0 && p2.etat === 'ok' && p2.lignes.map(l => l[0]).join() === 'c0,c1' && !p2.curseur, [p1.etat, p1.curseur, p2.lignes.map(l => l[0])]);
}
{ /* L-10 : panne au milieu d'une liste, sur une case à cheval sur le curseur, puis sur une case nouvelle ; lieux exactement à la même distance */
  let bon = true, det = null; g = 11;
  for (let essai = 0; essai < 6 && bon; essai++) {
    const lat0 = 50.2, lng0 = 1.6, O = [];
    for (let i = 0; i < 900; i++) O.push(['n' + i, 'x', lat0 + (alea() - 0.5) * 1.2, lng0 + (alea() - 0.5) * 1.8]);
    for (let i = 0; i < 12; i++) O.push(['e' + i, 'même point', lat0 + 0.02, lng0 + 0.03]);   /* douze lieux à la même distance exacte */
    const B = base(O, o => (Math.abs(o[2] - lat0) < 0.2 ? 3 : 1)), req = { lat: lat0, lng: lng0, km: 80, jeu: 'heb', limite: 5 + essai * 3, budget: 1 + essai % 3 }, att = brut(O, lat0, lng0, 80);
    const cles = [...B.F.keys()], got = []; let cur = null, pannes = 0, etat;
    for (let k = 0; k < 5000; k++) {
      if (k % 3 === 1) { B.st.pannes.add(cles[Math.floor(alea() * cles.length)]); B.st.pannes.add(cles[Math.floor(alea() * cles.length)]); } else B.st.pannes.clear();
      const p = await page(B.ctx, Object.assign({}, req, { curseur: cur })); p.lignes.forEach(l => got.push(l[0])); etat = p.etat; if (p.etat === 'interrompu') pannes++;
      if (p.etat === 'ok' && !p.curseur) break; if (p.etat === 'vide' || p.etat === 'non_couvert') break; cur = p.curseur;
    }
    if (JSON.stringify(got) !== JSON.stringify(att) || pannes < 3) { bon = false; det = { essai, attendu: att.length, obtenu: got.length, distincts: new Set(got).size, pannes, etat }; }
  }
  t('L-10', 'pannes répétées au milieu d\'une liste (une page sur trois, deux cases au hasard illisibles, y compris des cases à cheval sur le curseur), douze lieux exactement à la même distance, six réglages de page et de budget : après reprises, la liste est exactement la liste complète, dans l\'ordre, sans perte ni doublon ; le curseur ne recule jamais', bon, det);
}
{ /* L-11 : filtre de catégorie */
  g = 5; const O = []; for (let i = 0; i < 3000; i++) O.push(['f' + i, i % 37 === 0 ? 'rare' : 'commun', 48.86 + (alea() - 0.5) * 1.0, 2.35 + (alea() - 0.5) * 1.5]);
  const B = base(O, o => (Math.abs(o[2] - 48.86) < 0.1 ? 4 : 2)), filtre = l => l[1] === 'rare', att = brut(O.filter(o => o[1] === 'rare'), 48.86, 2.35, 60);
  const T = await tout(B.ctx, { lat: 48.86, lng: 2.35, km: 60, jeu: 'lieux', filtre, limite: 20, budget: 2 });
  t('L-11', 'recherche d\'une catégorie rare (un lieu sur 37) : les pages mises bout à bout donnent exactement les lieux de cette catégorie, dans l\'ordre de distance', att.length > 30 && JSON.stringify(T.lignes.map(l => l[0])) === JSON.stringify(att) && T.etat === 'ok', [att.length, T.lignes.length, T.etat]);
}
{ /* L-12 : contre-test de GPT — la mémoire ne rend jamais une case d'une ancienne version */
  const O = [['a1', 'version 1', 50.2, 1.6]], B = base(O), m = memoire(B.ctx.lireCase, 16), ctx = Object.assign({}, B.ctx, { lireCase: m });
  B.st.donnees = { v1: [['a1', 'version 1', 50.2, 1.6]], v2: [['a1', 'version 2', 50.2, 1.6], ['a2', 'nouveau', 50.2001, 1.6]] };
  const p1 = await page(ctx, { lat: 50.2, lng: 1.6, km: 1, jeu: 'heb' }), p1b = await page(ctx, { lat: 50.2, lng: 1.6, km: 1, jeu: 'heb' }); const l1 = B.st.lectures;
  B.st.version = 'v2'; const p2 = await page(ctx, { lat: 50.2, lng: 1.6, km: 1, jeu: 'heb' });
  t('L-12', 'contre-test de GPT : même case lue en version 1 (deux fois : une seule lecture), puis les données passent en version 2 : la mémoire est vidée et la lecture rend la version 2, jamais la case gardée de la version 1', p1.lignes[0][1] === 'version 1' && p1b.lignes[0][1] === 'version 1' && l1 === 1 && p2.version === 'v2' && p2.lignes.length === 2 && p2.lignes[0][1] === 'version 2' && m.st.vidages === 1 && B.st.lectures === 2, [p1.lignes, p2.lignes, m.st.vidages, B.st.lectures]);
}
{ /* L-13, L-14 : contre-tests de GPT — lectures simultanées */
  const att = {}; const lire = (jeu, k, version) => new Promise(r => { (att[version + k] = att[version + k] || []).push(() => r({ lignes: [[k, version]], octets: 100 })); });
  const m = memoire(lire, 16, 1000), tardive = m('j', 'a', 'v1');            /* ancienne recherche, version 1, pas encore arrivée */
  const nouvelle = m('j', 'a', 'v2'); att['v2a'][0](); const r2 = await nouvelle;   /* la version 2 est chargée entre-temps */
  att['v1a'][0](); const r1 = await tardive; const apres = await m('j', 'a', 'v2');
  t('L-13', 'contre-test de GPT : une ancienne lecture (version 1) arrive après le chargement de la version 2 : elle est rendue à son demandeur mais n\'est pas gardée ; la mémoire rend toujours la version 2', r1.lignes[0][1] === 'v1' && r2.lignes[0][1] === 'v2' && apres.lignes[0][1] === 'v2' && m.taille() === 1 && m.st.octets === 100, [r1.lignes, apres.lignes, m.taille(), m.st.octets]);
  const m2 = memoire(lire, 16, 1000), x = m2('j', 'b', 'v3'), y = m2('j', 'b', 'v3'); att['v3b'].forEach(f => f()); const [rx, ry] = await Promise.all([x, y]);
  t('L-14', 'contre-test de GPT : deux lectures simultanées du même fichier de 100 octets : une seule case gardée, 100 octets comptés (et non 200), les deux demandeurs reçoivent la case', m2.taille() === 1 && m2.st.octets === 100 && rx.lignes[0][0] === 'b' && ry.lignes[0][0] === 'b', [m2.taille(), m2.st.octets]);
}
console.log(ok + '/' + n); process.exit(ok === n ? 0 : 1);

// MAGOT-INTERNATIONAL-1, INT-2 — lecteur d'essai des fichiers de la base (hébergements « heb », lieux d'Explore « lieux »).
// Même code pour le Worker et pour le téléphone : seule la façon de lire un fichier change (ctx.index, ctx.lireCase).
// Aucune décision métier : il rend des lignes triées par distance, par pages, avec un curseur de reprise.
// Garantie de proximité (audit GPT d'INT-0) : une ligne n'est livrée que lorsqu'aucune case non lue ne peut contenir plus proche.
const R = 6371.0088, RAD = Math.PI / 180;
export function km(a, b, c, d) { const x = Math.sin((c - a) * RAD / 2) ** 2 + Math.cos(a * RAD) * Math.cos(c * RAD) * Math.sin((d - b) * RAD / 2) ** 2; return 2 * R * Math.asin(Math.min(1, Math.sqrt(x))); }
/* distance minimale du centre à une case [ouest, sud, est, nord] : 0 si le centre est dedans */
export function distMin(lat, lng, b) {
  if (lng >= b[0] && lng <= b[2] && lat >= b[1] && lat <= b[3]) return 0;
  const la = Math.min(Math.max(lat, b[1]), b[3]), lo = Math.min(Math.max(lng, b[0]), b[2]);
  let d = km(lat, lng, la, lo);
  /* un parallèle n'est pas le plus court chemin : le point le plus proche d'un bord nord ou sud peut être ailleurs sur ce bord ; borne basse sûre */
  if (lng >= b[0] && lng <= b[2]) d = Math.min(d, Math.abs(lat - la) * RAD * R);
  else { for (const y of [b[1], b[3]]) for (let t = 0; t <= 8; t++) { const x = b[0] + (b[2] - b[0]) * t / 8; d = Math.min(d, km(lat, lng, y, x)); } d *= 0.995; }
  return d;
}
export function distMax(lat, lng, b) { return Math.max(km(lat, lng, b[1], b[0]), km(lat, lng, b[1], b[2]), km(lat, lng, b[3], b[0]), km(lat, lng, b[3], b[2])) * 1.005; }
export function casesDe(index, lat, lng, rayon) {
  return index.cases.map(c => ({ c, dmin: distMin(lat, lng, c.bbox) })).filter(x => x.dmin <= rayon).sort((a, b) => a.dmin - b.dmin || (a.c.case < b.c.case ? -1 : 1));
}
const apres = (d, id, cur) => !cur || d > cur.d + 1e-9 || (Math.abs(d - cur.d) <= 1e-9 && String(id) > String(cur.id));
/* Une page. req : { lat, lng, km, jeu, limite = 400, budget = 8 (cases lues au plus par appel), curseur }.
   Rend { etat : 'ok' | 'vide' | 'non_couvert' | 'interrompu', raison, lignes (chaque ligne suivie de sa distance en km), curseur, version, lues, octets }.
   « ok » avec un curseur = il y a une suite ; « ok » sans curseur = liste complète. Une recherche interrompue n'est jamais « vide ». */
export async function page(ctx, req) {
  const { lat, lng, jeu } = req, rayon = req.km, limite = req.limite || 400, budget = req.budget || 8; let cur = req.curseur || null;
  let index; try { index = await ctx.index(jeu); } catch (e) { return { etat: 'interrompu', raison: 'index illisible', lignes: [], curseur: cur, lues: [], octets: 0 }; }
  if (cur && cur.v !== index.version) return { etat: 'interrompu', raison: 'version', lignes: [], curseur: null, version: index.version, lues: [], octets: 0 };   /* les données ont changé : reprendre au début */
  const C = casesDe(index, lat, lng, rayon);
  if (!C.length) { const proche = index.cases.some(c => distMin(lat, lng, c.bbox) <= Math.max(rayon, 60)); return { etat: proche ? 'vide' : 'non_couvert', lignes: [], curseur: null, version: index.version, lues: [], octets: 0 }; }
  const cand = [], vus = new Set(), lues = []; let octets = 0, n = 0, i = 0, panne = null, front = Infinity, dern = -1;
  for (; i < C.length; i++) {
    const { c, dmin } = C[i];
    if (cur && distMax(lat, lng, c.bbox) < cur.d) continue;                 /* case entièrement en deçà du curseur : déjà livrée */
    /* une case à cheval sur le curseur (elle commence avant lui et finit après) doit être relue pour livrer la suite : elle ne compte pas dans le budget,
       qui ne borne que les cases nouvelles ; chaque appel lit donc au moins une case nouvelle et la recherche avance toujours */
    const oblig = !!cur && dmin <= cur.d;
    if (!oblig && n >= budget && dmin > dern + 1e-9) { front = dmin; break; }   /* des cases à la même distance sont lues ensemble, sinon le curseur n'avancerait pas */
    let f; try { f = await ctx.lireCase(jeu, c.case); } catch (e) { panne = c.case; front = dmin; break; }
    if (!oblig) { n++; dern = dmin; } lues.push(c.case); octets += f.octets || 0;
    for (const l of f.lignes) { const d = km(lat, lng, l[2], l[3]); if (d <= rayon && apres(d, l[0], cur) && !vus.has(l[0])) { vus.add(l[0]); cand.push([d, l]); } }
    front = i + 1 < C.length ? C[i + 1].dmin : Infinity;
    if (cand.filter(x => x[0] < front).length >= limite) { i++; break; }
  }
  const fini = i >= C.length && !panne; if (fini) front = Infinity;
  cand.sort((a, b) => a[0] - b[0] || (String(a[1][0]) < String(b[1][0]) ? -1 : 1));
  const surs = cand.filter(x => x[0] < front), livre = surs.slice(0, limite), reste = surs.length > livre.length || !fini;
  const lignes = livre.map(x => x[1].concat([Math.round(x[0] * 1e6) / 1e6]));
  let curseur = null;
  if (reste) {
    if (surs.length > livre.length) { const x = livre[livre.length - 1]; curseur = { v: index.version, d: x[0], id: x[1][0] }; }
    /* tout ce qui est plus proche que la prochaine case non lue est livré : le curseur avance jusqu'à cette distance, même sans ligne (progrès garanti) */
    else curseur = { v: index.version, d: Math.max(front - 1e-7, cur ? cur.d : 0), id: '￿' };
  }
  const sortie = { lignes, curseur, version: index.version, lues, octets };
  if (panne) return Object.assign({ etat: 'interrompu', raison: 'case illisible : ' + panne }, sortie);
  if (!cur && fini && !lignes.length) return Object.assign({ etat: 'vide' }, sortie);
  return Object.assign({ etat: 'ok' }, sortie);
}
/* toutes les pages, pour les bancs et les mesures */
export async function tout(ctx, req, maxPages = 2000) {
  const L = [], pages = []; let cur = null, p;
  for (let k = 0; k < maxPages; k++) { p = await page(ctx, Object.assign({}, req, { curseur: cur })); pages.push(p); p.lignes.forEach(l => L.push(l)); if (p.etat !== 'ok' || !p.curseur) break; cur = p.curseur; }
  return { lignes: L, pages, etat: p.etat, raison: p.raison };
}

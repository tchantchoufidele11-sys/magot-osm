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
/* Curseur : { v : version, d : distance, id }.
   - id renseigné : tout ce qui est à moins de d, et à la distance d jusqu'à cet identifiant compris, est livré ;
   - id nul : tout ce qui est STRICTEMENT à moins de d est livré, rien à d ni au-delà (frontière d'une case non lue ou illisible).
   Aucune marge numérique : une fiche posée exactement sur le centre (distance 0) ou sur une frontière n'est ni perdue ni doublée (audit GPT d'INT-2). */
const apres = (d, id, cur) => !cur || (cur.id === null ? d >= cur.d : (d > cur.d || (d === cur.d && String(id) > String(cur.id))));

/* Couverture : territoires réellement couverts par la base (fichier couverture.json de la fabrication), indépendamment des établissements. */
function dansAnneau(R, x, y) { let d = false; for (let k = 0; k < R.length - 1; k++) { const x1 = R[k][0], y1 = R[k][1], x2 = R[k + 1][0], y2 = R[k + 1][1]; if ((y1 > y) !== (y2 > y) && x < (x2 - x1) * (y - y1) / (y2 - y1) + x1) d = !d; } return d; }
export function couvert(cv, lat, lng) { return cv.polygones.some(R => dansAnneau(R, lng, lat)); }
/* distance en km du point au bord de la couverture (plan local, suffisant pour comparer à un rayon de recherche) */
export function distBord(cv, lat, lng) {
  const kx = 111.195 * Math.cos(lat * RAD), ky = 111.195; let m = Infinity;
  for (const A of cv.polygones) for (let k = 0; k < A.length - 1; k++) {
    const ax = (A[k][0] - lng) * kx, ay = (A[k][1] - lat) * ky, bx = (A[k + 1][0] - lng) * kx, by = (A[k + 1][1] - lat) * ky, dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
    const t = L ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L)) : 0, px = ax + t * dx, py = ay + t * dy, d = px * px + py * py; if (d < m) m = d;
  }
  return Math.sqrt(m);
}
/* « entiere » : tout le cercle de recherche est en territoire couvert ; « partielle » : le centre est couvert mais le cercle déborde (liste incomplète
   au-delà de la frontière) ; « hors » : le centre est hors couverture (des fiches du territoire couvert peuvent quand même se trouver dans le rayon). */
export function couvertureDe(cv, lat, lng, rayon) { if (!couvert(cv, lat, lng)) return 'hors'; return distBord(cv, lat, lng) >= rayon ? 'entiere' : 'partielle'; }

/* Mémoire bornée des cases, pour le téléphone : au plus maxCases cases ET au plus maxOctets octets (taille des fichiers lus) ; la plus anciennement utilisée sort.
   La mémoire appartient à UNE version des données : à la première demande d'une autre version elle est vidée entièrement, une case d'une ancienne version
   n'est jamais rendue. Un fichier qui dépasse à lui seul le plafond est rendu mais n'est pas gardé (audit GPT de r1). */
export function memoire(lire, maxCases, maxOctets = Infinity) {
  const M = new Map(); const st = { lectures: 0, relectures: 0, octets: 0, pic: 0, vidages: 0, version: undefined, vus: new Set() };
  const f = async (jeu, k, version) => {
    if (version !== st.version) { if (M.size) st.vidages++; M.clear(); st.octets = 0; st.vus.clear(); st.version = version; }
    const cle = jeu + '/' + k; if (M.has(cle)) { const v = M.get(cle); M.delete(cle); M.set(cle, v); return v; }
    const v = await lire(jeu, k, version); st.lectures++;
    if (version !== st.version) return v;        /* lecture d'une ancienne recherche, terminée après un changement de version : rendue à son demandeur, jamais gardée */
    if (M.has(cle)) return M.get(cle);           /* deux lectures simultanées de la même case : une seule est gardée et comptée (audit GPT de r2) */
    if (st.vus.has(cle)) st.relectures++; st.vus.add(cle); M.set(cle, v); st.octets += v.octets || 0; st.pic = Math.max(st.pic, st.octets);
    while (M.size > 0 && (M.size > maxCases || st.octets > maxOctets)) { const a = M.keys().next().value; st.octets -= M.get(a).octets || 0; M.delete(a); }
    return v; };
  f.st = st; f.taille = () => M.size; return f;
}

/* Une page. req : { lat, lng, km, jeu, limite = 400, budget = 8 (cases NOUVELLES lues au plus par appel), curseur, filtre (fonction sur une ligne, facultative) }.
   Rend { etat : 'ok' | 'vide' | 'non_couvert' | 'interrompu', raison, couverture : 'entiere' | 'partielle' | 'hors', lignes (chaque ligne suivie de sa distance
   en km), curseur, version, lues, octets }. « ok » avec un curseur = il y a une suite ; « ok » sans curseur = liste complète. Une recherche interrompue
   n'est jamais « vide ». « vide » = centre en territoire couvert, aucune fiche dans le rayon ; « non_couvert » = centre hors des territoires de la base, aucune fiche. */
export async function page(ctx, req) {
  const { lat, lng, jeu } = req, rayon = req.km, limite = req.limite || 400, budget = req.budget || 8, filtre = req.filtre || null; const cur = req.curseur || null;
  let index, cv; try { index = await ctx.index(jeu); cv = await ctx.couverture(); } catch (e) { return { etat: 'interrompu', raison: 'index ou couverture illisible', lignes: [], curseur: cur, lues: [], octets: 0 }; }
  if (cur && cur.v !== index.version) return { etat: 'interrompu', raison: 'version', lignes: [], curseur: null, version: index.version, lues: [], octets: 0 };   /* les données ont changé : reprendre au début */
  const couverture = couvertureDe(cv, lat, lng, rayon), C = casesDe(index, lat, lng, rayon);
  const cand = [], vus = new Set(), lues = []; let octets = 0, n = 0, i = 0, panne = null, front = Infinity, dern = -1;
  for (; i < C.length; i++) {
    const { c, dmin } = C[i];
    if (cur && distMax(lat, lng, c.bbox) < cur.d) continue;                 /* case entièrement en deçà du curseur : déjà livrée */
    /* une case à cheval sur le curseur (elle commence avant lui et finit après) doit être relue pour livrer la suite : elle ne compte pas dans le budget,
       qui ne borne que les cases nouvelles ; chaque appel lit donc au moins une case nouvelle et la recherche avance toujours */
    const oblig = !!cur && dmin <= cur.d;
    if (!oblig && n >= budget && dmin > dern) { front = dmin; break; }       /* des cases à la même distance sont lues ensemble */
    let f; try { f = await ctx.lireCase(jeu, c.case, index.version); } catch (e) { panne = c.case; front = dmin; break; }
    if (!oblig) { n++; dern = dmin; } lues.push(c.case); octets += f.octets || 0;
    for (const l of f.lignes) { if (filtre && !filtre(l)) continue; const d = km(lat, lng, l[2], l[3]); if (d <= rayon && apres(d, l[0], cur) && !vus.has(l[0])) { vus.add(l[0]); cand.push([d, l]); } }
    front = i + 1 < C.length ? C[i + 1].dmin : Infinity;
    let surs = 0; for (const x of cand) if (x[0] < front) surs++;
    if (surs >= limite) { i++; break; }
  }
  const fini = i >= C.length && !panne; if (fini) front = Infinity;
  cand.sort((a, b) => a[0] - b[0] || (String(a[1][0]) < String(b[1][0]) ? -1 : (String(a[1][0]) > String(b[1][0]) ? 1 : 0)));
  const surs = cand.filter(x => x[0] < front), livre = surs.slice(0, limite);
  const lignes = livre.map(x => x[1].concat([Math.round(x[0] * 1e6) / 1e6]));
  let curseur = null;
  if (surs.length > livre.length) { const x = livre[livre.length - 1]; curseur = { v: index.version, d: x[0], id: x[1][0] }; }
  else if (!fini) curseur = (cur && front <= cur.d) ? cur : { v: index.version, d: front, id: null };   /* une panne en deçà du curseur ne le fait pas reculer ; sinon tout ce qui est strictement plus proche que la prochaine case non lue est livré */
  const sortie = { couverture, lignes, curseur, version: index.version, lues, octets };
  if (panne) return Object.assign({ etat: 'interrompu', raison: 'case illisible : ' + panne }, sortie);
  if (!cur && fini && !lignes.length) return Object.assign({ etat: couverture === 'hors' ? 'non_couvert' : 'vide' }, sortie);
  return Object.assign({ etat: 'ok' }, sortie);
}
/* toutes les pages, pour les bancs et les mesures */
export async function tout(ctx, req, maxPages = 2000) {
  const L = [], pages = []; let cur = null, p;
  for (let k = 0; k < maxPages; k++) { p = await page(ctx, Object.assign({}, req, { curseur: cur })); pages.push(p); p.lignes.forEach(l => L.push(l)); if (p.etat !== 'ok' || !p.curseur) break; cur = p.curseur; }
  return { lignes: L, pages, etat: p.etat, raison: p.raison };
}

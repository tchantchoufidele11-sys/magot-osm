/* WD-1 : un élément du fichier Wikidata -> ce que la base garde. Aucune règle ici : elles sont toutes dans regles.mjs (copie du Worker). */
import { WD_RUB, X2C_PROT_CLS, lieu2, _x2cAvec, _wdClaims, _wdVal, _u1bTemps, _u1bPasse, _u1bFin, _lqNorm } from './regles.mjs';
export const LANGUES = ['fr', 'en', 'es', 'it', 'de'];   /* langues de l'application */
/* identifiants d'autres fournisseurs déclarés par Wikidata. Ajouter ici un fournisseur suffit : la règle est la même pour tous (déclaré par un seul élément, à 1 km au plus) */
export const FOURNISSEURS = { P1968: 'Foursquare' };
const HOTES = { be_x_old: 'be-tarask', zh_classical: 'zh-classical', bat_smg: 'bat-smg', fiu_vro: 'fiu-vro', roa_rup: 'roa-rup', roa_tara: 'roa-tara', zh_min_nan: 'zh-min-nan', zh_yue: 'zh-yue', map_bms: 'map-bms', cbk_zam: 'cbk-zam', nds_nl: 'nds-nl' };
/* même écriture d'adresse que Wikipédia (wfUrlencode) */
export const adresse = t => encodeURIComponent(String(t).replace(/ /g, '_')).replace(/%2C/g, ',').replace(/%3A/g, ':').replace(/%2F/g, '/').replace(/%3B/g, ';').replace(/%40/g, '@').replace(/%24/g, '$').replace(/'/g, '%27');
/* le fichier donne le titre des articles ; l'interface en direct donne aussi leur adresse, que les règles vérifient */
export function commeEnDirect(it) { for (const k of Object.keys(it.sitelinks || {})) { const s = it.sitelinks[k]; if (s && !s.url && /wiki$/.test(k)) { const w = k.slice(0, -4); s.url = 'https://' + (HOTES[w] || w.replace(/_/g, '-')) + '.wikipedia.org/wiki/' + adresse(s.title || ''); } } return it; }
const terre = v => !v || !v.globe || /\/Q2$/.test(v.globe);

/* position, avec la cause quand elle manque : rien n'est écarté sans être compté */
export function position(it) { const C = (it.claims || {}).P625; if (!Array.isArray(C) || !C.length) return { cause: 'aucune' }; const m = C[0] && C[0].mainsnak, v = m && m.datavalue && m.datavalue.value; if (!v) return { cause: m && m.snaktype === 'novalue' ? 'dite inexistante' : m && m.snaktype === 'somevalue' ? 'dite inconnue' : 'illisible' };
  if (!isFinite(v.latitude) || !isFinite(v.longitude) || v.latitude === null || v.longitude === null) return { cause: 'illisible' }; if (!terre(v)) return { cause: 'autre astre' }; if (Math.abs(v.latitude) > 90 || Math.abs(v.longitude) > 180) return { cause: 'hors limites' }; return { lat: v.latitude, lng: v.longitude, plusieurs: C.length > 1 }; }

export function declarations(it) { const f = {}; for (const P of Object.keys(FOURNISSEURS)) { const L = ((it.claims || {})[P] || []).map(x => x && x.mainsnak && x.mainsnak.datavalue && String(x.mainsnak.datavalue.value)).filter(Boolean); if (L.length) f[P] = [...new Set(L)]; } return f; }
/* identité : tous les noms et alias, toutes langues, normalisés par la règle ; TOUTES les catégories de lieux */
export function identite(it, p = position(it)) { if (p.cause) return null; const S = new Set(), aj = l => { const n = _lqNorm(l && l.value); if (n) S.add(n); }; Object.values(it.labels || {}).forEach(aj); Object.values(it.aliases || {}).forEach(a => (a || []).forEach(aj)); return { q: it.id, lat: p.lat, lng: p.lng, noms: [...S] }; }

/* ---------- lieux affichables ----------
   Variantes de la règle, selon la rubrique demandée : « all » (classes suivies), « hiking » (sentiers en plus), « protege » (bâtiment public protégé). */
const VAR = { n: [], h: WD_RUB.hiking, p: X2C_PROT_CLS };
const pourLangue = (it, l) => { const g = new Set([l, 'en', 'mul']), f = o => Object.fromEntries(Object.entries(o || {}).filter(([k]) => g.has(k))); return Object.assign({}, it, { labels: f(it.labels), aliases: f(it.aliases), descriptions: f(it.descriptions) }); };   /* l'interface en direct n'est interrogée que dans ces trois langues */
const sansFin = it => { const c = Object.assign({}, it.claims); delete c.P576; delete c.P3999; return Object.assign({}, it, { claims: c }); };
export function fins(it) { const C = []; ['P576', 'P3999'].forEach(p => _wdClaims(it, p).forEach(sn => { const t = _u1bTemps(sn); if (t && !t.aucune) C.push([p, t.date, t.precision]); })); return C; }
export function affichable(it) { const co = _wdClaims(it, 'P625').map(_wdVal).find(v => v && isFinite(v.latitude) && isFinite(v.longitude) && Math.abs(v.latitude) <= 90 && Math.abs(v.longitude) <= 180); if (!co || !terre(co)) return null;
  const base = sansFin(it), lire = (v, l) => _x2cAvec(VAR[v], () => lieu2(it.id, pourLangue(base, l), l, 'all', co.latitude, co.longitude, 1)), c = {}; let O = null;
  for (const v of ['n', 'h', 'p']) { if (v === 'p' && !_wdClaims(it, 'P1435').length) continue; const o = lire(v, 'en'); if (o) { c[v] = o.cls; O = O || [v, o]; } } if (!O) return null; if (c.n) { for (const v of ['h', 'p']) if (c[v] && c[v].join() === c.n.join()) delete c[v]; }
  const [v0, b] = O, r = { q: b.q, lat: b.lat, lng: b.lng, c, nb: b.nb, l: {} }; if (b.web) r.web = b.web; if (b.p1968.length) r.p1968 = b.p1968; if (b.alt !== null && b.alt !== undefined) r.alt = b.alt; for (const k of ['occ', 'parties', 'lieu']) if (b[k].length) r[k] = b[k]; r.noms = b.noms; const F = fins(it); if (F.length) r.fin = F;
  const S0 = new Set(b.noms); for (const l of LANGUES) { const o = l === 'en' ? b : lire(v0, l); if (!o) { r.l[l] = null; continue; } const t = [o.nom, o.nom_langue, o.desc, o.wp], S = new Set(o.noms), plus = o.noms.filter(n => !S0.has(n)), moins = b.noms.some(n => !S.has(n)); if (moins) t.push(o.noms, 1); else if (plus.length) t.push(plus); r.l[l] = t; }
  /* deux langues au même texte : écrit une fois */ for (const l of LANGUES) if (l !== 'en' && r.l[l] && r.l.en && JSON.stringify(r.l[l]) === JSON.stringify(r.l.en)) delete r.l[l]; return r; }

/* ---------- lecture : la réponse que le Worker donne aujourd'hui, à partir d'une fiche gardée ----------
   La date de fin est jugée au moment de la LECTURE : un lieu qui ferme demain sera fermé demain, sans refaire la base. */
function finDe(F) { if (!F || !F.length) return null; const C = F.map(([p, date, precision]) => ({ p, date, precision, passe: _u1bPasse({ date, precision }) })), tri = (a, b) => String(a.date).localeCompare(String(b.date)); const sure = C.filter(c => c.passe === true).sort(tri)[0]; if (sure) return { fin: sure }; const doute = C.find(c => c.passe === null); if (doute) return { fin: doute }; const f = C.slice().sort(tri)[0]; return { prevue: { p: f.p, date: f.date, precision: f.precision } }; }
export function lire(r, rub, l, dist) { const hik = rub === 'hiking', base = hik ? (r.c.h || r.c.n) : r.c.n; let cls = null, protege = false; if (base && base.some(x => WD_RUB[rub].includes(x))) cls = base; else if ((rub === 'culture' || rub === 'all') && r.c.p) { cls = r.c.p; protege = true; } if (!cls) return null;
  const t = r.l[l] === undefined ? r.l.en : r.l[l]; if (!t) return null; const o = { q: r.q, nom: t[0], nom_langue: t[1], desc: t[2], lat: r.lat, lng: r.lng, dist_m: dist, cls, web: r.web || '', wp: t[3], nb: r.nb, p1968: r.p1968 || [], noms: t[5] ? t[4] : r.noms.concat(t[4] || []), occ: r.occ || [], parties: r.parties || [], lieu: r.lieu || [], alt: r.alt === undefined ? null : r.alt };
  if (protege) o.protege = true; const f = finDe(r.fin); if (f) { if (f.prevue) o.finPrevue = f.prevue; else o._u1bFin = f.fin; } return o; }
/* contrôle fait à la fabrication, sur CHAQUE fiche : la relecture redonne exactement ce que la règle donne en direct, dans toutes les langues et variantes */
export function verifier(it, r) { const co = _wdClaims(it, 'P625').map(_wdVal).find(v => v && isFinite(v.latitude) && isFinite(v.longitude) && Math.abs(v.latitude) <= 90 && Math.abs(v.longitude) <= 180), can = o => o && JSON.stringify(Object.keys(o).sort().map(k => [k, k === 'noms' ? o[k].slice().sort() : o[k]])); const E = [];
  for (const l of LANGUES) for (const [v, rub] of [['n', 'all'], ['h', 'hiking'], ['p', 'all']]) { if (v === 'p' && (!_wdClaims(it, 'P1435').length || (r && r.c.n))) continue; const d = _x2cAvec(VAR[v], () => lieu2(it.id, pourLangue(it, l), l, rub, co.latitude, co.longitude, 1)); if (v === 'p' && d) d.protege = true; let x = r && lire(r, rub, l, 0); if (v === 'h' && d && !d.cls.some(c => WD_RUB.hiking.includes(c))) continue; if (v === 'n' && x && x.protege) x = null; if ((can(d) || null) !== (can(x) || null)) E.push([it.id, l, v, can(d), can(x)]); } return E; }
/* élément cité par une de nos bases (identifiant connu d'avance), AVEC OU SANS position */
export function cite(it) { const p = position(it), o = { q: it.id, cls: [...new Set(_wdClaims(it, 'P31').map(_wdVal).map(v => v && v.id).filter(Boolean))], nb: Object.keys(it.sitelinks || {}).filter(k => /wiki$/.test(k) && k !== 'commonswiki').length }; if (p.cause) o.sansPosition = p.cause; else { o.lat = p.lat; o.lng = p.lng; } const F = fins(it); if (F.length) o.fin = F; return o; }

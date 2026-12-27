/* WD-2 : lecture de la base Wikidata (fabriqué par construire.py, ne pas modifier à la main) */
var MAGOT_WDL = (() => {
/* regles.mjs, eb73bcc8ad30361d */
const { WD_RUB, WD_HEBERGEMENT, X2C_PROT_CLS, X2C_PROT_RUBS, WD_KM_MIN, WD_KM_MAX, _x2cAvec, _wdClaims, _wdVal, _wdDist, _u1bTemps, _u1bPasse, _u1bFin, _u1bSeparer, _u1bRelire, LQ_RAYON_M, LQ_P1968_M, _lqNorm, _lqVariantes, _lqDist } = (() => {
/* Règles Wikidata du Worker, copiées à l'octet (worker-test-sirene1.js, MD5 c3ee06c661d1e76278b95a9fd97683eb), avec TOUS leurs ajouts : article Wikipédia, altitude, fermetures (P576, P3999), sentiers, bâtiments protégés.
   Une seule lecture d'un élément, ici et dans l'application. Ne pas modifier à la main. */
const WD_MAX = 50, WD_TTL = 86400, WD_KM_MIN = 1, WD_KM_MAX = 150, WD_NOMS_MAX = 60;   /* r1a : rayon du menu d'Explore, 150 km au plus (nearcoord n'a pas de limite superieure) */
const WD_API = "https://www.wikidata.org/w/api.php";
const WD_RUB = {
  culture: ["Q33506", "Q207694", "Q16735822", "Q588140", "Q1970365", "Q3329412", "Q1007870",   /* musees, galerie d'art */
    "Q23413", "Q751876", "Q16560", "Q1785071", "Q57821", "Q57831",                              /* chateau, chateau (residence), palais, fort, forteresse, citadelle */
    "Q4989906", "Q5003624", "Q575759", "Q483453", "Q839954",                                     /* monument, memorial, monument aux morts, fontaine, site archeologique */
    "Q2977", "Q163687", "Q160742",                                                               /* cathedrale, basilique, abbaye */
    "Q153562", "Q24354"],                                                                        /* opera, theatre (batiment) */
  parkgarden: ["Q22698", "Q22746", "Q1107656", "Q167346"],                                      /* parc, parc urbain, jardin, jardin botanique */
  mountainlac: ["Q23397", "Q34038", "Q8502", "Q207326", "Q35509", "Q179049"],                   /* lac, cascade, montagne, sommet, grotte, reserve naturelle */
  viewpoint: ["Q6017969", "Q1440300"],                                                           /* point de vue, tour d'observation */
  beach: ["Q40080"] };                                                                           /* plage */
WD_RUB.all = [].concat(WD_RUB.culture, WD_RUB.parkgarden, WD_RUB.mountainlac, WD_RUB.viewpoint, WD_RUB.beach);
const WD_HEBERGEMENT = new Set(["Q27686", "Q654772", "Q832778"]);   /* hotel, auberge de jeunesse, camping (liste courte : un identifiant douteux pourrait ecarter un vrai lieu) */
function _wdNorm(s) { return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim(); }
function _wdDist(a, b, c, d) { const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 2 * 6371000 * Math.asin(Math.sqrt(x)); }
const _wdVal = sn => sn && sn.mainsnak && sn.mainsnak.snaktype === "value" && sn.mainsnak.datavalue ? sn.mainsnak.datavalue.value : null;
const _wdClaims = (it, p) => ((it.claims || {})[p] || []).filter(c => c && c.rank !== "deprecated");
function _wdUrl(s) { try { const u = new URL(String(s || "")); return (u.protocol === "https:" || u.protocol === "http:") ? u.href : ""; } catch (e) { return ""; } }
const WF_HOTE_WP = /^[a-z0-9-]+\.wikipedia\.org$/;
const WF_PAS_WP = new Set(["commonswiki", "specieswiki", "metawiki", "wikidatawiki", "mediawikiwiki", "sourceswiki", "outreachwiki", "incubatorwiki",
  "foundationwiki", "abstractwiki", "wikifunctionswiki", "wikimaniawiki", "testwiki", "test2wiki", "testwikidatawiki"]);
const WF_SITE_ARCHEO = "Q839954", WF_ARCHEO_MIN = 2, WF_LIENS_MAX = 20;
function _wfWikipedia(sl) { return Object.keys(sl || {}).filter(k => { if (!/^[a-z0-9_]+wiki$/.test(k) || WF_PAS_WP.has(k)) return false; const u = sl[k] && sl[k].url;
  if (!u) return false; try { const h = new URL(String(u)); return h.protocol === "https:" && WF_HOTE_WP.test(h.hostname); } catch (e) { return false; } }); }
function _wfIds(it, p) { return _wdClaims(it, p).map(c => { const v = _wdVal(c); return v && v.id; }).filter(x => typeof x === "string" && /^Q[1-9][0-9]*$/.test(x)).slice(0, WF_LIENS_MAX); }
function _wdLieu2(q, it, lang, rub, lat, lng, km) {
  if (!it || it.missing !== undefined) return null;
  const cls = _wdClaims(it, "P31").map(c => { const v = _wdVal(c); return v && v.id; }).filter(Boolean);
  if (cls.some(c => WD_HEBERGEMENT.has(c))) return null;
  const retenues = cls.filter(c => WD_RUB.all.includes(c)); if (!retenues.length) return null;
  if (_wdClaims(it, "P576").length) return null;
  const co = _wdClaims(it, "P625").map(_wdVal).find(v => v && isFinite(v.latitude) && isFinite(v.longitude) && Math.abs(v.latitude) <= 90 && Math.abs(v.longitude) <= 180);
  if (!co) return null; const d = _wdDist(lat, lng, co.latitude, co.longitude); if (d > km * 1000) return null;
  const sl = it.sitelinks || {}, wikis = _wfWikipedia(sl);
  if (!wikis.length) return null;                                                                       /* au moins un vrai article Wikipedia */
  if (retenues.length === 1 && retenues[0] === WF_SITE_ARCHEO && wikis.length < WF_ARCHEO_MIN) return null;   /* O4 */
  const L = it.labels || {}, D = it.descriptions || {};
  const natif = _wdClaims(it, "P1705").map(_wdVal).map(v => v && v.text).filter(Boolean);
  const titre = k => String((sl[k] && sl[k].title) || ""), sansPar = t => t.replace(/\s*\([^()]*\)\s*$/, "");
  const wk = wikis.indexOf(lang + "wiki") >= 0 ? lang + "wiki" : (wikis.indexOf("enwiki") >= 0 ? "enwiki" : wikis[0]);
  let nom = "", nl = "";
  if (L[lang] && L[lang].value) { nom = L[lang].value; nl = lang; } else if (L.en && L.en.value) { nom = L.en.value; nl = "en"; }
  else if (L.mul && L.mul.value) { nom = L.mul.value; nl = "mul"; } else if (natif[0]) { nom = natif[0]; nl = "natif"; } else { nom = sansPar(titre(wk)); nl = "titre"; }
  if (!nom) return null;
  const noms = new Set(); const aj = s => { const n = _wdNorm(String(s || "").replace(/\s*\([^()]*\)\s*$/, "")); if (n.length >= 3 && noms.size < WD_NOMS_MAX) noms.add(n); };
  Object.values(L).forEach(l => aj(l && l.value)); Object.values(it.aliases || {}).forEach(a => (a || []).forEach(l => aj(l && l.value))); natif.forEach(aj); wikis.forEach(k => aj(titre(k)));
  const wpk = wikis.indexOf(lang + "wiki") >= 0 ? lang + "wiki" : (wikis.indexOf("enwiki") >= 0 ? "enwiki" : ""), wpu = wpk ? String(sl[wpk].url || "") : "";
  return { q, nom: String(nom).slice(0, 150), nom_langue: nl, desc: String((D[lang] && D[lang].value) || (D.en && D.en.value) || "").slice(0, 200), lat: +co.latitude, lng: +co.longitude, dist_m: Math.round(d),
    cls: retenues, web: _wdUrl(_wdVal(_wdClaims(it, "P856")[0])), wp: _wdUrl(wpu), nb: wikis.length,
    p1968: _wdClaims(it, "P1968").map(_wdVal).filter(v => typeof v === "string" && /^[0-9a-f]{24}$/.test(v)), noms: [...noms],
    occ: _wfIds(it, "P466"), parties: _wfIds(it, "P527"), lieu: _wfIds(it, "P276") };
}
const X2B_ALT_UNITES = { "http://www.wikidata.org/entity/Q11573": 1, "http://www.wikidata.org/entity/Q3710": 0.3048 };
const X2B_ALT_MIN = -500, X2B_ALT_MAX = 9000;
function _x2bAlt(it) {
  const cl = _wdClaims(it || {}, "P2044"), L = cl.filter(c => c.rank === "preferred").concat(cl.filter(c => c.rank !== "preferred"));
  for (const c of L) { const v = _wdVal(c); if (!v || typeof v !== "object") continue; const f = X2B_ALT_UNITES[String(v.unit || "")], a = parseFloat(v.amount);
    if (!f || !isFinite(a)) continue; const m = Math.round(a * f); if (m < X2B_ALT_MIN || m > X2B_ALT_MAX) continue; return m; }
  return null; }
_wdLieu2 = (function (prev) { return function _wdLieu2(q, it, lang, rub, lat, lng, km) { const o = prev.apply(this, arguments); if (o) o.alt = _x2bAlt(it); return o; }; })(_wdLieu2);
WD_RUB.hiking = ["Q2143825", "Q13405588", "Q131415018", "Q3478758", "Q137104915"];
const X2C_PROT_CLS = ["Q1220959"], X2C_PROT_MAX = 10, X2C_PROT_RUBS = new Set(["culture", "all"]);
function _x2cAvec(extra, fn) { if (!extra.length) return fn(); const a = WD_RUB.all; WD_RUB.all = a.concat(extra); try { return fn(); } finally { WD_RUB.all = a; } }
function _u1bAuj() { const d = new Date(); return { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, j: d.toISOString().slice(0, 10) }; }
function _u1bTemps(sn) { const ms = sn && sn.mainsnak; if (!ms) return null;
  if (ms.snaktype === "novalue") return { aucune: true }; if (ms.snaktype === "somevalue") return { date: null, precision: null };
  const v = _wdVal(sn); if (!v || typeof v.time !== "string") return { date: null, precision: null };
  const m = /^([+-])(\d{1,16})-(\d{2})-(\d{2})T/.exec(v.time); if (!m || m[1] === "-" || !(+m[2] > 0)) return { date: null, precision: null };
  const y = String(+m[2]).padStart(4, "0"), pr = +v.precision;
  if (pr >= 11 && +m[3] && +m[4]) return { date: y + "-" + m[3] + "-" + m[4], precision: 11 };
  if (pr === 10 && +m[3]) return { date: y + "-" + m[3], precision: 10 };
  if (pr === 9) return { date: y, precision: 9 };
  if (pr >= 6 && pr <= 8) return { date: y, precision: pr };   /* décennie, siècle, millénaire */
  return { date: null, precision: null }; }
/* true : certainement passée ; false : certainement future ; null : période en cours ou date inconnue */
function _u1bPasse(t) { if (!t || !t.date) return null; const a = _u1bAuj(), p = t.precision, y = +t.date.slice(0, 4);
  if (p === 11) return t.date <= a.j ? true : false;
  if (p === 10) { const mo = +t.date.slice(5, 7); return (y < a.y || (y === a.y && mo < a.m)) ? true : (y > a.y || (y === a.y && mo > a.m)) ? false : null; }
  const fin = y + (p === 8 ? 9 : p === 7 ? 99 : p === 6 ? 999 : 0); return fin < a.y ? true : y > a.y ? false : null; }
function _u1bFin(it) { const C = [];
  ["P576", "P3999"].forEach(p => _wdClaims(it, p).forEach(sn => { const t = _u1bTemps(sn); if (t && !t.aucune) C.push({ p, date: t.date, precision: t.precision, passe: _u1bPasse(t) }); }));
  if (!C.length) return null;
  const sure = C.filter(c => c.passe === true).sort((a, b) => String(a.date).localeCompare(String(b.date)))[0]; if (sure) return { fin: sure };
  const doute = C.find(c => c.passe === null); if (doute) return { fin: doute };
  const futur = C.slice().sort((a, b) => String(a.date).localeCompare(String(b.date)))[0]; return { prevue: { p: futur.p, date: futur.date, precision: futur.precision } }; }
_wdLieu2 = (function (prev) { return function _wdLieu2(q, it, lang, rub, lat, lng, km) {
  if (!it || it.missing !== undefined) return prev.apply(this, arguments);
  const f = _u1bFin(it); if (!f && !_wdClaims(it, "P576").length) return prev.apply(this, arguments);   /* « pas de valeur » seul : P576 retiré, lieu normal */
  const it2 = Object.assign({}, it, { claims: Object.assign({}, it.claims) }); delete it2.claims.P576;   /* toutes les autres règles inchangées */
  const o = prev.call(this, q, it2, lang, rub, lat, lng, km); if (!o || !f) return o;
  if (f.prevue) o.finPrevue = f.prevue; else o._u1bFin = f.fin; return o; }; })(_wdLieu2);
function _u1bSeparer(o) { if (!o || !Array.isArray(o.lieux)) return o; const F = o.lieux.filter(x => x && x._u1bFin);
  o.lieux = o.lieux.filter(x => !(x && x._u1bFin));
  o.fermes = (o.fermes || []).concat(F.map(x => { const y = Object.assign({}, x, { fin: x._u1bFin }); delete y._u1bFin; return y; })); o.contrat_fermes = 1; return o; }
/* r1 A1/A2 : à la relecture du cache, chaque date est réévaluée (UTC) : une fin prévue qui n'est plus certainement future passe dans
   « fermes » (passe true ou null) ; une fin incertaine devenue certainement passée devient passe true */
function _u1bRelire(o) { if (!o || !Array.isArray(o.lieux)) return o; const F = [];
  o.lieux = o.lieux.filter(x => { if (x && x.finPrevue) { const ps = _u1bPasse(x.finPrevue); if (ps !== false) { const y = Object.assign({}, x, { fin: Object.assign({}, x.finPrevue, { passe: ps }) }); delete y.finPrevue; F.push(y); return false; } } return true; });
  o.fermes = (o.fermes || []).map(x => (x && x.fin && x.fin.passe !== true && x.fin.date) ? Object.assign({}, x, { fin: Object.assign({}, x.fin, { passe: _u1bPasse(x.fin) === true ? true : null }) }) : x).concat(F);
  o.contrat_fermes = 1; return o; }
const LQ_MAX = 8, LQ_RAYON_M = 250, LQ_P1968_M = 1000, LQ_CANDIDATS = 5, LQ_TTL_OK = 7 * 86400, LQ_TTL_VIDE = 86400;
function _lqNorm(s) { return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim(); }
function _lqVariantes(n) { const s = String(n || ""), v = [s]; const m = /^(.*?)\(([^()]+)\)\s*$/.exec(s); if (m) { if (m[1].trim()) v.push(m[1]); v.push(m[2]); }
  return [...new Set(v.map(_lqNorm).filter(x => x.length >= 3))]; }
function _lqDist(a, b, c, d) { const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 2 * 6371000 * Math.asin(Math.sqrt(x)); }
const lieu2 = (...x) => _wdLieu2(...x);


return { WD_RUB, WD_HEBERGEMENT, X2C_PROT_CLS, X2C_PROT_RUBS, WD_KM_MIN, WD_KM_MAX, _x2cAvec, _wdClaims, _wdVal, _wdDist, _u1bTemps, _u1bPasse, _u1bFin, _u1bSeparer, _u1bRelire, LQ_RAYON_M, LQ_P1968_M, _lqNorm, _lqVariantes, _lqDist };
})();
/* element.mjs, 69da6631da67f9a6 */
const { lire } = (() => {
/* WD-1 : un élément du fichier Wikidata -> ce que la base garde. Aucune règle ici : elles sont toutes dans regles.mjs (copie du Worker). */
const LANGUES = ['fr', 'en', 'es', 'it', 'de'];   /* langues de l'application */
/* identifiants d'autres fournisseurs déclarés par Wikidata. Ajouter ici un fournisseur suffit : la règle est la même pour tous (déclaré par un seul élément, à 1 km au plus) */
const FOURNISSEURS = { P1968: 'Foursquare' };
const HOTES = { be_x_old: 'be-tarask', zh_classical: 'zh-classical', bat_smg: 'bat-smg', fiu_vro: 'fiu-vro', roa_rup: 'roa-rup', roa_tara: 'roa-tara', zh_min_nan: 'zh-min-nan', zh_yue: 'zh-yue', map_bms: 'map-bms', cbk_zam: 'cbk-zam', nds_nl: 'nds-nl' };
/* même écriture d'adresse que Wikipédia (wfUrlencode) */
const adresse = t => encodeURIComponent(String(t).replace(/ /g, '_')).replace(/%2C/g, ',').replace(/%3A/g, ':').replace(/%2F/g, '/').replace(/%3B/g, ';').replace(/%40/g, '@').replace(/%24/g, '$').replace(/'/g, '%27');
/* le fichier donne le titre des articles ; l'interface en direct donne aussi leur adresse, que les règles vérifient */
function commeEnDirect(it) { for (const k of Object.keys(it.sitelinks || {})) { const s = it.sitelinks[k]; if (s && !s.url && /wiki$/.test(k)) { const w = k.slice(0, -4); s.url = 'https://' + (HOTES[w] || w.replace(/_/g, '-')) + '.wikipedia.org/wiki/' + adresse(s.title || ''); } } return it; }
const terre = v => !v || !v.globe || /\/Q2$/.test(v.globe);

/* position, avec la cause quand elle manque : rien n'est écarté sans être compté */
function position(it) { const C = (it.claims || {}).P625; if (!Array.isArray(C) || !C.length) return { cause: 'aucune' }; const m = C[0] && C[0].mainsnak, v = m && m.datavalue && m.datavalue.value; if (!v) return { cause: m && m.snaktype === 'novalue' ? 'dite inexistante' : m && m.snaktype === 'somevalue' ? 'dite inconnue' : 'illisible' };
  if (!isFinite(v.latitude) || !isFinite(v.longitude) || v.latitude === null || v.longitude === null) return { cause: 'illisible' }; if (!terre(v)) return { cause: 'autre astre' }; if (Math.abs(v.latitude) > 90 || Math.abs(v.longitude) > 180) return { cause: 'hors limites' }; return { lat: v.latitude, lng: v.longitude, plusieurs: C.length > 1 }; }

function declarations(it) { const f = {}; for (const P of Object.keys(FOURNISSEURS)) { const L = ((it.claims || {})[P] || []).map(x => x && x.mainsnak && x.mainsnak.datavalue && String(x.mainsnak.datavalue.value)).filter(Boolean); if (L.length) f[P] = [...new Set(L)]; } return f; }
/* identité : tous les noms et alias, toutes langues, normalisés par la règle ; TOUTES les catégories de lieux */
function identite(it, p = position(it)) { if (p.cause) return null; const S = new Set(), aj = l => { const n = _lqNorm(l && l.value); if (n) S.add(n); }; Object.values(it.labels || {}).forEach(aj); Object.values(it.aliases || {}).forEach(a => (a || []).forEach(aj)); return { q: it.id, lat: p.lat, lng: p.lng, noms: [...S] }; }

/* ---------- lieux affichables ----------
   Variantes de la règle, selon la rubrique demandée : « all » (classes suivies), « hiking » (sentiers en plus), « protege » (bâtiment public protégé). */
const VAR = { n: [], h: WD_RUB.hiking, p: X2C_PROT_CLS };
const pourLangue = (it, l) => { const g = new Set([l, 'en', 'mul']), f = o => Object.fromEntries(Object.entries(o || {}).filter(([k]) => g.has(k))); return Object.assign({}, it, { labels: f(it.labels), aliases: f(it.aliases), descriptions: f(it.descriptions) }); };   /* l'interface en direct n'est interrogée que dans ces trois langues */
const sansFin = it => { const c = Object.assign({}, it.claims); delete c.P576; delete c.P3999; return Object.assign({}, it, { claims: c }); };
function fins(it) { const C = []; ['P576', 'P3999'].forEach(p => _wdClaims(it, p).forEach(sn => { const t = _u1bTemps(sn); if (t && !t.aucune) C.push([p, t.date, t.precision]); })); return C; }
function affichable(it) { const co = _wdClaims(it, 'P625').map(_wdVal).find(v => v && isFinite(v.latitude) && isFinite(v.longitude) && Math.abs(v.latitude) <= 90 && Math.abs(v.longitude) <= 180); if (!co || !terre(co)) return null;
  const base = sansFin(it), lire = (v, l) => _x2cAvec(VAR[v], () => lieu2(it.id, pourLangue(base, l), l, 'all', co.latitude, co.longitude, 1)), c = {}; let O = null;
  for (const v of ['n', 'h', 'p']) { if (v === 'p' && !_wdClaims(it, 'P1435').length) continue; const o = lire(v, 'en'); if (o) { c[v] = o.cls; O = O || [v, o]; } } if (!O) return null; if (c.n) { for (const v of ['h', 'p']) if (c[v] && c[v].join() === c.n.join()) delete c[v]; }
  const [v0, b] = O, r = { q: b.q, lat: b.lat, lng: b.lng, c, nb: b.nb, l: {} }; if (b.web) r.web = b.web; if (b.p1968.length) r.p1968 = b.p1968; if (b.alt !== null && b.alt !== undefined) r.alt = b.alt; for (const k of ['occ', 'parties', 'lieu']) if (b[k].length) r[k] = b[k]; r.noms = b.noms; const F = fins(it); if (F.length) r.fin = F;
  const S0 = new Set(b.noms); for (const l of LANGUES) { const o = l === 'en' ? b : lire(v0, l); if (!o) { r.l[l] = null; continue; } const t = [o.nom, o.nom_langue, o.desc, o.wp], S = new Set(o.noms), plus = o.noms.filter(n => !S0.has(n)), moins = b.noms.some(n => !S.has(n)); if (moins) t.push(o.noms, 1); else if (plus.length) t.push(plus); r.l[l] = t; }
  /* deux langues au même texte : écrit une fois */ for (const l of LANGUES) if (l !== 'en' && r.l[l] && r.l.en && JSON.stringify(r.l[l]) === JSON.stringify(r.l.en)) delete r.l[l]; return r; }

/* ---------- lecture : la réponse que le Worker donne aujourd'hui, à partir d'une fiche gardée ----------
   La date de fin est jugée au moment de la LECTURE : un lieu qui ferme demain sera fermé demain, sans refaire la base. */
function finDe(F) { if (!F || !F.length) return null; const C = F.map(([p, date, precision]) => ({ p, date, precision, passe: _u1bPasse({ date, precision }) })), tri = (a, b) => String(a.date).localeCompare(String(b.date)); const sure = C.filter(c => c.passe === true).sort(tri)[0]; if (sure) return { fin: sure }; const doute = C.find(c => c.passe === null); if (doute) return { fin: doute }; const f = C.slice().sort(tri)[0]; return { prevue: { p: f.p, date: f.date, precision: f.precision } }; }
function lire(r, rub, l, dist) { const hik = rub === 'hiking', base = hik ? (r.c.h || r.c.n) : r.c.n; let cls = null, protege = false; if (base && base.some(x => WD_RUB[rub].includes(x))) cls = base; else if ((rub === 'culture' || rub === 'all') && r.c.p) { cls = r.c.p; protege = true; } if (!cls) return null;
  const t = r.l[l] === undefined ? r.l.en : r.l[l]; if (!t) return null; const o = { q: r.q, nom: t[0], nom_langue: t[1], desc: t[2], lat: r.lat, lng: r.lng, dist_m: dist, cls, web: r.web || '', wp: t[3], nb: r.nb, p1968: r.p1968 || [], noms: t[5] ? t[4] : r.noms.concat(t[4] || []), occ: r.occ || [], parties: r.parties || [], lieu: r.lieu || [], alt: r.alt === undefined ? null : r.alt };
  if (protege) o.protege = true; const f = finDe(r.fin); if (f) { if (f.prevue) o.finPrevue = f.prevue; else o._u1bFin = f.fin; } return o; }
/* contrôle fait à la fabrication, sur CHAQUE fiche : la relecture redonne exactement ce que la règle donne en direct, dans toutes les langues et variantes */
function verifier(it, r) { const co = _wdClaims(it, 'P625').map(_wdVal).find(v => v && isFinite(v.latitude) && isFinite(v.longitude) && Math.abs(v.latitude) <= 90 && Math.abs(v.longitude) <= 180), can = o => o && JSON.stringify(Object.keys(o).sort().map(k => [k, k === 'noms' ? o[k].slice().sort() : o[k]])); const E = [];
  for (const l of LANGUES) for (const [v, rub] of [['n', 'all'], ['h', 'hiking'], ['p', 'all']]) { if (v === 'p' && (!_wdClaims(it, 'P1435').length || (r && r.c.n))) continue; const d = _x2cAvec(VAR[v], () => lieu2(it.id, pourLangue(it, l), l, rub, co.latitude, co.longitude, 1)); if (v === 'p' && d) d.protege = true; let x = r && lire(r, rub, l, 0); if (v === 'h' && d && !d.cls.some(c => WD_RUB.hiking.includes(c))) continue; if (v === 'n' && x && x.protege) x = null; if ((can(d) || null) !== (can(x) || null)) E.push([it.id, l, v, can(d), can(x)]); } return E; }
/* élément cité par une de nos bases (identifiant connu d'avance), AVEC OU SANS position */
function cite(it) { const p = position(it), o = { q: it.id, cls: [...new Set(_wdClaims(it, 'P31').map(_wdVal).map(v => v && v.id).filter(Boolean))], nb: Object.keys(it.sitelinks || {}).filter(k => /wiki$/.test(k) && k !== 'commonswiki').length }; if (p.cause) o.sansPosition = p.cause; else { o.lat = p.lat; o.lng = p.lng; } const F = fins(it); if (F.length) o.fin = F; return o; }

return { lire };
})();
/* identite.mjs, 4491e3720ed4e516 */
const { identifier, grille, donnees, TAILLE } = (() => {
/* WD-1 : LA règle d'identité (route /lieu/qid du Worker), à UN SEUL endroit. Servie à la fabrication (nos bases) et par le serveur (fournisseurs en direct) : mêmes réponses, aucun fournisseur privilégié.
   1. l'élément Wikidata qui déclare l'identifiant du fournisseur, s'il est seul au monde à le déclarer et à 1 km au plus ;
   2. sinon, le seul élément à 250 m au plus dont un nom ou un alias, dans n'importe quelle langue, est identique au nom du lieu.
   Quatre réponses, jamais confondues : trouvé ; ambigu (« plusieurs candidats ») ; absence confirmée (« aucun element », tout a été lu) ; « nom trop court ». Une panne n'est PAS une réponse : c'est l'appelant qui la dit (« wikidata_indisponible »). */
/* voisins(lat, lng, m) -> éléments { q, lat, lng, noms } à m mètres au plus (ou un peu plus) ; declare(propriété, valeur) -> TOUS les éléments du monde { q, lat, lng } qui la déclarent, lat = null si l'élément n'a pas de position */
function identifier(x, voisins, declare) { const ids = x.ids || {}, V0 = String(x.n || '').slice(0, 150);
  for (const P of Object.keys(ids)) { if (!ids[P]) continue; const L = declare(P, String(ids[P])); if (L.length === 1 && L[0].lat !== null) { const d = _lqDist(x.a, x.o, L[0].lat, L[0].lng); if (d <= LQ_P1968_M) return { qid: L[0].q, preuve: P.toLowerCase(), dist_m: Math.round(d) }; } }
  const V = _lqVariantes(V0); if (!V.length) return { qid: null, raison: 'nom trop court' }; const bons = []; for (const e of voisins(x.a, x.o, LQ_RAYON_M)) { if (_lqDist(x.a, x.o, e.lat, e.lng) <= LQ_RAYON_M && V.some(v => e.noms.includes(v))) bons.push(e); }
  if (bons.length === 1) { const e = bons[0]; return { qid: e.q, preuve: 'libelle', libelle: V.find(v => e.noms.includes(v)), dist_m: Math.round(_lqDist(x.a, x.o, e.lat, e.lng)) }; } return { qid: null, raison: bons.length ? 'plusieurs candidats' : 'aucun element' }; }
/* WD-03 — les données EXACTES dont dépend une preuve : identifiant (avec sa base), nom et position, écrits d'une seule façon. Leur empreinte est gardée avec la preuve ; une seule lettre ou un seul mètre de différence, et la preuve ne vaut plus rien. */
function donnees(i, n, a, o) { n = String(n || '').trim().slice(0, 150); if (!i || !n || a == null || o == null || !isFinite(a) || !isFinite(o)) return null; return JSON.stringify([String(i), n, +(+a).toFixed(6), +(+o).toFixed(6)]); }
const TAILLE = 8;   /* octets gardés de l'empreinte SHA-256 */
/* grille : tous les éléments d'un rayon, sans jamais en oublier un */
const PAS = 0.02, R = 6371000;
function grille(E) { const G = new Map(), cle = (a, o) => a * 100000 + o, no = Math.round(360 / PAS), oi = o => ((Math.floor(o / PAS) % no) + no) % no; for (const e of E) { const k = cle(Math.floor(e.lat / PAS), oi(e.lng)), L = G.get(k); if (L) L.push(e); else G.set(k, [e]); }
  return (lat, lng, m) => { const out = [], dA = m * 1.01 / R * 180 / Math.PI, a0 = Math.floor((lat - dA) / PAS), a1 = Math.floor((lat + dA) / PAS), cos = Math.cos(Math.min(90, Math.abs(lat) + dA) * Math.PI / 180), dO = cos < 1e-6 ? 180 : Math.min(180, dA / cos), n = Math.min(no, Math.floor((lng + dO) / PAS) - Math.floor((lng - dO) / PAS) + 1), o0 = Math.floor((lng - dO) / PAS); for (let a = a0; a <= a1; a++) for (let i = 0; i < n; i++) { const L = G.get(cle(a, (((o0 + i) % no) + no) % no)); if (L) for (const e of L) out.push(e); } return out; }; }

return { identifier, grille, donnees, TAILLE };
})();
/* tuiles-lecture.mjs, 26ad7695166b8dc7 */
const { distTuile, cleTuile, sureLoin, boite } = (() => {
/* WD-1 : partie des tuiles utile à la lecture, sans aucun module de Node (Worker, téléphone). */
const COTE = 8, ZMAX = 8, SEAUX = 32, BI = Math.ceil(180 / COTE), BO = 360 / COTE; const cote = z => COTE / 2 ** z;
const borne = (x, n) => Math.max(0, Math.min(n - 1, x)); const cleTuile = (z, lat, lng) => { const c = cote(z), k = 2 ** z; return z + '_' + borne(Math.floor((lat + 90) / c), BI * k) + '_' + borne(Math.floor((lng + 180) / c), BO * k); };
const boite = cle => { const [z, i, j] = cle.split('_').map(Number), c = cote(z); return [i * c - 90, j * c - 180, (i + 1) * c - 90, (j + 1) * c - 180]; };
/* distance (m) d'un point à une tuile, jamais surestimée */
const R = 6371000, km = (a, b, c, d) => { const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 2 * R * Math.asin(Math.min(1, Math.sqrt(x))); };
/* tri rapide avant le calcul exact : vrai seulement si la tuile est SÛREMENT à plus de m mètres. Écart de latitude, puis borne basse de la distance pour l'écart de longitude (formule de haversine, latitude la plus haute des deux). b = boite(clé) */
function sureLoin(lat, lng, b, m) { const r = Math.PI / 180, S = (m + 20) / 0.995 + 1 /* même marge que distTuile */, dA = lat < b[0] ? b[0] - lat : lat > b[2] ? lat - b[2] : 0; if (dA * r * R > S) return true; const l = ((lng - b[1]) % 360 + 360) % 360, w = b[3] - b[1]; if (l <= w) return false; const dl = Math.min(l - w, 360 - l), c = Math.cos(Math.min(90, Math.max(Math.abs(lat), Math.abs(b[0]), Math.abs(b[2]))) * r); return 2 * R * Math.asin(Math.min(1, c * Math.sin(dl * r / 2))) > S; }
function distTuile(lat, lng, cle) { const [a0, o0, a1, o1] = boite(cle); let m = Infinity; for (const L of [lng, lng - 360, lng + 360]) { if (L >= o0 && L <= o1) { m = Math.min(m, lat < a0 ? (a0 - lat) * Math.PI / 180 * R : lat > a1 ? (lat - a1) * Math.PI / 180 * R : 0); continue; } for (const b of [o0, o1]) { const dl = Math.abs(b - L) * Math.PI / 180, p = Math.atan2(Math.tan(lat * Math.PI / 180), Math.cos(Math.min(dl, Math.PI))) * 180 / Math.PI; for (const la of [a0, a1, Math.min(a1, Math.max(a0, lat)), Math.min(a1, Math.max(a0, p))]) m = Math.min(m, km(lat, L, la, b)); } } return Math.max(0, m * 0.995 - 20); }

return { distTuile, cleTuile, sureLoin, boite };
})();
/* lecture.mjs, 35dd0166de3a4ccb */
const { base } = (() => {
/* WD-1 : lecture de la base Wikidata. Même code pour le serveur (Worker), le téléphone et le banc. « charger(chemin) » rend les octets, ou lève une erreur.
   Trois services :
   - lieux(lat, lng, km, rubrique, langue)  : la réponse actuelle de /lieu/wd, sans plafond de 50 ;
   - resoudre([{ i, n, a, o, ids }])         : la réponse actuelle de /lieu/qid, pour N'IMPORTE QUEL fournisseur en direct (Foursquare, et les suivants) ;
   - preuve(base, version, identifiant, …)   : ce que la fabrication a trouvé pour une fiche de nos bases.
   Une lecture impossible n'est jamais une absence : elle est dite « wikidata_indisponible », avec incomplet = true. */
const dec = new TextDecoder(), hex = async b => [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(x => x.toString(16).padStart(2, '0')).join('');
/* empreintes rangées dans l'ordre à la fabrication : recherche par moitiés dans la chaîne elle-même (32 Ko par fichier au lieu d'un ensemble de milliers de petits textes) */
const contient = (e, x) => { let a = 0, z = e.length / TAILLE - 1; while (a <= z) { const m = (a + z) >> 1, y = e.slice(m * TAILLE, m * TAILLE + TAILLE); if (y === x) return true; if (y < x) a = m + 1; else z = m - 1; } return false; };
function base(charger, opt = {}) { const memos = { petits: new Map(), identite: new Map() }, maxi = { petits: opt.max || 24, identite: opt.maxIdentite || 4 }; let S = null;   /* un fichier d'identité ouvert pèse bien plus lourd que les autres : 4 au plus à la fois */
  const objet = (g, t, lireTexte) => { const c = g + '/' + t[0] + '-' + t[2] + (g === 'identite' ? '.txt' : '.json'), fam = g === 'identite' ? 'identite' : 'petits', memo = memos[fam], max = maxi[fam]; let p = memo.get(c); if (p) { memo.delete(c); memo.set(c, p); return p; } p = (async () => { const b = await charger(c); if (!(await hex(b)).startsWith(t[2])) throw new Error('empreinte : ' + c); return lireTexte(dec.decode(b)); })(); memo.set(c, p); p.catch(() => memo.delete(c)); while (memo.size > max) memo.delete(memo.keys().next().value); return p; };
  const sommaire = () => S || (S = (async () => { const c = opt.generation ? await opt.generation() : JSON.parse(dec.decode(await charger('courante.json'))); if (!c || !/^[\w.-]{1,60}$/.test(c.version || '') || !/^[0-9a-f]{64}$/.test(c.sommaire || '')) throw new Error('pointeur'); const b = await charger('generations/' + c.version + '.json');   /* sommaire rangé sous le nom de sa version : une génération plus récente ne l'efface pas */ if (await hex(b) !== c.sommaire) throw new Error('sommaire'); const s = JSON.parse(dec.decode(b)); if (s.version !== c.version) throw new Error('version'); s.par = {}; s.boites = {}; for (const g of ['lieux', 'identite']) s.boites[g] = s.tuiles[g].map(t => boite(t[0])); for (const g in s.tuiles) s.par[g] = new Map(s.tuiles[g].map(t => [t[0], t])); return s; })().catch(e => { S = null; throw e; }));
  const autour = (s, g, lat, lng, m) => s.tuiles[g].filter((t, k) => !sureLoin(lat, lng, s.boites[g][k], m) && distTuile(lat, lng, t[0]) <= m), texteIdentite = t => t.split('\n').map(l => { const [q, a, o, n] = l.split('\t'); return { q, lat: +a, lng: +o, noms: n ? n.split('|') : [] }; });
  async function lieux(lat, lng, km, rub, lang) { km = Math.round(km); if (!(km >= WD_KM_MIN && km <= WD_KM_MAX) || !Object.hasOwn(WD_RUB, rub)) return { erreur: 'parametres' }; const o = { v: 2, rub, km, lieux: [], total: 0, sature: false, recus: 0, incomplet: false }; let s; try { s = await sommaire(); const L = await Promise.all(autour(s, 'lieux', lat, lng, km * 1000).map(t => objet('lieux', t, JSON.parse))); for (const l of L) for (const r of l) { const d = _wdDist(lat, lng, r.lat, r.lng); if (d > km * 1000) continue; const x = lire(r, rub, lang, Math.round(d)); if (x) o.lieux.push(x); } } catch (e) { return { v: 2, rub, km, lieux: [], incomplet: true }; }
    o.lieux.sort((a, b) => b.nb - a.nb || (+a.q.slice(1)) - (+b.q.slice(1))); o.total = o.recus = o.lieux.length; o.version = s.version; return _u1bSeparer(o); }
  async function resoudre(L) { const out = []; let incomplet = false; for (const x of L) { try { const s = await sommaire(), Fo = x.ids && Object.values(x.ids).some(Boolean) ? await objet('fournisseurs', s.tuiles.fournisseurs[0], JSON.parse) : {}, E = (await Promise.all(autour(s, 'identite', x.a, x.o, LQ_P1968_M).map(t => objet('identite', t, y => { const l = texteIdentite(y); return grille(l); })))); const r = identifier(x, (a, o, m) => E.flatMap(g => g(a, o, m)), (P, v) => ((Fo[P] || {})[v] || []).map(z => ({ q: 'Q' + z[0], lat: z[1], lng: z[2] }))); out.push(Object.assign({ i: x.i }, r)); } catch (e) { incomplet = true; out.push({ i: x.i, qid: null, raison: 'wikidata_indisponible' }); } } return { v: 1, lieux: out, incomplet }; }
  /* preuve d'une fiche de nos bases. « absence » seulement si CETTE fiche, avec CE nom et CETTE position, a été examinée. Fiche inconnue, renommée, déplacée, d'une autre version ou hors zone : « non calculee » (WD-03) */
  const non = { etat: 'non calculee' }; async function preuve(nomBase, version, i, n, a, o) { const s = await sommaire(), d = donnees(i, n, a, o); if (!d || !Object.hasOwn(s.bases, nomBase) || s.bases[nomBase] !== version || String(i).split(':')[0] !== nomBase) return non; [, n, a, o] = JSON.parse(d); let t = null; for (let z = 0; z <= 8 && !t; z++) t = s.par.preuves.get(cleTuile(z, a, o)) || null; if (!t) return non;
    const p = await objet('preuves', t, y => { const j = JSON.parse(y), b = atob(j.e); if (b.length !== t[1] * TAILLE) throw new Error('preuves incomplètes'); return { t: j.t, a: j.a, c: j.c, e: b }; }), h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(d))).subarray(0, TAILLE); if (!contient(p.e, String.fromCharCode(...h))) return non;
    if (Object.hasOwn(p.t, i)) { const r = p.t[i]; return { etat: 'trouve', qid: 'Q' + r[0], preuve: 'libelle', dist_m: r[1], libelle: _lqVariantes(n)[r[2]] }; } if (p.a.includes(i)) return { etat: 'ambigu', qid: null, raison: 'plusieurs candidats' }; if (p.c.includes(i)) return { etat: 'nom trop court', qid: null, raison: 'nom trop court' }; return { etat: 'absence', qid: null, raison: 'aucun element' }; }
  /* élément cité par une de nos bases */
  async function cite(q) { const s = await sommaire(), n = +String(q).slice(1), t = s.par.cites.get(String(n % 512)); if (!t) return { etat: 'jamais cite' }; const o = await objet('cites', t, JSON.parse); if (o.lus[n]) return Object.assign({ etat: 'lu', q }, o.lus[n]); const r = o.absents[n]; return r ? Object.assign({ q }, r) : { etat: 'jamais cite' }; }
  /* LA réponse aux fiches { i, n, a, o, f }, dans leur ordre : preuve déjà calculée si leurs données sont EXACTEMENT celles examinées ; sinon la règle est appliquée. Utilisée telle quelle par le téléphone et par le Worker de secours. */
  const REP = new Set(['trouve', 'ambigu', 'absence', 'nom trop court']);
  async function repondre(items) { const s = await sommaire(), out = new Array(items.length), reste = []; for (let k = 0; k < items.length; k++) { const x = items[k], b = String(x.i).split(':')[0], v = Object.hasOwn(s.bases, b) ? await preuve(b, s.bases[b], x.i, x.n, x.a, x.o) : null; if (v && REP.has(v.etat)) { const { etat, ...r } = v; out[k] = Object.assign({ i: x.i }, r); } else reste.push([cleTuile(4, x.a, x.o), k]); }
    reste.sort((x, y) => x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : x[1] - y[1]); let incomplet = false; for (const [, k] of reste) { const x = items[k], j = await resoudre([{ i: x.i, n: x.n, a: x.a, o: x.o, ids: { P1968: String(x.f || '') } }]); incomplet = incomplet || j.incomplet; out[k] = j.lieux[0]; } return { v: 1, version: s.version, lieux: out, incomplet, calculees: reste.length }; }
  return { sommaire, lieux, resoudre, repondre, preuve, cite }; }

return { base };
})();
return { base, variantes: _lqVariantes, dist: _wdDist, passe: _u1bPasse };
})();

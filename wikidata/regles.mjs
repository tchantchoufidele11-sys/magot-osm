/* Règles du Worker, copiées à l'octet (worker-test-sirene1.js, MD5 c3ee06c661d1e76278b95a9fd97683eb) : une seule lecture d'un élément Wikidata, ici et dans l'application. Ne pas modifier à la main. */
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
WD_RUB.hiking = ["Q2143825", "Q13405588", "Q131415018", "Q3478758", "Q137104915"];
const X2C_PROT_CLS = ["Q1220959"], X2C_PROT_MAX = 10, X2C_PROT_RUBS = new Set(["culture", "all"]);
function _x2cAvec(extra, fn) { if (!extra.length) return fn(); const a = WD_RUB.all; WD_RUB.all = a.concat(extra); try { return fn(); } finally { WD_RUB.all = a; } }
function _lqNorm(s) { return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim(); }
export { WD_RUB, WD_HEBERGEMENT, X2C_PROT_CLS, _wdLieu2, _x2cAvec, _wdClaims, _wdVal, _wdDist, _lqNorm };

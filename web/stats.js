/* Muad'Dib — les stats : ce que tu lis, combien, comment, et quand ces livres ont été écrits. */
"use strict";
(() => {
const { $, $$, esc } = MD;
const S = MD, P = S.pages;

// une ligne par livre lu (dernière lecture terminée), avec tout ce qu'il faut pour compter
function donnees(an) {
  const titres = S.vivants(S.moi.titres);
  const lectures = S.lectures();
  const rangs = [];
  const vus = new Set();
  const parLivre = {};
  for (const x of S.seances()) { const p = parLivre[x.cle] = parLivre[x.cle] || { min: 0, pages: 0 }; p.min += x.minutes || 0; p.pages += Math.max(0, (x.page_fin || 0) - (x.page_debut || 0)); }
  const vit = S.reglage("vitesse", null) || 40;
  // le temps d'un livre : les séances chronométrées, plus une estimation pour les pages lues sans chrono
  const minutesDe = (cle, pages, heures) => heures ? heures * 60 : parLivre[cle] ? parLivre[cle].min + Math.max(0, pages - parLivre[cle].pages) / vit * 60 : pages ? pages / vit * 60 : 0;
  for (const e of lectures) {
    if (e.abandon) continue;
    if (an && !(e.date || "").startsWith(an)) continue;
    const m = S.info(e.cle) || {};
    const t = titres[e.cle] || {};
    const pages = e.pages || t.pages || m.pgfr || m.pg || 0;
    const diff = t.difficulte || m.diff || null;
    rangs.push({ cle: e.cle, m, t, e, pages, note: e.note ?? t.note, date: e.date || "", jours: S.jours(e.debut, e.date), relu: !!e.relecture, premier: !vus.has(e.cle),
      minutes: minutesDe(e.cle, pages, e.heures), mesure: !!(e.heures || parLivre[e.cle]), diff });
    vus.add(e.cle);
  }
  // les livres marqués lus sans lecture datée
  if (!an) for (const [c, t] of Object.entries(titres)) if ((t.lu || t.etat === "lu") && !vus.has(c)) {
    const m = S.info(c) || {};
    const pages = t.pages || m.pgfr || m.pg || 0;
    rangs.push({ cle: c, m, t, e: {}, pages, note: t.note, date: "", jours: null, relu: false, premier: true, minutes: minutesDe(c, pages), diff: t.difficulte || m.diff || null });
  }
  return { rangs, abandons: lectures.filter(e => e.abandon && (!an || (e.date || "").startsWith(an))) };
}
const moyenne = l => l.length ? l.reduce((a, b) => a + b, 0) / l.length : null;

// barres horizontales simples (le libellé, la barre, la valeur)
function barres(items, o = {}) {
  const max = Math.max(1, ...items.map(x => x.v));
  return `<div class="barres">${items.map(x => `<${x.lien ? `a href="${x.lien}"` : "div"} class="barre-l"><span class="b-lib">${esc(x.lib)}</span><span class="b-piste"><i style="width:${Math.max(1.5, 100 * x.v / max)}%${x.couleur ? `;background:${x.couleur}` : ""}"></i></span><span class="b-val">${x.txt ?? S.fmtNombre(x.v)}</span></${x.lien ? "a" : "div"}>`).join("")}</div>`;
}
// colonnes (mois, années)
function colonnes(items, o = {}) {
  const max = Math.max(1, ...items.map(x => x.v));
  return `<div class="colonnes${o.serre ? " serre" : ""}">${items.map(x => `<div class="col" title="${esc(x.titre || `${x.lib} : ${x.v}`)}"><span class="col-v">${x.v ? (x.txt ?? x.v) : ""}</span><i style="height:${x.v ? Math.max(3, 100 * x.v / max) : 0}%"></i><span class="col-lib">${esc(x.lib)}</span></div>`).join("")}</div>`;
}

P.stats = async (vue, args, params) => {
  const an = params.an || "";
  const lectures = S.lectures().filter(e => !e.abandon && e.date);
  const annees = [...new Set(lectures.map(e => e.date.slice(0, 4)))].sort().reverse();
  const { rangs, abandons } = donnees(an);
  const notes = rangs.map(r => r.note).filter(n => n != null);
  const pages = rangs.reduce((s, r) => s + r.pages, 0);
  const minutes = rangs.reduce((s, r) => s + r.minutes, 0);
  const duree = moyenne(rangs.map(r => r.jours).filter(Boolean));
  const ecarts = rangs.filter(r => r.note != null && r.m.np).map(r => r.note - r.m.np);
  vue.innerHTML = `<header class="entete"><h1>Stats</h1></header>
    <div class="onglets"><a href="#/stats" class="${!an ? "actif" : ""}">Toujours</a>${annees.map(a => `<a href="#/stats?an=${a}" class="${a === an ? "actif" : ""}">${a}</a>`).join("")}</div>
    ${!rangs.length ? S.vide(an ? `Aucune lecture terminée en ${an}.` : "Pas encore de lecture terminée : tes stats apparaîtront ici.") + blocTemps(an) : `
    <div class="tuiles">
      <div class="tuile"><b>${S.fmtNombre(rangs.length)}</b><span>livres</span></div>
      <div class="tuile"><b>${S.fmtNombre(pages)}</b><span>pages</span></div>
      <div class="tuile"><b>${S.fmtNombre(Math.round(minutes / 60))} h</b><span>de lecture${rangs.every(r => r.mesure) ? "" : " (en partie estimées)"}</span></div>
      <div class="tuile"><b>${notes.length ? S.fmtNote(moyenne(notes)) : "–"}</b><span>note moyenne</span></div>
      <div class="tuile"><b>${duree ? S.fmtNombre(Math.round(duree)) : "–"}</b><span>jours par livre</span></div>
      <div class="tuile"><b>${S.fmtNombre(abandons.length)}</b><span>abandon${abandons.length > 1 ? "s" : ""}</span></div>
    </div>
    ${an ? `<p class="bilan-lien"><a class="bouton" href="#/bilan?an=${an}">Le bilan de ${an}</a></p>` : ""}
    ${blocTemps(an)}
    ${an ? `<section class="carte"><h2>Mois par mois</h2>${colonnes(S.MOIS.map((mo, i) => { const l = rangs.filter(r => r.date.slice(5, 7) === String(i + 1).padStart(2, "0")); return { lib: mo.slice(0, 3), v: l.length, titre: `${mo} : ${S.pluriel(l.length, "livre")}, ${S.fmtNombre(l.reduce((s, r) => s + r.pages, 0))} pages` }; }))}</section>`
      : annees.length > 1 ? `<section class="carte"><h2>Année par année</h2>${colonnes([...annees].reverse().map(a => { const l = rangs.filter(r => r.date.startsWith(a)); return { lib: a, v: l.length, titre: `${a} : ${S.pluriel(l.length, "livre")}, ${S.fmtNombre(l.reduce((s, r) => s + r.pages, 0))} pages` }; }))}</section>` : ""}
    <section class="carte"><h2>Années de parution</h2><p class="mini discret">Touche une année pour voir les livres écrits cette année-là.</p><div data-frise></div></section>
    <div class="deux-cartes">
      <section class="carte"><h2>Genres</h2>${blocGenres(rangs)}</section>
      <section class="carte"><h2>Auteurs</h2>${blocAuteurs(rangs)}</section>
      <section class="carte"><h2>Tes notes</h2>${colonnes([...Array(10)].map((_, i) => ({ lib: String(i + 1), v: notes.filter(n => Math.ceil(n) === i + 1).length })), { serre: true })}
        ${ecarts.length >= 3 ? `<p class="mini discret">Par rapport aux autres lecteurs, tu notes en moyenne ${moyenne(ecarts) >= 0 ? "+" : "−"}${S.fmtNote(Math.abs(moyenne(ecarts)))}.</p>` : ""}</section>
      <section class="carte"><h2>Longueur</h2>${barres([["court", "Moins de 200 pages", 0, 199], ["moyen", "200 à 400", 200, 399], ["long", "400 à 700", 400, 699], ["pave", "Plus de 700", 700, 1e9]].map(([k, l, a, b]) => { const x = rangs.filter(r => r.pages >= a && r.pages <= b && r.pages); const nm = moyenne(x.map(r => r.note).filter(n => n != null)); return { lib: l, v: x.length, txt: `${x.length}${nm != null ? ` · ${S.fmtNote(nm)}` : ""}` }; }))}
        <p class="mini discret">Le livre le plus long : ${(() => { const r = [...rangs].sort((a, b) => b.pages - a.pages)[0]; return r && r.pages ? `<a class="lien" href="#/livre/${r.cle}">${esc(S.titre(r.m))}</a> (${S.fmtNombre(r.pages)} pages)` : "–"; })()}</p></section>
      <section class="carte"><h2>Difficulté</h2>${barres([1, 2, 3, 4, 5].map(i => { const x = rangs.filter(r => r.diff && Math.round(r.diff) === i); const nm = moyenne(x.map(r => r.note).filter(n => n != null)); return { lib: S.niveauDiff(i), v: x.length, txt: `${x.length}${nm != null ? ` · ${S.fmtNote(nm)}` : ""}` }; }))}</section>
      <section class="carte"><h2>Formats</h2>${barres(S.FORMATS.map(([k, l]) => ({ lib: l, v: rangs.filter(r => (r.e.format || r.t.format) === k).length })).concat([{ lib: "Non précisé", v: rangs.filter(r => !(r.e.format || r.t.format)).length }]).filter(x => x.v))}</section>
    </div>
    <section class="carte"><h2>Tes mieux notés${an ? " de " + an : ""}</h2><div class="lignes">${[...rangs].filter(r => r.note != null).sort((a, b) => b.note - a.note).slice(0, 10).map(r => S.ligne(r.cle, { droite: `<span class="badge moi">${S.fmtNote(r.note)}</span>` })).join("")}</div></section>`}`;
  if (rangs.length) frise($("[data-frise]", vue), rangs);
};
// le temps de lecture mesuré par les séances : jour par jour, semaine par semaine, et le moment de la journée
function blocTemps(an) {
  const l = S.seances().filter(x => !an || (x.jour || "").startsWith(an));
  if (!l.length) return "";
  const total = l.reduce((s, x) => s + (x.minutes || 0), 0);
  const jour = d => d.toISOString().slice(0, 10);
  const parJour = {};
  for (const x of l) parJour[x.jour] = (parJour[x.jour] || 0) + (x.minutes || 0);
  const fin = an && an !== String(new Date().getFullYear()) ? new Date(+an, 11, 31, 12) : new Date();
  const jours = [...Array(14)].map((_, i) => { const d = new Date(fin); d.setDate(d.getDate() - 13 + i); return d; });
  const lundi = d => { const x = new Date(d); x.setHours(12); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x; };
  const semaines = [...Array(12)].map((_, i) => { const d = lundi(fin); d.setDate(d.getDate() - 7 * (11 - i)); return d; });
  const minSemaine = d => { let s = 0; for (let i = 0; i < 7; i++) { const x = new Date(d); x.setDate(x.getDate() + i); s += parJour[jour(x)] || 0; } return s; };
  const moments = [["Le matin", 5, 12], ["L'après-midi", 12, 18], ["Le soir", 18, 23], ["La nuit", 23, 29]];
  const parMoment = moments.map(([lib, a, b]) => ({ lib, v: Math.round(l.filter(x => { const h = x.heure < 5 ? x.heure + 24 : x.heure; return h >= a && h < b; }).reduce((s, x) => s + x.minutes, 0)) }));
  const meilleur = [...parMoment].sort((a, b) => b.v - a.v)[0];
  const pages = l.reduce((s, x) => s + Math.max(0, (x.page_fin || 0) - (x.page_debut || 0)), 0);
  const actifs = Object.keys(parJour).length;
  return `<section class="carte"><h2>Ton temps de lecture</h2>
    <p class="muet">${S.dureeExacte(total)} en ${S.pluriel(l.length, "séance")}, sur ${S.pluriel(actifs, "jour")}${pages && total >= 10 ? ` · ${S.fmtNombre(Math.round(pages / (total / 60)))} pages par heure` : ""} · ${S.dureeExacte(total / l.length)} par séance en moyenne</p>
    <div class="deux-cartes plat">
      <div><h3 class="mini muet">Les 14 derniers jours</h3>${colonnes(jours.map(d => { const v = Math.round(parJour[jour(d)] || 0); return { lib: S.JOURS_COURTS[d.getDay()], v, txt: v ? `${v}` : "", titre: `${S.fmtDate(jour(d))} : ${v ? S.dureeExacte(v) : "pas de lecture"}` }; }), { serre: true })}</div>
      <div><h3 class="mini muet">Les 12 dernières semaines</h3>${colonnes(semaines.map((d, i) => { const v = Math.round(minSemaine(d)); return { lib: i % 3 === 2 ? `${d.getDate()}/${d.getMonth() + 1}` : "", v, txt: v ? (v >= 60 ? `${Math.round(v / 60)} h` : `${v}`) : "", titre: `Semaine du ${S.fmtDate(jour(d))} : ${v ? S.dureeExacte(v) : "pas de lecture"}` }; }), { serre: true })}</div>
    </div>
    <h3 class="mini muet">Ton moment pour lire</h3>${barres(parMoment.map(x => ({ ...x, txt: x.v ? S.dureeExacte(x.v) : "–" })))}
    ${meilleur.v ? `<p class="mini discret">C'est ${meilleur.lib.toLowerCase()} que tu lis le plus.</p>` : ""}</section>`;
}
S.JOURS_COURTS = ["di", "lu", "ma", "me", "je", "ve", "sa"];
function blocGenres(rangs) {
  const par = {};
  for (const r of rangs) for (const g of r.m.g || []) (par[g] = par[g] || []).push(r);
  const l = Object.entries(par).sort((a, b) => b[1].length - a[1].length).slice(0, 10);
  return l.length ? barres(l.map(([g, x]) => { const nm = moyenne(x.map(r => r.note).filter(n => n != null)); return { lib: S.genre(g), v: x.length, txt: `${x.length}${nm != null ? ` · ${S.fmtNote(nm)}` : ""}`, lien: `#/decouvrir/explorer?genre=${g}` }; })) : `<p class="muet">Les genres arrivent avec les fiches des livres.</p>`;
}
function blocAuteurs(rangs) {
  const par = {};
  for (const r of rangs) (r.m.au || []).slice(0, 1).forEach((a, i) => { const id = r.m.aid?.[i] || a; (par[id] = par[id] || { nom: a, l: [] }).l.push(r); });
  const l = Object.entries(par).sort((a, b) => b[1].l.length - a[1].l.length || (moyenne(b[1].l.map(r => r.note ?? 0)) - moyenne(a[1].l.map(r => r.note ?? 0)))).slice(0, 10);
  return barres(l.map(([id, x]) => { const nm = moyenne(x.l.map(r => r.note).filter(n => n != null)); return { lib: x.nom, v: x.l.length, txt: `${x.l.length}${nm != null ? ` · ${S.fmtNote(nm)}` : ""}`, lien: id.startsWith("OL") ? `#/auteur/${id}` : null }; }));
}
// la frise des années de parution : une colonne par année, cliquable, regroupée avant 1900
function frise(z, rangs) {
  const cle = r => r.m.a ? (r.m.a < 1900 ? 1890 : r.m.a) : null;
  const par = new Map();
  for (const r of rangs) { const a = cle(r); if (a) (par.get(a) || par.set(a, []).get(a)).push(r); }
  if (!par.size) { z.innerHTML = `<p class="muet">Les années de parution arrivent avec les fiches des livres.</p>`; return; }
  const ans = [...par.keys()].sort((a, b) => a - b);
  const tous = [];
  for (let a = ans[0]; a <= ans[ans.length - 1]; a++) if (a === 1890 || a >= 1900) tous.push(a);
  const max = Math.max(...[...par.values()].map(l => l.length));
  const choisie = S.filtres.frise && par.has(S.filtres.frise) ? S.filtres.frise : [...par.entries()].sort((a, b) => b[1].length - a[1].length)[0][0];
  const decs = [...new Set(tous.map(a => a === 1890 ? "avant 1900" : String(Math.floor(a / 10) * 10)))];
  z.innerHTML = `<div class="puces frise-dec">${decs.map(d => `<button class="puce" data-dec="${d}">${d === "avant 1900" ? d : d.slice(2) + "s"}</button>`).join("")}</div>
    <div class="frise" data-f>${tous.map(a => { const l = par.get(a) || []; const nm = moyenne(l.map(r => r.note).filter(n => n != null));
      return `<button class="frise-an${a === choisie ? " actif" : ""}${l.length ? "" : " vide"}" data-an="${a}" ${l.length ? "" : "disabled"} title="${a === 1890 ? "avant 1900" : a} : ${S.pluriel(l.length, "livre")}${nm != null ? `, moyenne ${S.fmtNote(nm)}` : ""}"><i style="height:${l.length ? Math.max(8, 100 * l.length / max) : 2}%"></i><span>${a === 1890 ? "<1900" : a % 10 === 0 || a === choisie ? a : ""}</span></button>`; }).join("")}</div>
    <div data-detail></div>`;
  const montrer = a => {
    S.filtres.frise = a;
    $$(".frise-an", z).forEach(b => b.classList.toggle("actif", +b.dataset.an === a));
    const l = (par.get(a) || []).slice().sort((x, y) => (y.note ?? -1) - (x.note ?? -1));
    $("[data-detail]", z).innerHTML = `<div class="frise-detail"><h3>${a === 1890 ? "Avant 1900" : a}</h3><div class="lignes">${l.map(r => S.ligne(r.cle, { droite: r.note != null ? `<span class="badge moi">${S.fmtNote(r.note)}</span>` : "" })).join("")}</div></div>`;
  };
  $("[data-f]", z).onclick = e => { const b = e.target.closest("[data-an]"); if (b && !b.disabled) montrer(+b.dataset.an); };
  $$("[data-dec]", z).forEach(b => b.onclick = () => { const a = b.dataset.dec === "avant 1900" ? 1890 : +b.dataset.dec; const x = $(`[data-an="${a}"]`, z) || $(".frise-an:not(.vide)", z); x?.scrollIntoView({ inline: "start", block: "nearest", behavior: "smooth" }); });
  montrer(choisie);
  requestAnimationFrame(() => $(".frise-an.actif", z)?.scrollIntoView({ inline: "center", block: "nearest" }));
}
})();

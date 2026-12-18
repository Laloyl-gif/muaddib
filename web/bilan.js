/* Muad'Dib — le bilan d'une année : les chiffres, les tops, et le mur de toutes les couvertures lues. */
"use strict";
(() => {
const { $, esc } = MD;
const S = MD, P = S.pages;
const moyenne = l => l.length ? l.reduce((a, b) => a + b, 0) / l.length : null;

function lecturesDe(an) {
  const titres = S.vivants(S.moi.titres);
  const seances = {};
  for (const x of S.seances()) { const s = seances[x.cle] = seances[x.cle] || { min: 0, pages: 0, n: 0 }; s.min += x.minutes || 0; s.pages += Math.max(0, (x.page_fin || 0) - (x.page_debut || 0)); s.n++; }
  const vit = S.reglage("vitesse", null) || 40;
  return S.lectures().filter(e => !e.abandon && (e.date || "").startsWith(an)).map(e => {
    const m = S.info(e.cle) || { k: e.cle }, t = titres[e.cle] || {};
    const pages = e.pages || t.pages || m.pgfr || m.pg || 0;
    const se = seances[e.cle];
    const minutes = e.heures ? e.heures * 60 : se ? se.min + Math.max(0, pages - se.pages) / vit * 60 : pages / vit * 60;
    return { cle: e.cle, m, t, e, pages, note: e.note ?? t.note, coeur: !!t.coeur, date: e.date, jours: S.jours(e.debut, e.date), minutes };
  }).sort((a, b) => a.date.localeCompare(b.date));
}

function carteTop(titre, r, detail) {
  if (!r) return "";
  return `<a class="bl-top" href="#/livre/${r.cle}">${S.couverture(r.m, "M")}<span><small>${esc(titre)}</small><b>${esc(S.titre(r.m))}</b><span class="muet">${esc(S.auteurs(r.m))}</span><em>${detail}</em></span></a>`;
}

P.bilan = async (vue, args, params) => {
  const annees = [...new Set(S.lectures().filter(e => !e.abandon && e.date).map(e => e.date.slice(0, 4)))].sort().reverse();
  const an = params.an || annees[0] || String(new Date().getFullYear());
  const l = lecturesDe(an);
  const onglets = `<div class="onglets">${annees.map(a => `<a href="#/bilan?an=${a}" class="${a === an ? "actif" : ""}">${a}</a>`).join("")}</div>`;
  if (!l.length) {
    vue.innerHTML = `<header class="entete"><h1>Bilan ${esc(an)}</h1></header>${onglets}${S.vide(`Aucune lecture terminée en ${an} : le bilan se remplit à chaque livre fini.`)}`;
    return;
  }
  const pages = l.reduce((s, r) => s + r.pages, 0);
  const minutes = l.reduce((s, r) => s + r.minutes, 0);
  const notes = l.map(r => r.note).filter(n => n != null);
  const coeurs = l.filter(r => r.coeur);
  const avantAn = new Set(S.lectures().filter(e => !e.abandon && e.date && e.date < an).flatMap(e => (S.info(e.cle)?.au || []).slice(0, 1)));
  const nouveaux = new Set(l.flatMap(r => (r.m.au || []).slice(0, 1)).filter(a => !avantAn.has(a)));
  // les tops
  const livreAn = [...l].filter(r => r.note != null || r.coeur).sort((a, b) => (b.note ?? 0) - (a.note ?? 0) || b.coeur - a.coeur || b.date.localeCompare(a.date))[0];
  const parAuteur = {};
  for (const r of l) for (const a of (r.m.au || []).slice(0, 1)) (parAuteur[a] = parAuteur[a] || []).push(r);
  const auteur = Object.entries(parAuteur).sort((a, b) => b[1].length - a[1].length || (moyenne(b[1].map(r => r.note ?? 0)) - moyenne(a[1].map(r => r.note ?? 0))))[0];
  const long = [...l].filter(r => r.pages).sort((a, b) => b.pages - a.pages)[0];
  const rapide = [...l].filter(r => r.pages && r.jours).sort((a, b) => b.pages / b.jours - a.pages / a.jours)[0];
  const surprise = [...l].filter(r => r.note != null && r.m.np).sort((a, b) => (b.note - b.m.np) - (a.note - a.m.np))[0];
  const parMois = S.MOIS.map((mo, i) => ({ mo, n: l.filter(r => r.date.slice(5, 7) === String(i + 1).padStart(2, "0")).length }));
  const moisTop = [...parMois].sort((a, b) => b.n - a.n)[0];
  const premier = l[0], dernier = l[l.length - 1];
  const chiffres = [
    [S.fmtNombre(l.length), l.length > 1 ? "livres lus" : "livre lu"],
    [S.fmtNombre(pages), "pages"],
    [`${S.fmtNombre(Math.round(minutes / 60))} h`, "de lecture"],
    [notes.length ? S.fmtNote(moyenne(notes)) : "–", "de note moyenne"],
    [S.fmtNombre(coeurs.length), coeurs.length > 1 ? "coups de cœur" : "coup de cœur"],
    [S.fmtNombre(nouveaux.size), nouveaux.size > 1 ? "auteurs découverts" : "auteur découvert"],
  ];
  vue.innerHTML = `<header class="entete bl-entete"><h1>${esc(an)}, en livres</h1>
      <p class="muet">Du ${S.fmtDate(premier.date)} au ${S.fmtDate(dernier.date)}${moisTop.n > 1 ? ` · c'est en ${moisTop.mo.toLowerCase()} que tu as le plus lu (${moisTop.n})` : ""}.</p></header>
    ${onglets}
    <div class="bl-chiffres">${chiffres.filter(([v]) => v !== "0").map(([v, lib]) => `<div><b>${v}</b><span>${lib}</span></div>`).join("")}</div>
    ${livreAn ? `<a class="bl-livre-an" href="#/livre/${livreAn.cle}">${S.couverture(livreAn.m, "L")}<span><small>Ton livre de l'année</small><b>${esc(S.titre(livreAn.m))}</b><span class="muet">${esc(S.auteurs(livreAn.m))}</span>
      <em>${livreAn.note != null ? `${S.fmtNote(livreAn.note)} sur 10` : ""}${livreAn.coeur ? `${livreAn.note != null ? ", " : ""}coup de cœur` : ""} · fini le ${S.fmtDate(livreAn.date)}</em></span></a>` : ""}
    <div class="bl-tops">
      ${auteur && auteur[1].length > 1 ? carteTop("L'auteur de l'année", auteur[1][0], `${esc(auteur[0])} : ${S.pluriel(auteur[1].length, "livre")}`) : ""}
      ${carteTop("Le plus long", long, `${S.fmtNombre(long?.pages)} pages`)}
      ${rapide && rapide !== long ? carteTop("Le plus vite lu", rapide, `en ${S.pluriel(rapide.jours, "jour")}, ${S.fmtNombre(Math.round(rapide.pages / rapide.jours))} pages par jour`) : ""}
      ${surprise && surprise.note - surprise.m.np >= 1 ? carteTop("La belle surprise", surprise, `${S.fmtNote(surprise.note)} pour toi, ${S.fmtNote(surprise.m.np)} pour les autres lecteurs`) : ""}
      ${l.length > 2 && ![livreAn, long, rapide].includes(premier) ? carteTop("Le premier de l'année", premier, `fini le ${S.fmtDate(premier.date)}`) : ""}
      ${l.length > 2 && ![livreAn, long, rapide].includes(dernier) ? carteTop("Le dernier", dernier, `fini le ${S.fmtDate(dernier.date)}`) : ""}
    </div>
    <section class="bl-mur-s"><h2>Le mur de ${esc(an)}</h2><p class="mini discret">Toutes tes lectures, dans l'ordre où tu les as finies.</p>
      <div class="bl-mur">${l.map(r => `<a href="#/livre/${r.cle}" title="${esc(S.titre(r.m))}${r.note != null ? ` · ${S.fmtNote(r.note)}` : ""}" class="${r.coeur ? "coeur" : ""}">${S.couverture(r.m, "M")}</a>`).join("")}</div></section>`;
};
})();

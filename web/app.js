/* Muad'Dib — le cœur de la page : état, appels au serveur, routes, petits composants (couvertures, lignes, fenêtres). */
"use strict";
const S = window.MD = { pages: {}, memo: {}, filtres: {}, version: -1, base: { livres: {}, genres: {} }, preds: {} };
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const el = html => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
S.$ = $; S.$$ = $$; S.esc = esc; S.el = el;

// ---------------------------------------------------------------- serveur
S.api = async (chemin) => {
  const r = await fetch(chemin, { headers: { Accept: "application/json" } });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.erreur || `Erreur ${r.status}`);
  return d;
};
S.post = async (chemin, corps, brut) => {
  const r = await fetch(chemin, { method: "POST", headers: brut ? {} : { "Content-Type": "application/json" }, body: brut ? corps : JSON.stringify(corps || {}) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.erreur || `Erreur ${r.status}`);
  return d;
};

// ---------------------------------------------------------------- état
S.vivants = d => Object.fromEntries(Object.entries(d || {}).filter(([, v]) => v && !v.x));
S.reglage = (k, defaut) => { const v = ((S.moi?.profil || {}).reglages || {})[k]; return v === undefined ? defaut : v; };
S.monLivre = cle => (S.moi?.titres?.[cle] && !S.moi.titres[cle].x) ? S.moi.titres[cle] : {};
S.dansPal = cle => !!(S.moi?.pal?.[cle] && !S.moi.pal[cle].x);
S.info = cle => S.base.livres[cle] || S.memo["m:" + cle] || null;
S.retenir = m => { if (m?.k && !S.base.livres[m.k]) S.memo["m:" + m.k] = m; return m?.k; };

// seulement des livres (clés « b:… ») : ce qui viendrait d'ailleurs (films de Silencio…) n'est jamais affiché
function livresSeulement(d) {
  if (!d) return d;
  for (const s of ["titres", "pal"]) if (d[s]) for (const k of Object.keys(d[s])) if (!k.startsWith("b:")) delete d[s][k];
  if (d.journal) for (const [k, e] of Object.entries(d.journal)) if (e && !e.x && !String(e.cle || "").startsWith("b:")) delete d.journal[k];
  return d;
}
async function chargerEtat() {
  const e = await S.api("/api/etat" + (S.etat?.amis_sig ? "?amis_sig=" + S.etat.amis_sig : ""));
  if (e.amis_inchanges) e.amis = S.amis;
  S.etat = e; S.moi = livresSeulement(e.profil); S.amis = e.amis || {}; S.version = e.version;
  Object.values(S.amis).forEach(livresSeulement);
  return e;
}
S.chargerBase = async () => {
  const b = await S.api("/api/base" + (S.base.sig ? "?si=" + S.base.sig : ""));
  if (!b.inchange) S.base = b;
  return S.base;
};
S.chargerEtat = chargerEtat;

function appliquer(modifs) {
  for (const [s, k, v] of modifs || []) {
    if (s === "profil") S.moi.profil = v;
    else { S.moi[s] = S.moi[s] || {}; S.moi[s][k] = v; }
  }
}
S.agir = async (type, d = {}, opts = {}) => {
  try {
    const r = await S.post("/api/action", { type, d });
    appliquer(r.modifs); S.version = r.version;
    if (opts.toast !== false && r.modifs?.length) toast(opts.toast || r.libelle || "Enregistré", type === "annuler" || opts.sansAnnuler ? null : { texte: "Annuler", fn: () => S.agir("annuler", {}, { toast: "Annulé" }) });
    const cle = d.cle;
    if (cle && !S.base.livres[cle]) setTimeout(() => S.chargerBase().then(() => S.rafraichir()), 2500);
    if (!opts.sansRendu) S.rafraichir();
    return r;
  } catch (e) { toast(e.message); throw e; }
};

// ---------------------------------------------------------------- formats
S.fmtNote = n => n == null ? "–" : (Math.round(n * 10) / 10).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
S.fmtNombre = n => (n || 0).toLocaleString("fr-FR");
S.pluriel = (n, mot, pl) => `${S.fmtNombre(n)} ${n > 1 ? (pl || mot + "s") : mot}`;
S.duree = min => {
  if (min == null) return "";
  if (min < 60) return `${Math.max(5, Math.round(min / 5) * 5)} min`;
  const h = Math.floor(min / 60), m = Math.round((min % 60) / 5) * 5;
  return m && h < 10 ? `${h} h ${String(m).padStart(2, "0")}` : `${Math.round(min / 60)} h`;
};
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
S.MOIS = MOIS;
S.fmtDate = d => {
  if (!d) return "date inconnue";
  const [a, m, j] = d.split("-");
  return j ? `${+j} ${MOIS[+m - 1]} ${a}` : m ? `${MOIS[+m - 1]} ${a}` : a;
};
S.jours = (a, b) => a && b && a.length === 10 && b.length === 10 ? Math.max(1, Math.round((new Date(b) - new Date(a)) / 864e5) + 1) : null;
S.titre = m => (m?.tfr && m.tfr !== m.t ? m.tfr : m?.t) || "Sans titre";
S.auteurs = m => (m?.au || []).slice(0, 2).join(", ");
S.genre = g => S.base.genres?.[g] || g;
S.niveauDiff = v => ["", "Très accessible", "Accessible", "Demande de l'attention", "Exigeant", "Ardu"][Math.max(1, Math.min(5, Math.round(v || 0)))] || "";

// ---------------------------------------------------------------- couvertures
const COULEURS = ["#3b2f2a", "#2b3440", "#38302a", "#283a33", "#3a2a35", "#2f3a2a", "#2a2f3d", "#3d342a"];
S.couv = (m, taille = "M") => {
  const cv = m?.cvfr || m?.cv;
  return cv ? `/couv/${cv}-${taille}.jpg` : (m?.gbimg || null);
};
S.couverture = (m, taille = "M", cls = "") => {
  const url = S.couv(m, taille);
  const h = [...String(m?.k || m?.t || "")].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
  const repli = `<span class="couv-repli" style="background:${COULEURS[h % COULEURS.length]}"><b>${esc(S.titre(m))}</b><i>${esc(S.auteurs(m))}</i></span>`;
  return `<span class="couv ${cls}">${repli}${url ? `<img src="${esc(url)}" alt="" loading="lazy" decoding="async" onload="this.naturalWidth<5?this.remove():this.parentNode.classList.add('chargee')" onerror="this.remove()">` : ""}</span>`;
};

// ---------------------------------------------------------------- vignettes et lignes
S.badge = (cle, m, o = {}) => {
  const t = S.monLivre(cle);
  if (t.note != null) return `<span class="badge moi" title="Ta note">${S.fmtNote(t.note)}</span>`;
  const p = o.pred ?? S.preds[cle];
  if (p != null) return `<span class="badge pred" title="Ta note prédite">${S.fmtNote(p)}</span>`;
  return m?.np ? `<span class="badge pub" title="Note des lecteurs">${S.fmtNote(m.np)}</span>` : "";
};
S.vignette = (cle, o = {}) => {
  const m = S.info(cle) || o.m || { k: cle };
  const t = S.monLivre(cle);
  const etat = t.etat === "en_cours" ? `<span class="v-etat cours">En cours</span>` : t.etat === "abandon" ? `<span class="v-etat">Abandonné</span>` : S.dansPal(cle) ? `<span class="v-etat pal">PAL</span>` : "";
  return `<a class="vignette" href="#/livre/${cle}" data-cle="${esc(cle)}">${S.couverture(m)}${t.coeur ? `<svg class="v-coeur"><use href="#i-coeur-plein"/></svg>` : ""}${etat}
    <span class="v-bas">${S.badge(cle, m, o)}</span>
    <b class="v-titre">${esc(S.titre(m))}</b><span class="v-auteur">${esc(o.sous ?? S.auteurs(m))}</span></a>`;
};
S.ligne = (cle, o = {}) => {
  const m = S.info(cle) || o.m || { k: cle };
  return `<a class="ligne" href="#/livre/${cle}" data-cle="${esc(cle)}">${S.couverture(m, "S", "petite")}
    <span class="l-corps"><b>${esc(S.titre(m))}</b><span>${esc([S.auteurs(m), m.a].filter(Boolean).join(" · "))}</span>${o.sous ? `<small>${o.sous}</small>` : ""}</span>
    <span class="l-droite">${o.droite ?? S.badge(cle, m, o)}</span></a>`;
};
S.rangee = (titre, cles, lien, o = {}) => cles.length ? `<section class="rangee-s"><div class="section-titre"><h2>${esc(titre)}</h2>${lien ? `<a class="lien" href="${lien}">Tout voir</a>` : ""}</div>
  ${o.sous ? `<p class="sous-titre">${esc(o.sous)}</p>` : ""}<div class="rangee">${cles.map(c => S.vignette(c, o.par?.[c] || {})).join("")}</div></section>` : "";
S.grille = (cles, o = {}) => `<div class="grille">${cles.map(c => S.vignette(c, o.par?.[c] || {})).join("")}</div>`;
S.vide = (txt, action = "") => `<div class="vide"><p>${esc(txt)}</p>${action}</div>`;
S.chargement = (txt = "Chargement…") => `<div class="chargement"><i></i><span>${esc(txt)}</span></div>`;

// notes prédites, par paquets, pour ce qui est à l'écran
S.chargerPreds = async (cles) => {
  const manque = [...new Set(cles)].filter(c => S.preds[c] === undefined && !S.monLivre(c).note);
  for (let i = 0; i < manque.length; i += 150) {
    const r = await S.api("/api/predictions?cles=" + manque.slice(i, i + 150).join(",")).catch(() => ({ r: {} }));
    Object.assign(S.preds, r.r);
    for (const c of manque.slice(i, i + 150)) if (S.preds[c] === undefined) S.preds[c] = null;
  }
  for (const c of manque) $$(`.vignette[data-cle="${CSS.escape(c)}"] .v-bas, .ligne[data-cle="${CSS.escape(c)}"] .l-droite`).forEach(z => { if (!z.querySelector(".badge.moi")) z.innerHTML = S.badge(c, S.info(c)); });
};

// ---------------------------------------------------------------- fenêtres, messages
function toast(txt, action) {
  const t = el(`<div class="toast"><span>${esc(txt)}</span>${action ? `<button>${esc(action.texte)}</button>` : ""}</div>`);
  if (action) $("button", t).onclick = () => { action.fn(); t.remove(); };
  $("#toasts").append(t);
  setTimeout(() => t.classList.add("part"), action ? 5200 : 3000);
  setTimeout(() => t.remove(), action ? 5600 : 3400);
}
S.toast = toast;
S.modale = ({ titre = "", corps = "", large = false, fermer } = {}) => {
  const m = el(`<div class="modale-fond"><div class="modale${large ? " large" : ""}" role="dialog" aria-modal="true">
    <div class="modale-tete"><h2>${esc(titre)}</h2><button class="icone" data-fermer aria-label="Fermer"><svg><use href="#i-x"/></svg></button></div>
    <div class="modale-corps">${corps}</div></div></div>`);
  const partir = () => { m.remove(); document.removeEventListener("keydown", touche); fermer && fermer(); };
  const touche = e => { if (e.key === "Escape") partir(); };
  m.addEventListener("click", e => { if (e.target === m || e.target.closest("[data-fermer]")) partir(); });
  document.addEventListener("keydown", touche);
  document.body.append(m);
  m.fermer = partir;
  return m;
};
S.confirmer = (txt, oui = "Confirmer") => new Promise(res => {
  const m = S.modale({ titre: txt, corps: `<div class="boutons"><button class="bouton" data-non>Annuler</button><button class="bouton plein" data-oui>${esc(oui)}</button></div>`, fermer: () => res(false) });
  $("[data-oui]", m).onclick = () => { res(true); m.remove(); };
  $("[data-non]", m).onclick = () => { res(false); m.remove(); };
});

// ---------------------------------------------------------------- routes
S.route = () => {
  const h = location.hash.replace(/^#\/?/, "");
  const [chemin, qs] = h.split("?");
  const parts = chemin.split("/").map(decodeURIComponent);
  return { nom: parts[0] || "accueil", args: parts.slice(1), params: Object.fromEntries(new URLSearchParams(qs || "")) };
};
S.aller = h => { if (location.hash === h) S.rafraichir(); else location.hash = h; };
let rendu = 0;
S.rafraichir = async (garderDefilement = true) => {
  const vue = $("#vue");
  const { nom, args, params } = S.route();
  const y = window.scrollY;
  const n = ++rendu;
  if (!S.moi && !["bienvenue", "invitation"].includes(nom)) return S.pages.bienvenue(vue, [], {});
  const p = S.pages[nom] || S.pages.accueil;
  $$("[data-nav]").forEach(a => a.classList.toggle("actif", a.dataset.nav === (nom === "bibliotheque" && params.o === "pal" ? "pal" : nom)));
  try { await p(vue, args, params); } catch (e) { console.error(e); vue.innerHTML = S.vide(e.message === "hors ligne" ? "Hors ligne : cette page a besoin d'Internet." : "Erreur : " + e.message); }
  if (n === rendu && garderDefilement && S._memeRoute === location.hash) window.scrollTo(0, y);
  if (S._memeRoute !== location.hash) window.scrollTo(0, 0);
  S._memeRoute = location.hash;
  const cles = $$(".vignette[data-cle], .ligne[data-cle]", vue).map(v => v.dataset.cle);
  if (cles.length) S.chargerPreds(cles);
};
window.addEventListener("hashchange", () => { $$(".modale-fond").forEach(m => m.remove()); S.rafraichir(false); });

// ---------------------------------------------------------------- recherche rapide (Ctrl+K, barre latérale)
S.ouvrirRecherche = () => {
  const m = S.modale({ titre: "Chercher un livre", corps: `<input class="champ grand" data-q placeholder="Titre, auteur ou ISBN" autocomplete="off"><div data-res class="res-rapide"></div>`, large: true });
  const q = $("[data-q]", m), z = $("[data-res]", m);
  let minuteur;
  q.oninput = () => {
    clearTimeout(minuteur);
    const v = q.value.trim();
    if (v.length < 2) { z.innerHTML = ""; return; }
    minuteur = setTimeout(async () => {
      z.innerHTML = S.chargement("Recherche…");
      try {
        const r = await S.api("/api/recherche?q=" + encodeURIComponent(v));
        if (q.value.trim() !== v) return;
        r.livres.forEach(x => { S.retenir(x); if (x.pred != null) S.preds[x.k] = x.pred; });
        z.innerHTML = r.livres.length ? `<div class="lignes">${r.livres.slice(0, 12).map(x => S.ligne(x.k, { m: x, sous: [x.pg ? x.pg + " pages" : "", x.npn ? S.pluriel(x.npn, "note") : ""].filter(Boolean).join(" · ") })).join("")}</div>
          <a class="lien" href="#/recherche?q=${encodeURIComponent(v)}">Tous les résultats</a>` : S.vide("Aucun livre trouvé.");
      } catch (e) { z.innerHTML = S.vide(e.message); }
    }, 300);
  };
  q.onkeydown = e => { if (e.key === "Enter" && q.value.trim()) { m.fermer(); S.aller("#/recherche?q=" + encodeURIComponent(q.value.trim())); } };
  setTimeout(() => q.focus(), 30);
};
document.addEventListener("keydown", e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); S.ouvrirRecherche(); } });
document.addEventListener("click", e => {
  if (e.target.closest("[data-ouvrir-recherche]")) S.ouvrirRecherche();
  if (e.target.closest("[data-sync]")) { S.post("/api/sync").then(() => toast("Synchronisation lancée")).catch(err => toast(err.message)); }
});

// ---------------------------------------------------------------- démarrage et mises à jour
async function suivre() {
  try {
    const v = await S.api("/api/version");
    if (v.v !== S.version && !$(".modale-fond") && !document.activeElement?.matches("input, textarea, select")) {
      await chargerEtat();
      await S.chargerBase();
      S.rafraichir();
    }
    majSync();
  } catch { /* hors ligne */ }
  setTimeout(suivre, document.hidden ? 30000 : 7000);
}
function majSync() {
  const s = S.etat?.sync || {};
  const t = $("[data-sync-txt]");
  if (t) t.textContent = !s.active ? "Synchro non réglée" : s.en_cours ? "Synchronisation…" : s.erreur ? "Synchro : erreur" : s.derniere ? "Synchronisé à " + new Date(s.derniere * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) : "Synchroniser";
  const moi = $("[data-lat-moi]");
  if (moi && S.moi) moi.innerHTML = `${S.avatar(S.etat.compte?.id || "", S.moi.profil?.nom || "Moi", 22)}${esc(S.moi.profil?.nom || "Profil")}`;
}
S.avatar = (pid, nom, t = 32) => {
  const doc = pid === S.etat?.compte?.id || pid === S.etat?.appareil?.profil ? S.moi : S.amis[pid];
  const ph = doc?.profil?.photo_perso;
  const lettre = esc((nom || "?").trim()[0]?.toUpperCase() || "?");
  return ph ? `<img class="avatar" src="${esc(ph)}" alt="" style="width:${t}px;height:${t}px">` : `<span class="avatar lettre" style="width:${t}px;height:${t}px;font-size:${Math.round(t * .45)}px">${lettre}</span>`;
};
S.demarrer = async () => {
  try { await chargerEtat(); } catch (e) { $("#vue").innerHTML = S.vide("Muad'Dib ne répond pas : relance-le."); return; }
  if (S.moi) await S.chargerBase().catch(() => {});
  await S.rafraichir(false);
  majSync();
  if (S.moi) document.dispatchEvent(new Event("md-pret"));
  setTimeout(suivre, 7000);
};
document.addEventListener("DOMContentLoaded", () => S.demarrer());

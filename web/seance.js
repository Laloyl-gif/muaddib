/* Muad'Dib — la séance de lecture : un écran noir et calme, le temps qui passe, ta musique, et à la fin la page où tu en es. */
"use strict";
(() => {
const { $, $$, esc } = MD;
const S = MD;
const CLE_LOCALE = "md-seance";
const android = window.MuadDibAndroid || null;

// un lien Spotify collé à la main → spotify:playlist:xxxx (ou album, artiste, podcast…)
S.uriSpotify = lien => {
  const s = String(lien || "").trim();
  let m = s.match(/^spotify:(playlist|album|artist|show|track|episode):([A-Za-z0-9]{10,40})$/);
  if (m) return `spotify:${m[1]}:${m[2]}`;
  m = s.match(/open\.spotify\.com\/(?:intl-[a-z]{2}\/)?(?:embed\/)?(playlist|album|artist|show|track|episode)\/([A-Za-z0-9]{10,40})/);
  return m ? `spotify:${m[1]}:${m[2]}` : null;
};

// ---------------------------------------------------------------- la séance en cours (gardée sur l'appareil : elle survit à un redémarrage)
const lire = () => { try { return JSON.parse(localStorage.getItem(CLE_LOCALE) || "null"); } catch { return null; } };
const garder = s => { try { s ? localStorage.setItem(CLE_LOCALE, JSON.stringify(s)) : localStorage.removeItem(CLE_LOCALE); } catch { /* stockage indisponible : la séance vit en mémoire */ } };
let enCours = null, minuteur = null, verrou = null;
const ecoule = s => Math.max(0, ((s.pause || Date.now()) - s.debut - (s.pauses || 0)) / 1000);
const fmt = sec => { const h = Math.floor(sec / 3600), m = Math.floor(sec / 60) % 60, x = Math.floor(sec) % 60; return h ? `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}` : `${m}:${String(x).padStart(2, "0")}`; };

async function ecranAllume(oui) {
  if (android) { try { android.ecran(oui); } catch { /* ancienne application */ } }
  try {
    if (oui && "wakeLock" in navigator && !verrou) { verrou = await navigator.wakeLock.request("screen"); verrou.addEventListener("release", () => { verrou = null; }); }
    if (!oui && verrou) { await verrou.release(); verrou = null; }
  } catch { /* le navigateur refuse : l'écran suivra ses réglages */ }
}
document.addEventListener("visibilitychange", () => { if (enCours && !enCours.pause && document.visibilityState === "visible") ecranAllume(true); });

function nePasDeranger(oui) {
  if (!android || !S.reglage("seance_ndd", true)) return "non";
  try { return android.nePasDeranger(oui); } catch { return "indisponible"; }
}

async function musique(uri) {
  if (!uri) return;
  if (android) { try { android.musique(uri); return; } catch { /* plus bas */ } }
  try { await S.post("/api/musique", { uri }); }
  catch { window.open("https://open.spotify.com/" + uri.slice(8).replace(/:/g, "/"), "_blank", "noopener"); }
}

S.dureeExacte = min => { if (min == null) return ""; if (min < 0.5) return "moins d'une minute"; if (min < 60) return `${Math.round(min)} min`; const h = Math.floor(min / 60), m = Math.round(min % 60); return m ? `${h} h ${String(m).padStart(2, "0")}` : `${h} h`; };
S.seanceActive = () => enCours || lire();

S.lancerSeance = async cle => {
  const deja = S.seanceActive();
  if (deja && deja.cle !== cle) {
    if (!await S.confirmer(`Une séance est déjà en cours (${S.titre(S.info(deja.cle))}). La terminer d'abord ?`, "Voir la séance")) return;
    return afficher(deja);
  }
  if (deja) return afficher(deja);
  const t = S.monLivre(cle);
  if (t.etat !== "en_cours") await S.agir("commencer", { cle }, { toast: false, sansRendu: true }).catch(() => null);
  const s = { cle, debut: Date.now(), page_debut: S.monLivre(cle).page || 0, pauses: 0, pause: null };
  garder(s);
  const ndd = nePasDeranger(true);
  if (ndd === "permission") S.toast("Autorise Muad'Dib dans « Ne pas déranger », puis reviens : ce sera actif à la prochaine séance.");
  const uri = S.uriSpotify(t.musique);
  afficher(s);
  if (uri) musique(uri);
};

function afficher(s) {
  enCours = s;
  $(".seance")?.remove();
  const m = S.info(s.cle) || { k: s.cle };
  const el = document.createElement("div");
  el.className = "seance";
  el.setAttribute("role", "dialog");
  el.setAttribute("aria-label", "Séance de lecture");
  el.innerHTML = `<div class="se-haut"><b>${esc(S.titre(m))}</b><span>${esc(S.auteurs(m))}</span></div>
    <div class="se-temps" data-temps aria-live="off">0:00</div>
    <p class="se-etat" data-etat></p>
    <div class="se-bas">
      ${S.uriSpotify(S.monLivre(s.cle).musique) ? `<button class="se-b" data-musique>Relancer la musique</button>` : ""}
      <button class="se-b" data-pause>Pause</button>
      <button class="se-b fort" data-fin>Fin de séance</button>
    </div>`;
  document.body.appendChild(el);
  document.body.classList.add("en-seance");
  const temps = $("[data-temps]", el), etat = $("[data-etat]", el), bp = $("[data-pause]", el);
  const tic = () => {
    temps.textContent = fmt(ecoule(s));
    etat.textContent = s.pause ? "En pause" : `Commencé à la page ${s.page_debut}`;
    bp.textContent = s.pause ? "Reprendre" : "Pause";
  };
  tic();
  clearInterval(minuteur);
  minuteur = setInterval(tic, 1000);
  ecranAllume(!s.pause);
  // l'écran s'éteint presque : un toucher rallume les boutons quelques secondes
  let veille;
  const reveil = () => { el.classList.remove("veille"); clearTimeout(veille); veille = setTimeout(() => el.classList.add("veille"), 6000); };
  el.addEventListener("pointerdown", reveil);
  reveil();
  bp.onclick = () => {
    if (s.pause) { s.pauses += Date.now() - s.pause; s.pause = null; ecranAllume(true); }
    else { s.pause = Date.now(); }
    garder(s); tic();
  };
  const bm = $("[data-musique]", el); if (bm) bm.onclick = () => musique(S.uriSpotify(S.monLivre(s.cle).musique));
  $("[data-fin]", el).onclick = () => terminer(s);
}

function fermer() {
  clearInterval(minuteur);
  enCours = null;
  garder(null);
  $(".seance")?.remove();
  document.body.classList.remove("en-seance");
  ecranAllume(false);
  nePasDeranger(false);
}

function terminer(s) {
  const fin = Date.now();
  const sec = ecoule(Object.assign({}, s, { pause: s.pause || fin }));
  const total = S.pagesDe(s.cle);
  const m = S.modale({ titre: "Fin de séance", corps: `<p class="muet">${esc(S.titre(S.info(s.cle)))} · ${S.dureeExacte(sec / 60)}</p>
    <label class="champ-l">Tu en es à la page<input class="champ" type="number" min="0" ${total ? `max="${total}"` : ""} value="${s.page_debut}" data-page inputmode="numeric"></label>
    ${total ? `<input type="range" min="0" max="${total}" value="${s.page_debut}" data-curseur class="curseur">` : ""}
    <p class="mini discret" data-lu></p>
    <div class="boutons"><button class="bouton" data-oublier>Ne pas compter</button><button class="bouton" data-reprendre>Continuer à lire</button><button class="bouton plein" data-ok>Enregistrer</button></div>`, fermer: () => {} });
  const p = $("[data-page]", m), c = $("[data-curseur]", m), lu = $("[data-lu]", m);
  const maj = () => {
    const n = (+p.value || 0) - s.page_debut;
    lu.textContent = n > 0 ? `${S.pluriel(n, "page")} lue${n > 1 ? "s" : ""}${sec >= 180 ? ` · ${Math.round(n / (sec / 3600))} pages par heure` : ""}${total && +p.value >= total ? " · tu l'as fini" : ""}` : "";
  };
  if (c) { c.oninput = () => { p.value = c.value; maj(); }; }
  p.oninput = () => { if (c) c.value = p.value; maj(); };
  maj();
  setTimeout(() => p.select(), 30);
  $("[data-reprendre]", m).onclick = () => m.fermer();
  $("[data-oublier]", m).onclick = async () => {
    if (!await S.confirmer("Oublier cette séance (le temps ne sera pas compté) ?", "Oublier")) return;
    m.fermer(); fermer(); S.rafraichir();
  };
  $("[data-ok]", m).onclick = async () => {
    const page = Math.max(0, +p.value || 0);
    m.fermer(); fermer();
    await S.agir("seance", { cle: s.cle, debut: s.debut / 1000, minutes: sec / 60, page_debut: s.page_debut, page_fin: page }).catch(() => null);
    if (total && page >= total) S.formTerminer(s.cle);
  };
}

// au démarrage : une séance interrompue (application fermée, téléphone redémarré) reprend où elle était
document.addEventListener("md-pret", () => { const s = lire(); if (s && S.info) afficher(s); });

// ---------------------------------------------------------------- la musique d'un livre
S.formMusique = cle => {
  const t = S.monLivre(cle);
  const m = S.modale({ titre: "Musique de lecture", corps: `<p class="muet">Colle le lien d'une playlist (ou d'un album) Spotify : elle se lancera au début de chaque séance de ce livre.</p>
    <label class="champ-l">Lien Spotify<input class="champ" data-lien placeholder="https://open.spotify.com/playlist/…" value="${esc(t.musique || "")}"></label>
    <p class="mini discret">Dans Spotify : la playlist › les trois points › Partager › Copier le lien.</p>
    <p class="mini erreur" data-err hidden></p>
    <div class="boutons">${t.musique ? `<button class="bouton" data-retirer>Retirer</button>` : ""}<button class="bouton plein" data-ok>Enregistrer</button></div>` });
  const l = $("[data-lien]", m), err = $("[data-err]", m);
  $("[data-ok]", m).onclick = () => {
    const v = l.value.trim();
    if (v && !S.uriSpotify(v)) { err.hidden = false; err.textContent = "Ce n'est pas un lien Spotify : il doit commencer par https://open.spotify.com/ (playlist, album…)."; return; }
    m.fermer(); S.agir("titre", { cle, champs: { musique: v || null } }, { toast: v ? "Musique enregistrée" : "Musique retirée" });
  };
  const r = $("[data-retirer]", m); if (r) r.onclick = () => { m.fermer(); S.agir("titre", { cle, champs: { musique: null } }, { toast: "Musique retirée" }); };
  setTimeout(() => l.focus(), 30);
};

// ---------------------------------------------------------------- le temps passé (fiche d'un livre, stats)
S.seances = (doc = S.moi) => Object.entries(S.vivants(doc?.seances)).map(([id, x]) => ({ id, ...x })).sort((a, b) => (a.debut || 0) - (b.debut || 0));
S.blocTempsLivre = (cle, liste) => {
  if (!liste.length) return "";
  const min = liste.reduce((s, x) => s + (x.minutes || 0), 0);
  const pages = liste.reduce((s, x) => s + Math.max(0, (x.page_fin || 0) - (x.page_debut || 0)), 0);
  const vit = min >= 10 && pages ? Math.round(pages / (min / 60)) : null;
  return `<section class="lv-section"><h2>Ton temps de lecture</h2>
    <div class="tuiles petites"><div class="tuile"><b>${S.dureeExacte(min)}</b><span>au total</span></div>
      <div class="tuile"><b>${S.fmtNombre(liste.length)}</b><span>séance${liste.length > 1 ? "s" : ""}</span></div>
      ${vit ? `<div class="tuile"><b>${S.fmtNombre(vit)}</b><span>pages par heure</span></div>` : ""}</div>
    <details class="se-liste"><summary>Le détail des séances</summary><div class="lignes">${[...liste].reverse().map(x => `<div class="lecture"><span>${S.fmtDate(x.jour)} · ${String(x.heure).padStart(2, "0")} h · ${S.dureeExacte(x.minutes)}${x.page_fin > x.page_debut ? ` · pages ${x.page_debut} à ${x.page_fin}` : ""}</span><button class="lien danger" data-suppr-seance="${x.id}">Retirer</button></div>`).join("")}</div></details></section>`;
};
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-suppr-seance]");
  if (!b) return;
  if (await S.confirmer("Retirer cette séance ?", "Retirer")) S.agir("seance", { id: b.dataset.supprSeance, suppr: true, cle: "" });
});
})();

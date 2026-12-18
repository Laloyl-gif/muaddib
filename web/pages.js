/* Muad'Dib — accueil, recherche, fiche d'un livre, bibliothèque, journal, listes, auteur, bienvenue. */
"use strict";
(() => {
const { $, $$, esc, el } = MD;
const S = MD, P = S.pages;
const annee = () => new Date().getFullYear();
const aujourdhui = () => new Date().toISOString().slice(0, 10);

// ---------------------------------------------------------------- lectures (vues d'ensemble partagées)
S.lectures = (doc = S.moi) => Object.entries(S.vivants(doc?.journal)).map(([id, e]) => ({ id, ...e })).sort((a, b) => (b.date || "").localeCompare(a.date || ""));
S.enCours = (doc = S.moi) => Object.entries(S.vivants(doc?.titres)).filter(([, t]) => t.etat === "en_cours").map(([c, t]) => ({ cle: c, ...t }));
S.pagesDe = cle => { const t = S.monLivre(cle), m = S.info(cle) || {}; return t.pages || m.pgfr || m.pg || null; };

// ---------------------------------------------------------------- les formulaires d'une lecture
S.commencer = cle => S.agir("commencer", { cle }, { toast: "Bonne lecture" });
S.formProgression = cle => {
  const t = S.monLivre(cle), total = S.pagesDe(cle);
  const m = S.modale({ titre: "Où en es-tu ?", corps: `<p class="muet">${esc(S.titre(S.info(cle)))}</p>
    <label class="champ-l">Page<input class="champ" type="number" min="0" ${total ? `max="${total}"` : ""} value="${t.page || 0}" data-page inputmode="numeric"></label>
    ${total ? `<input type="range" min="0" max="${total}" value="${t.page || 0}" data-curseur class="curseur"><p class="mini discret" data-pct></p>` : ""}
    <div class="boutons"><button class="bouton" data-fini>J'ai fini</button><button class="bouton plein" data-ok>Enregistrer</button></div>` });
  const p = $("[data-page]", m), c = $("[data-curseur]", m), pct = $("[data-pct]", m);
  const maj = v => { if (pct) pct.textContent = `${Math.round(100 * v / total)} % · reste ${S.pluriel(Math.max(0, total - v), "page")}`; };
  if (c) { c.oninput = () => { p.value = c.value; maj(+c.value); }; p.oninput = () => { c.value = p.value; maj(+p.value); }; maj(+p.value); }
  $("[data-ok]", m).onclick = () => { m.fermer(); S.agir("progression", { cle, page: +p.value || 0 }); };
  $("[data-fini]", m).onclick = () => { m.fermer(); S.formTerminer(cle); };
  setTimeout(() => p.select(), 30);
};
S.FORMATS = [["papier", "Papier"], ["poche", "Poche"], ["numerique", "Liseuse"], ["audio", "Audio"]];
S.formTerminer = (cle, entree = null) => {
  const t = S.monLivre(cle), e = entree || {};
  const m = S.modale({ titre: entree ? "Modifier la lecture" : "J'ai fini ce livre", corps: `<p class="muet">${esc(S.titre(S.info(cle)))}</p>
    <div class="deux"><label class="champ-l">Commencé le<input class="champ" type="date" data-debut value="${esc(e.debut || t.debut || "")}"></label>
    <label class="champ-l">Fini le<input class="champ" type="date" data-date value="${esc(e.date ?? aujourdhui())}"></label></div>
    <label class="case"><input type="checkbox" data-inconnue ${entree && !e.date ? "checked" : ""}> Je ne sais plus quand</label>
    <div class="champ-l">Ta note<div class="notes" data-notes>${[...Array(10)].map((_, i) => `<button data-n="${i + 1}" class="${(e.note ?? t.note) >= i + 1 ? "on" : ""}">${i + 1}</button>`).join("")}</div>
      <div class="demi"><label class="case"><input type="checkbox" data-demi ${(e.note ?? t.note) % 1 ? "checked" : ""}> et demi</label><button class="lien" data-sans-note>Sans note</button></div></div>
    <label class="case"><input type="checkbox" data-coeur ${e.coeur || t.coeur ? "checked" : ""}> Coup de cœur</label>
    <div class="champ-l">Format<div class="segments" data-format>${S.FORMATS.map(([k, l]) => `<button data-f="${k}" class="${(e.format || t.format) === k ? "actif" : ""}">${l}</button>`).join("")}</div></div>
    <div class="deux"><label class="champ-l">Temps de lecture (heures, facultatif)<input class="champ" type="number" min="0" step="0.5" data-heures value="${e.heures || ""}" placeholder="ex. 8"></label>
    <label class="champ-l">Difficulté ressentie<select class="champ" data-diff><option value="">–</option>${[1, 2, 3, 4, 5].map(i => `<option value="${i}" ${t.difficulte == i ? "selected" : ""}>${i} · ${S.niveauDiff(i)}</option>`).join("")}</select></label></div>
    <label class="champ-l">Ton avis (facultatif)<textarea class="champ" rows="4" data-critique placeholder="Ce que tu en retiens">${esc(e.critique || "")}</textarea></label>
    <label class="case"><input type="checkbox" data-privee ${e.critique_privee ? "checked" : ""}> Avis privé (tes amis ne le voient pas)</label>
    <div class="boutons"><button class="bouton plein" data-ok>${entree ? "Enregistrer" : "Ajouter au journal"}</button></div>` });
  let note = e.note ?? t.note ?? null, format = e.format || t.format || null;
  const peindre = () => $$("[data-n]", m).forEach(b => b.classList.toggle("on", note != null && +b.dataset.n <= Math.ceil(note)));
  $$("[data-n]", m).forEach(b => b.onclick = () => { note = +b.dataset.n - ($("[data-demi]", m).checked ? 0.5 : 0); peindre(); });
  $("[data-demi]", m).onchange = () => { if (note != null) { note = Math.ceil(note) - ($("[data-demi]", m).checked ? 0.5 : 0); peindre(); } };
  $("[data-sans-note]", m).onclick = () => { note = null; peindre(); };
  $$("[data-f]", m).forEach(b => b.onclick = () => { format = format === b.dataset.f ? null : b.dataset.f; $$("[data-f]", m).forEach(x => x.classList.toggle("actif", x.dataset.f === format)); });
  $("[data-ok]", m).onclick = async () => {
    const inconnue = $("[data-inconnue]", m).checked;
    const ent = { id: entree?.id, date: inconnue ? "" : $("[data-date]", m).value, date_inconnue: inconnue, debut: $("[data-debut]", m).value || null,
      note, coeur: $("[data-coeur]", m).checked, format, heures: +$("[data-heures]", m).value || null,
      critique: $("[data-critique]", m).value.trim(), critique_privee: $("[data-privee]", m).checked, pages: S.pagesDe(cle) };
    m.fermer();
    const diff = $("[data-diff]", m).value;
    if (entree) await S.agir("journal", { entree: { ...ent, cle } }, { toast: "Lecture modifiée" });
    else await S.agir("terminer", { cle, entree: ent }, { toast: "Ajouté à ton journal" });
    if (diff && +diff !== t.difficulte) S.agir("titre", { cle, champs: { difficulte: +diff } }, { toast: false });
  };
};
S.formAbandon = cle => {
  const t = S.monLivre(cle);
  const m = S.modale({ titre: "Arrêter ce livre ?", corps: `<p class="muet">${esc(S.titre(S.info(cle)))} : il rejoint tes abandons${t.page ? `, page ${t.page}` : ""}. Tu pourras le reprendre plus tard.</p>
    <label class="champ-l">Pourquoi (facultatif)<textarea class="champ" rows="3" data-critique placeholder="Trop lent, pas le bon moment…"></textarea></label>
    <div class="boutons"><button class="bouton" data-fermer>Annuler</button><button class="bouton plein" data-ok>J'arrête</button></div>` });
  $("[data-ok]", m).onclick = () => { m.fermer(); S.agir("abandonner", { cle, critique: $("[data-critique]", m).value }); };
};
// « + Liste » : cocher les listes où ce livre doit être, ou en créer une
S.formListes = cle => {
  const listes = Object.entries(S.vivants(S.moi.listes)).sort((a, b) => (b[1].maj || 0) - (a[1].maj || 0));
  const m = S.modale({ titre: "Ajouter à une liste", corps: `<div class="cases-listes">${listes.map(([id, l]) => `<label class="case"><input type="checkbox" data-l="${id}" ${(l.items || []).includes(cle) ? "checked" : ""}> ${esc(l.nom)} <small class="discret">${(l.items || []).length}</small></label>`).join("") || `<p class="muet">Aucune liste pour l'instant.</p>`}</div>
    <div class="nouvelle-liste"><input class="champ" data-nom placeholder="Nouvelle liste"><button class="bouton" data-creer>Créer</button></div>` });
  $$("[data-l]", m).forEach(c => c.onchange = () => S.agir("liste_item", { id: c.dataset.l, cle, val: c.checked }, { sansRendu: true }));
  $("[data-creer]", m).onclick = () => { const nom = $("[data-nom]", m).value.trim(); if (!nom) return; m.fermer(); S.agir("liste", { liste: { nom, items: [cle] } }, { toast: `Liste « ${nom} » créée` }); };
};

// ---------------------------------------------------------------- accueil
P.accueil = async vue => {
  const lus = S.lectures().filter(e => !e.abandon);
  const cetteAnnee = lus.filter(e => (e.date || "").startsWith(String(annee())));
  const obj = S.vivants(S.moi.objectifs)[String(annee())];
  const cours = S.enCours();
  const pal = Object.entries(S.vivants(S.moi.pal)).map(([c]) => c);
  const pagesAn = cetteAnnee.reduce((s, e) => s + (e.pages || S.pagesDe(e.cle) || 0), 0);
  vue.innerHTML = `<header class="entete accueil-t"><h1>Bonjour ${esc((S.moi.profil?.nom || "").split(" ")[0])}</h1>
      <p class="muet">${cours.length ? `${S.pluriel(cours.length, "livre")} en cours` : "Aucun livre en cours"} · ${S.pluriel(cetteAnnee.length, "livre")} lu${cetteAnnee.length > 1 ? "s" : ""} en ${annee()}${pagesAn ? `, ${S.fmtNombre(pagesAn)} pages` : ""}</p></header>
    ${cours.length ? `<section><div class="section-titre"><h2>En cours</h2></div><div class="en-cours">${cours.map(carteEnCours).join("")}</div></section>` : ""}
    ${objectif(obj, cetteAnnee.length, pagesAn)}
    ${(() => { const mo = new Date().getMonth(), a = mo === 0 ? annee() - 1 : annee(); const n = lus.filter(e => (e.date || "").startsWith(String(a))).length; return (mo === 11 || mo === 0) && n ? `<a class="bilan-bandeau" href="#/bilan?an=${a}"><b>Ton bilan ${a}</b><span class="muet">${S.pluriel(n, "livre")}, ton livre de l'année et le mur de tes couvertures</span></a>` : ""; })()}
    <div data-pal-ideale></div>
    <div data-decouvrir>${S.chargement("Je cherche des livres pour toi…")}</div>
    <div data-amis-lisent></div>
    ${!lus.length && !cours.length ? `<section class="carte premier"><h2>Pour commencer</h2><p>Cherche un livre que tu as aimé et note-le : plus tu notes, plus les suggestions te ressemblent. Tu peux aussi importer tes lectures depuis Goodreads, StoryGraph ou un tableur (Réglages › Données).</p>
      <div class="boutons gauche"><button class="bouton plein" data-ouvrir-recherche>Chercher un livre</button><a class="bouton" href="#/reglages?o=donnees">Importer</a></div></section>` : ""}`;
  $$("[data-progresser]", vue).forEach(b => b.onclick = e => { e.preventDefault(); S.formProgression(b.dataset.progresser); });
  $$("[data-lire]", vue).forEach(b => b.onclick = e => { e.preventDefault(); S.lancerSeance(b.dataset.lire); });
  // la prochaine lecture idéale : dans ta pile, la mieux prédite
  if (pal.length) {
    await S.chargerPreds(pal);
    const tri = pal.filter(c => S.preds[c] != null).sort((a, b) => S.preds[b] - S.preds[a]);
    const z = $("[data-pal-ideale]", vue);
    if (z && tri.length) z.innerHTML = S.rangee("Dans ta pile, pour toi", tri.slice(0, 14), "#/bibliotheque?o=pal&tri=pred", { sous: "Ta pile à lire, rangée par ta note prédite" });
  }
  // amis
  const recents = [];
  for (const [pid, d] of Object.entries(S.amis || {})) {
    for (const [c, t] of Object.entries(S.vivants(d.titres))) if (t.etat === "en_cours") recents.push({ pid, c, quand: t.maj || 0, txt: "lit" });
    for (const e of S.lectures(d).slice(0, 4)) if (!e.abandon) recents.push({ pid, c: e.cle, quand: e.maj || 0, txt: e.note != null ? `a mis ${S.fmtNote(e.note)}` : "a lu" });
  }
  if (recents.length) {
    recents.sort((a, b) => b.quand - a.quand);
    $("[data-amis-lisent]", vue).innerHTML = `<section><div class="section-titre"><h2>Tes amis lisent</h2><a class="lien" href="#/amis">Amis</a></div>
      <div class="rangee">${recents.slice(0, 14).map(r => S.vignette(r.c, { sous: `${(S.amis[r.pid]?.profil?.nom || r.pid).split(" ")[0]} ${r.txt}` })).join("")}</div></section>`;
  }
  const d = await S.api("/api/decouvrir").catch(() => null);
  const z = $("[data-decouvrir]", vue);
  if (!z || !vue.isConnected) return;
  if (!d || !d.sections.length) { z.innerHTML = d?.en_cours ? `<p class="mini discret">Je prépare des suggestions (une minute la première fois)…</p>` : ""; if (d?.en_cours) setTimeout(() => location.hash.length <= 2 && S.rafraichir(), 15000); return; }
  Object.entries(d.metas).forEach(([k, m]) => S.retenir({ ...m, k }));
  const peu = lus.length < 15;
  const ordre = peu ? ["reprendre", "pourtoi", "pepites"] : ["pourtoi", "pepites", "reprendre"];
  z.innerHTML = ordre.map(k => d.sections.find(s => s.cle === k)).filter(Boolean).map(s => {
    s.livres.forEach(x => S.preds[x.k] = x.pred);
    return S.rangee(s.titre, s.livres.slice(0, 14).map(x => x.k), "#/decouvrir", { sous: s.sous });
  }).join("");
};
function carteEnCours(t) {
  const m = S.info(t.cle) || { k: t.cle }, total = S.pagesDe(t.cle), p = t.page || 0;
  const pct = total ? Math.min(100, Math.round(100 * p / total)) : null;
  const jours = S.jours(t.debut, aujourdhui());
  const rythme = jours && p ? p / jours : null;
  const reste = total && rythme ? Math.ceil((total - p) / rythme) : null;
  return `<a class="carte-cours" href="#/livre/${t.cle}">${S.couverture(m)}<span class="cc-corps"><b>${esc(S.titre(m))}</b><span class="muet">${esc(S.auteurs(m))}</span>
    <i class="progres"><u style="width:${pct || 0}%"></u></i>
    <small>${total ? `Page ${p} sur ${total} · ${pct} %` : `Page ${p}`}${reste != null && pct < 100 ? ` · fini dans ${S.pluriel(reste, "jour")} à ce rythme` : ""}</small>
    <span class="boutons gauche"><button class="bouton petit plein" data-lire="${t.cle}">Je lis</button><button class="bouton petit" data-progresser="${t.cle}">J'en suis où</button></span></span></a>`;
}
function objectif(o, n, pages) {
  if (!o || !(o.livres || o.pages)) return `<p class="mini discret objectif-vide"><a href="#/reglages?o=lecture" class="lien">Te fixer un objectif pour ${annee()}</a></p>`;
  const jourAn = Math.ceil((new Date() - new Date(annee(), 0, 1)) / 864e5), part = jourAn / 365;
  const cible = o.livres || o.pages, fait = o.livres ? n : pages, pct = Math.min(100, Math.round(100 * fait / cible));
  const attendu = Math.round(cible * part);
  return `<section class="carte objectif"><div class="flex"><b>Objectif ${annee()}</b><span class="muet">${S.fmtNombre(fait)} / ${S.fmtNombre(cible)} ${o.livres ? "livres" : "pages"}</span></div>
    <i class="progres grand"><u style="width:${pct}%"></u><s style="left:${Math.min(100, part * 100)}%" title="Où tu devrais en être aujourd'hui"></s></i>
    <small class="muet">${fait >= attendu ? `En avance de ${o.livres ? S.pluriel(fait - attendu, "livre") : S.pluriel(fait - attendu, "page")}` : `${o.livres ? S.pluriel(attendu - fait, "livre") : S.pluriel(attendu - fait, "page")} de retard sur le rythme`}</small></section>`;
}

// ---------------------------------------------------------------- recherche
P.recherche = async (vue, args, params) => {
  const q = params.q || "";
  vue.innerHTML = `<header class="entete"><h1>Chercher</h1></header><input class="champ grand" data-q placeholder="Titre, auteur ou ISBN" value="${esc(q)}" autocomplete="off"><div data-res></div>`;
  const champ = $("[data-q]", vue);
  champ.onkeydown = e => { if (e.key === "Enter") S.aller("#/recherche?q=" + encodeURIComponent(champ.value.trim())); };
  if (!q) { champ.focus(); $("[data-res]", vue).innerHTML = `<p class="muet">Astuce : Ctrl+K ouvre la recherche depuis n'importe quelle page.</p>`; return; }
  $("[data-res]", vue).innerHTML = S.chargement("Recherche…");
  const r = await S.api("/api/recherche?q=" + encodeURIComponent(q));
  r.livres.forEach(x => { S.retenir(x); if (x.pred != null) S.preds[x.k] = x.pred; });
  $("[data-res]", vue).innerHTML = r.livres.length ? S.grille(r.livres.map(x => x.k)) : S.vide("Aucun livre trouvé. Essaie avec le titre original, ou le nom de l'auteur.");
};

// ---------------------------------------------------------------- fiche d'un livre
P.livre = async (vue, args) => {
  const cle = args[0];
  const deja = S.info(cle);
  if (!S.memo["livre:" + cle]) vue.innerHTML = deja ? enteteLivre(cle, { m: deja }, true) : S.chargement();
  const d = S.memo["livre:" + cle] = await S.api("/api/livre/" + cle);
  S.memo["m:" + cle] = { ...d.m };
  if (S.route().args[0] !== cle) return;
  dessinerLivre(vue, cle, d);
  S.api("/api/livre/" + cle).then(n => { S.memo["livre:" + cle] = n; }).catch(() => {});
};
function enteteLivre(cle, d, leger) {
  const m = d.m, t = S.monLivre(cle);
  const titreOrig = m.tfr && m.tfr !== m.t ? `<p class="lv-orig">${esc(m.t)}</p>` : "";
  return `<header class="lv-tete">${S.couverture(m, "L", "grande")}
    <div class="lv-infos"><h1>${esc(S.titre(m))}</h1>${m.st && !m.tfr ? `<p class="lv-sous">${esc(m.st)}</p>` : ""}${titreOrig}
      <p class="lv-auteurs">${(m.au || []).map((a, i) => m.aid?.[i] ? `<a href="#/auteur/${m.aid[i]}">${esc(a)}</a>` : esc(a)).join(", ")}${m.a ? ` · ${m.a}` : ""}</p>
      ${leger ? "" : `<div class="lv-chiffres">
        ${d.pages ? `<span><b>${S.fmtNombre(d.pages)}</b> pages</span>` : ""}
        ${d.minutes ? `<span title="À ta vitesse de lecture (${S.fmtNote(d.vitesse.v)} pages par heure${d.vitesse.source === "mesure" ? ", mesurée sur tes lectures" : ""})"><b>${S.duree(d.minutes)}</b> de lecture</span>` : ""}
        <span title="${d.diff.source === "lecteurs" ? `D'après ${S.pluriel(d.diff.n, "lecteur")}` : "Estimée d'après la longueur, l'époque et le genre"}"><b class="diff">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= Math.round(d.diff.v) ? "on" : ""}"></i>`).join("")}</b> ${esc(d.diff.niveau)}</span>
        ${m.np ? `<span title="Open Library${m.gbn ? ", Google Books" : ""}${m.hcn ? ", Hardcover" : ""}"><b>${S.fmtNote(m.np)}</b> lecteurs <small>(${S.pluriel(m.npn, "note")})</small></span>` : ""}
        ${m.lec ? `<span><b>${S.fmtNombre(m.lec)}</b> l'ont lu</span>` : ""}
      </div>
      <div class="lv-pred" data-pred></div>`}
    </div></header>`;
}
function dessinerLivre(vue, cle, d) {
  const m = d.m, t = S.monLivre(cle), pal = S.dansPal(cle), cours = t.etat === "en_cours";
  const desc = m.desc_fr || m.desc_gb || m.desc_en || "";
  const total = d.pages, p = t.page || 0;
  const envies = S.reglage("envies", []) || [];
  const envie = envies.some(e => e.cle === cle);
  vue.innerHTML = `${enteteLivre(cle, d)}
    <div class="lv-actions">
      ${cours ? `<div class="lv-cours"><div class="flex"><b>En cours</b><span class="muet">${total ? `page ${p} sur ${total} · ${Math.round(100 * p / total)} %` : `page ${p}`}</span></div>
          <i class="progres"><u style="width:${total ? Math.min(100, 100 * p / total) : 0}%"></u></i>
          <div class="boutons gauche"><button class="bouton plein" data-seance>Je lis</button><button class="bouton" data-progression>J'en suis où</button><button class="bouton" data-terminer>J'ai fini</button><button class="bouton" data-abandon>J'arrête</button></div></div>`
        : `<button class="bouton plein" data-commencer>${t.lu ? "Le relire" : "Je commence"}</button>`}
      ${!cours ? `<button class="bouton" data-terminer>${t.lu ? "Ajouter une lecture" : "Je l'ai lu"}</button>` : ""}
      ${!t.lu && !cours ? `<button class="bouton${pal ? " actif" : ""}" data-pal>${pal ? "Dans ta pile à lire" : "Pile à lire"}</button>` : ""}
      <button class="bouton icone-t${t.coeur ? " actif" : ""}" data-coeur title="Coup de cœur"><svg><use href="#i-coeur${t.coeur ? "-plein" : ""}"/></svg></button>
      <button class="bouton" data-listes>+ Liste</button>
    </div>
    <div class="lv-boutons">
      <button data-resume ${desc ? "" : "disabled"}>Résumé</button>
      <button data-palmares hidden>Palmarès</button>
      <button data-musique class="${t.musique ? "actif" : ""}" title="Une playlist Spotify qui se lance au début de chaque séance">${t.musique ? "Musique de lecture" : "Ajouter une musique"}</button>
      <button data-envie class="${envie ? "actif" : ""}" title="Les livres qui ressemblent à celui-ci montent dans tes notes prédites">${envie ? "Tu cherches des livres dans ce genre" : "Je cherche des livres dans ce genre"}</button>
    </div>
    ${desc ? `<section class="lv-section"><p class="lv-desc">${esc(desc.slice(0, 420))}${desc.length > 420 ? "…" : ""}</p>${!m.desc_fr && desc ? `<p class="mini discret">Résumé en anglais (pas de résumé français trouvé).</p>` : ""}</section>` : ""}
    ${(m.g || []).length || prediction_sujets(m).length ? `<section class="lv-section"><h2>Genres et thèmes</h2><div class="puces">${(m.g || []).map(g => `<a class="puce" href="#/decouvrir/explorer?genre=${g}">${esc(S.genre(g))}</a>`).join("")}${prediction_sujets(m).map(s => `<a class="puce discrete" href="#/decouvrir/explorer?genre=${encodeURIComponent(s.replace(/ /g, "_"))}">${esc(s)}</a>`).join("")}</div></section>` : ""}
    ${d.lectures.length || t.note != null ? `<section class="lv-section"><h2>Tes lectures</h2><div class="lignes">${d.lectures.map(e => `<div class="lecture"><span>${e.abandon ? "Abandonné" : e.relecture ? "Relu" : "Lu"} ${e.date ? "le " + S.fmtDate(e.date) : "(date inconnue)"}${e.debut && e.date ? ` · en ${S.pluriel(S.jours(e.debut, e.date), "jour")}` : ""}${e.format ? ` · ${(S.FORMATS.find(f => f[0] === e.format) || [, e.format])[1].toLowerCase()}` : ""}${e.heures ? ` · ${S.fmtNote(e.heures)} h` : ""}</span>
        ${e.note != null ? `<b class="note">${S.fmtNote(e.note)}</b>` : ""}<button class="lien" data-modif="${e.id}">Modifier</button>${e.critique ? `<p class="critique">${esc(e.critique)}</p>` : ""}</div>`).join("")}</div>
        <div class="flex lv-moi">${t.note != null ? `<span>Ta note : <b>${S.fmtNote(t.note)}</b></span>` : ""}<label class="mini">Difficulté ressentie <select class="champ petit" data-diff><option value="">–</option>${[1, 2, 3, 4, 5].map(i => `<option value="${i}" ${t.difficulte == i ? "selected" : ""}>${i} · ${S.niveauDiff(i)}</option>`).join("")}</select></label>
        <button class="lien danger" data-retirer>Retirer de mes livres</button></div></section>` : ""}
    ${S.blocTempsLivre(cle, d.seances || [])}
    ${d.amis.length ? `<section class="lv-section"><h2>Tes amis</h2><div class="lignes">${d.amis.map(a => `<div class="ami-l">${S.avatar(a.pid, a.nom, 30)}<span><b>${esc(a.nom)}</b> <small class="muet">${a.etat === "en_cours" ? `le lit${a.page ? ` (page ${a.page})` : ""}` : a.etat === "abandon" ? "a abandonné" : a.pal ? "veut le lire" : a.note != null || a.etat === "lu" ? "l'a lu" : ""}${a.coeur ? " · coup de cœur" : ""}</small>
        ${a.critiques.map(c => `<p class="critique">${esc(c.texte)}</p>`).join("")}</span>${a.note != null ? `<b class="note">${S.fmtNote(a.note)}</b>` : ""}</div>`).join("")}</div></section>` : ""}
    <div data-auteur-livres></div>
    <section class="lv-section"><h2>Détails</h2><dl class="details">
      ${m.tfr ? `<dt>Titre français</dt><dd>${esc(m.tfr)}</dd>` : ""}${m.t && m.tfr ? `<dt>Titre original</dt><dd>${esc(m.t)}</dd>` : ""}
      ${m.editeurfr ? `<dt>Éditeur (français)</dt><dd>${esc(m.editeurfr)}</dd>` : ""}${m.isbn ? `<dt>ISBN</dt><dd>${esc(m.isbn)}</dd>` : ""}
      ${m.ned ? `<dt>Éditions</dt><dd>${S.fmtNombre(m.ned)}</dd>` : ""}${(m.lieux || []).length ? `<dt>Lieux</dt><dd>${esc(m.lieux.slice(0, 5).join(", "))}</dd>` : ""}
      ${(m.epoques || []).length ? `<dt>Époque du récit</dt><dd>${esc(m.epoques.slice(0, 3).join(", "))}</dd>` : ""}
      <dt>Ailleurs</dt><dd><a class="lien" target="_blank" rel="noopener" href="https://openlibrary.org/works/${cle.slice(2)}">Open Library</a> · <a class="lien" target="_blank" rel="noopener" href="https://www.babelio.com/resrecherche.php?Recherche=${encodeURIComponent(S.titre(m) + " " + (m.au?.[0] || ""))}">Babelio</a> · <a class="lien" target="_blank" rel="noopener" href="https://www.google.com/search?tbm=bks&q=${encodeURIComponent((m.isbn ? "isbn:" + m.isbn : S.titre(m)))}">Google Livres</a></dd>
    </dl></section>`;
  // actions
  const on = (s, f) => { const b = $(s, vue); if (b) b.onclick = f; };
  on("[data-commencer]", () => S.commencer(cle));
  on("[data-progression]", () => S.formProgression(cle));
  on("[data-seance]", () => S.lancerSeance(cle));
  on("[data-musique]", () => S.formMusique(cle));
  $$("[data-terminer]", vue).forEach(b => b.onclick = () => S.formTerminer(cle));
  on("[data-abandon]", () => S.formAbandon(cle));
  on("[data-pal]", () => S.agir("pal", { cle, val: !pal }));
  on("[data-coeur]", () => S.agir("coeur", { cle, val: !t.coeur }));
  on("[data-listes]", () => S.formListes(cle));
  on("[data-retirer]", async () => { if (await S.confirmer("Retirer ce livre de tes livres (lectures comprises) ?", "Retirer")) S.agir("suppr_titre", { cle }); });
  on("[data-resume]", () => S.modale({ titre: "Résumé", corps: `<p class="lv-desc plein">${esc(desc)}</p>${!m.desc_fr ? `<p class="mini discret">En anglais : pas de résumé français trouvé.</p>` : ""}` }));
  $$("[data-modif]", vue).forEach(b => b.onclick = () => S.formTerminer(cle, d.lectures.find(e => e.id === b.dataset.modif)));
  const sd = $("[data-diff]", vue); if (sd) sd.onchange = () => S.agir("titre", { cle, champs: { difficulte: +sd.value || null } }, { toast: "Difficulté notée" });
  on("[data-envie]", () => {
    const l = S.reglage("envies", []) || [];
    const nl = envie ? l.filter(e => e.cle !== cle) : [{ cle, t: S.titre(m), a: m.a || null, g: m.g || [], sj: prediction_sujets(m), aid: m.aid || [], date: aujourdhui() }, ...l].slice(0, 12);
    S.agir("profil", { champs: { reglages: { envies: nl } } }, { toast: envie ? "Envie retirée" : "Noté : les livres qui ressemblent à celui-ci vont monter dans tes notes prédites", sansAnnuler: true });
  });
  // note prédite et son détail
  S.api("/api/prediction/" + cle).then(p => { const z = $("[data-pred]", vue); if (z && !p.indispo) peindrePrediction(z, p, t); }).catch(() => {});
  // palmarès (Wikidata)
  S.api("/api/prix/" + cle).then(r => {
    const b = $("[data-palmares]", vue);
    if (!b || !r.r.length) return;
    b.hidden = false; b.textContent = `Palmarès (${r.r.length})`;
    b.onclick = () => S.modale({ titre: "Palmarès", corps: `<div class="lignes">${r.r.map(x => `<div class="prix-l"><svg><use href="#i-trophee"/></svg><span>${esc(x.prix)}</span><small class="muet">${x.annee || ""}</small></div>`).join("")}</div>` });
  }).catch(() => {});
  // du même auteur
  if (m.aid?.[0]) S.api("/api/auteur/" + m.aid[0]).then(a => {
    const z = $("[data-auteur-livres]", vue); if (!z) return;
    a.livres.forEach(x => { S.retenir(x); if (a.preds[x.k] != null) S.preds[x.k] = a.preds[x.k]; });
    const l = a.livres.filter(x => x.k !== cle).slice(0, 14).map(x => x.k);
    z.innerHTML = S.rangee(`Du même auteur`, l, `#/auteur/${m.aid[0]}`);
  }).catch(() => {});
}
function prediction_sujets(m) {
  const vides = ["fiction", "accessible book", "protected daisy", "in library", "open library", "large type", "lending library", "nyt:", "new york times", "reviewed", "general", "english", "french", "translations", "readers", "textbooks", "staff picks", "award", "american", "british", "roman", "literature", "littérature"];
  const n = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  return [...new Set((m.sj || []).map(n).filter(s => s.length >= 3 && s.length <= 40 && !vides.some(v => s.includes(v)) && !/\d{4}/.test(s)))].slice(0, 10);
}
S.sujetsUtiles = prediction_sujets;
const LIB_FAM = { public: "Les lecteurs", auteur: "L'auteur", genre: "Le genre", sujet: "Les thèmes", decennie: "L'époque", longueur: "La longueur", difficulte: "La difficulté",
  contraste: "Tes goûts tranchés", amis: "Tes amis", suivis: "Ce genre chez tes amis", priorites: "Tes priorités et envies" };
function peindrePrediction(z, p, t) {
  const signe = v => (v > 0 ? "+" : v < 0 ? "−" : "") + S.fmtNote(Math.abs(v));
  const lignes = p.pourquoi.filter(x => x.famille !== "public" && Math.abs(x.c) >= 0.05);
  const titre = t.note != null ? (p.avant != null ? `Prédit sans ta note : <b>${S.fmtNote(p.avant)}</b>` : "") : `Ta note prédite <b class="pred-grand">${S.fmtNote(p.pred)}</b>`;
  if (!titre) return;
  z.innerHTML = `<div class="pred-l">${titre}<small class="muet">${p.peu != null ? `Note encore ${3 - p.peu} livre${3 - p.peu > 1 ? "s" : ""} pour une vraie prédiction` : `fiabilité ${p.fiabilite}`}</small>${lignes.length ? `<button class="lien" data-pourquoi>Pourquoi ?</button>` : ""}</div>`;
  const b = $("[data-pourquoi]", z);
  if (b) b.onclick = () => {
    const pub = p.pourquoi.find(x => x.famille === "public");
    S.modale({ titre: "Pourquoi cette note", corps: `<p>Ta moyenne est de <b>${S.fmtNote(p.ta_moy)}</b>. ${pub?.public != null ? `Les lecteurs donnent <b>${S.fmtNote(pub.public)}</b> (${S.pluriel(p.npublic, "note")}), et tu suis le public à ${Math.round(100 * pub.pente)} % : départ à <b>${S.fmtNote(p.base)}</b>.` : `Pas encore de note des lecteurs : départ à ta moyenne.`}</p>
      <table class="pourquoi">${lignes.map(x => `<tr><td><b>${LIB_FAM[x.famille] || x.famille}</b><small>${detailLigne(x)}</small></td><td class="${x.c > 0 ? "plus" : "moins"}">${signe(x.c)}</td></tr>`).join("")}
      <tr class="total"><td>Note prédite</td><td>${S.fmtNote(p.pred)}</td></tr></table>
      ${p.mae != null ? `<p class="mini discret">Sur tes livres déjà notés, la prédiction se trompe en moyenne de ${S.fmtNote(p.mae)} point.</p>` : ""}` });
  };
}
function detailLigne(x) {
  if (x.traits) return x.traits.slice(0, 3).map(tr => `${x.famille === "genre" ? S.genre(tr.id) : x.famille === "longueur" ? { court: "moins de 200 pages", moyen: "200 à 400 pages", long: "400 à 700 pages", pave: "plus de 700 pages" }[tr.id] : x.famille === "difficulte" ? S.niveauDiff(+tr.id).toLowerCase() : x.famille === "auteur" ? (tr.nom || "cet auteur") : tr.id} : ta moyenne ${S.fmtNote(tr.ta_moy)} sur ${S.pluriel(tr.n, "livre")}${tr.amortis ? ` (${tr.amortis} note très basse isolée comptée à 30 %)` : ""}`).join(" · ");
  if (x.amis) return x.amis.map(a => `${a.nom} : ${S.fmtNote(a.note)}`).join(" · ");
  if (x.parts) return x.parts.map(a => a.lib).join(" · ");
  if (x.types) return x.types.slice(0, 3).map(tp => `${tp.famille === "genre" ? S.genre(tp.id) : tp.id}`).join(" · ");
  if (x.famille === "contraste") return "ce qui te plaît monte, ce qui te plaît moins descend";
  return "";
}

// ---------------------------------------------------------------- bibliothèque
const ONGLETS = [["tout", "Tout"], ["lus", "Lus"], ["encours", "En cours"], ["pal", "Pile à lire"], ["abandon", "Abandonnés"], ["coeurs", "Coups de cœur"]];
const TRIS = [["date", "Récents"], ["note", "Ta note"], ["pred", "Note prédite"], ["titre", "Titre"], ["auteur", "Auteur"], ["pages", "Pages"], ["parution", "Parution"], ["public", "Note des lecteurs"]];
P.bibliotheque = async (vue, args, params) => {
  const o = params.o || "tout";
  const st = S.filtres.biblio = Object.assign({ tri: "date", vue: "grille", g: "" }, S.filtres.biblio || {}, params.tri ? { tri: params.tri } : {});
  const titres = S.vivants(S.moi.titres), pal = S.vivants(S.moi.pal);
  const derniere = {};
  for (const e of S.lectures()) if (!derniere[e.cle]) derniere[e.cle] = e.date || "";
  let cles;
  if (o === "pal") cles = Object.keys(pal);
  else if (o === "encours") cles = Object.keys(titres).filter(c => titres[c].etat === "en_cours");
  else if (o === "abandon") cles = Object.keys(titres).filter(c => titres[c].etat === "abandon");
  else if (o === "coeurs") cles = Object.keys(titres).filter(c => titres[c].coeur);
  else if (o === "lus") cles = Object.keys(titres).filter(c => titres[c].lu || titres[c].etat === "lu");
  else cles = [...new Set([...Object.keys(titres), ...Object.keys(pal)])];
  const genres = [...new Set(cles.flatMap(c => S.info(c)?.g || []))];
  if (st.g) cles = cles.filter(c => (S.info(c)?.g || []).includes(st.g));
  if (st.tri === "pred") await S.chargerPreds(cles);
  const m = c => S.info(c) || {};
  const tri = {
    date: (a, b) => (derniere[b] || pal[b]?.ajout || "").localeCompare(derniere[a] || pal[a]?.ajout || "") || (titres[b]?.maj || 0) - (titres[a]?.maj || 0),
    note: (a, b) => (titres[b]?.note ?? -1) - (titres[a]?.note ?? -1), pred: (a, b) => (S.preds[b] ?? -1) - (S.preds[a] ?? -1),
    titre: (a, b) => S.titre(m(a)).localeCompare(S.titre(m(b)), "fr"), auteur: (a, b) => (m(a).au?.[0] || "").localeCompare(m(b).au?.[0] || "", "fr"),
    pages: (a, b) => (S.pagesDe(b) || 0) - (S.pagesDe(a) || 0), parution: (a, b) => (m(b).a || 0) - (m(a).a || 0), public: (a, b) => (m(b).np || 0) - (m(a).np || 0) }[st.tri];
  cles.sort(tri);
  vue.innerHTML = `<header class="entete"><h1>${o === "pal" ? "Pile à lire" : "Bibliothèque"}</h1><span class="muet">${S.pluriel(cles.length, "livre")}</span></header>
    <div class="onglets">${ONGLETS.map(([k, l]) => `<a href="#/bibliotheque?o=${k}" class="${k === o ? "actif" : ""}">${l}</a>`).join("")}</div>
    <div class="filtres"><select class="champ" data-tri>${TRIS.map(([k, l]) => `<option value="${k}" ${st.tri === k ? "selected" : ""}>${l}</option>`).join("")}</select>
      ${genres.length > 1 ? `<select class="champ" data-g><option value="">Tous les genres</option>${genres.map(g => `<option value="${g}" ${st.g === g ? "selected" : ""}>${esc(S.genre(g))}</option>`).join("")}</select>` : ""}
      <div class="segments" data-vue><button data-v="grille" class="${st.vue === "grille" ? "actif" : ""}">Couvertures</button><button data-v="liste" class="${st.vue === "liste" ? "actif" : ""}">Liste</button></div></div>
    ${o === "pal" && cles.length ? `<p class="mini discret">Astuce : trie par « Note prédite » pour choisir ta prochaine lecture.</p>` : ""}
    ${cles.length ? (st.vue === "liste" ? `<div class="lignes">${cles.map(c => S.ligne(c, { sous: sousLigne(c, titres[c], pal[c], derniere[c]) })).join("")}</div>` : S.grille(cles))
      : S.vide(o === "pal" ? "Ta pile à lire est vide. Sur la fiche d'un livre : « Pile à lire »." : "Rien ici pour l'instant.", `<button class="bouton plein" data-ouvrir-recherche>Chercher un livre</button>`)}`;
  $("[data-tri]", vue).onchange = e => { st.tri = e.target.value; S.rafraichir(); };
  const g = $("[data-g]", vue); if (g) g.onchange = e => { st.g = e.target.value; S.rafraichir(); };
  $$("[data-v]", vue).forEach(b => b.onclick = () => { st.vue = b.dataset.v; S.rafraichir(); });
};
function sousLigne(c, t, p, date) {
  const pg = S.pagesDe(c);
  if (t?.etat === "en_cours") return `en cours · page ${t.page || 0}${pg ? ` sur ${pg}` : ""}`;
  if (p && !t?.lu) return `dans ta pile depuis le ${S.fmtDate(p.ajout)}${p.note ? ` · ${esc(p.note)}` : ""}`;
  return [date ? "lu le " + S.fmtDate(date) : t?.lu ? "lu" : "", pg ? pg + " pages" : ""].filter(Boolean).join(" · ");
}

// ---------------------------------------------------------------- journal
P.journal = async vue => {
  const l = S.lectures();
  const par = {};
  for (const e of l) (par[(e.date || "Date inconnue").slice(0, 4)] = par[(e.date || "Date inconnue").slice(0, 4)] || []).push(e);
  vue.innerHTML = `<header class="entete"><h1>Journal</h1><span class="muet">${S.pluriel(l.filter(e => !e.abandon).length, "lecture")}</span></header>
    ${l.length ? Object.entries(par).sort((a, b) => b[0].localeCompare(a[0])).map(([an, es]) => `<section><div class="section-titre"><h2>${an}</h2><span class="muet">${S.pluriel(es.filter(e => !e.abandon).length, "livre")} · ${S.fmtNombre(es.filter(e => !e.abandon).reduce((s, e) => s + (e.pages || S.pagesDe(e.cle) || 0), 0))} pages</span></div>
      <div class="lignes">${es.map(e => S.ligne(e.cle, { sous: `${e.abandon ? "abandonné" : e.relecture ? "relu" : "lu"} ${e.date ? "le " + S.fmtDate(e.date) : ""}${e.debut && e.date ? ` · ${S.pluriel(S.jours(e.debut, e.date), "jour")}` : ""}${e.critique ? ` · « ${esc(e.critique.slice(0, 80))}${e.critique.length > 80 ? "…" : ""} »` : ""}`,
        droite: e.note != null ? `<span class="badge moi">${S.fmtNote(e.note)}</span>` : "" })).join("")}</div></section>`).join("")
      : S.vide("Ton journal est vide. Quand tu finis un livre : « Je l'ai lu » sur sa fiche.")}`;
};

// ---------------------------------------------------------------- listes
P.listes = async vue => {
  const l = Object.entries(S.vivants(S.moi.listes)).sort((a, b) => (b[1].epinglee - a[1].epinglee) || (b[1].maj || 0) - (a[1].maj || 0));
  vue.innerHTML = `<header class="entete"><h1>Listes</h1><button class="bouton plein" data-nouvelle>Nouvelle liste</button></header>
    ${l.length ? `<div class="listes">${l.map(([id, x]) => `<a class="carte-liste" href="#/liste/${id}"><span class="cl-couvs">${(x.items || []).slice(0, 4).map(c => S.couverture(S.info(c) || { k: c }, "S")).join("")}</span><b>${esc(x.nom)}</b><small class="muet">${S.pluriel((x.items || []).length, "livre")}${x.privee ? " · privée" : ""}</small></a>`).join("")}</div>`
      : S.vide("Aucune liste. Par exemple : « Les livres qui m'ont marqué », « À offrir », « Pour l'été ».")}`;
  $("[data-nouvelle]", vue).onclick = () => {
    const m = S.modale({ titre: "Nouvelle liste", corps: `<input class="champ" data-nom placeholder="Nom de la liste"><label class="champ-l">Description<textarea class="champ" rows="2" data-desc></textarea></label><label class="case"><input type="checkbox" data-classee> Classée (l'ordre compte)</label><div class="boutons"><button class="bouton plein" data-ok>Créer</button></div>` });
    $("[data-ok]", m).onclick = async () => { const nom = $("[data-nom]", m).value.trim(); if (!nom) return; m.fermer(); const r = await S.agir("liste", { liste: { nom, description: $("[data-desc]", m).value, classee: $("[data-classee]", m).checked } }, { sansRendu: true }); const id = r.modifs.find(x => x[0] === "listes")?.[1]; if (id) S.aller("#/liste/" + id); };
  };
};
P.liste = async (vue, args) => {
  const id = args[0], l = S.vivants(S.moi.listes)[id];
  if (!l) { vue.innerHTML = S.vide("Liste introuvable."); return; }
  const items = l.items || [];
  vue.innerHTML = `<header class="entete"><h1>${esc(l.nom)}</h1><span class="muet">${S.pluriel(items.length, "livre")}</span></header>
    ${l.description ? `<p class="muet">${esc(l.description)}</p>` : ""}
    <div class="boutons gauche"><button class="bouton" data-ajouter>Ajouter un livre</button><button class="bouton" data-renommer>Modifier</button><button class="bouton" data-epingler>${l.epinglee ? "Désépingler" : "Épingler"}</button><button class="lien danger" data-suppr>Supprimer la liste</button></div>
    ${items.length ? (l.classee ? `<ol class="lignes classee">${items.map((c, i) => `<li>${S.ligne(c, { droite: `<span class="rang-bt"><button class="icone" data-haut="${i}" ${i ? "" : "disabled"}>↑</button><button class="icone" data-bas="${i}" ${i < items.length - 1 ? "" : "disabled"}>↓</button><button class="icone" data-ret="${esc(c)}"><svg><use href="#i-x"/></svg></button></span>` })}</li>`).join("")}</ol>` : S.grille(items)) : S.vide("Liste vide.")}`;
  const bouger = (i, d) => { const n = [...items]; [n[i], n[i + d]] = [n[i + d], n[i]]; S.agir("liste", { liste: { id, items: n } }, { toast: false }); };
  $$("[data-haut]", vue).forEach(b => b.onclick = e => { e.preventDefault(); bouger(+b.dataset.haut, -1); });
  $$("[data-bas]", vue).forEach(b => b.onclick = e => { e.preventDefault(); bouger(+b.dataset.bas, 1); });
  $$("[data-ret]", vue).forEach(b => b.onclick = e => { e.preventDefault(); S.agir("liste_item", { id, cle: b.dataset.ret, val: false }); });
  $("[data-epingler]", vue).onclick = () => S.agir("liste", { liste: { id, epinglee: !l.epinglee } });
  $("[data-suppr]", vue).onclick = async () => { if (await S.confirmer(`Supprimer « ${l.nom} » ?`, "Supprimer")) { await S.agir("suppr_liste", { id }, { sansRendu: true }); S.aller("#/listes"); } };
  $("[data-renommer]", vue).onclick = () => {
    const m = S.modale({ titre: "Modifier la liste", corps: `<input class="champ" data-nom value="${esc(l.nom)}"><label class="champ-l">Description<textarea class="champ" rows="2" data-desc>${esc(l.description || "")}</textarea></label><label class="case"><input type="checkbox" data-classee ${l.classee ? "checked" : ""}> Classée</label><label class="case"><input type="checkbox" data-privee ${l.privee ? "checked" : ""}> Privée</label><div class="boutons"><button class="bouton plein" data-ok>Enregistrer</button></div>` });
    $("[data-ok]", m).onclick = () => { m.fermer(); S.agir("liste", { liste: { id, nom: $("[data-nom]", m).value.trim() || l.nom, description: $("[data-desc]", m).value, classee: $("[data-classee]", m).checked, privee: $("[data-privee]", m).checked } }); };
  };
  $("[data-ajouter]", vue).onclick = () => {
    const m = S.modale({ titre: "Ajouter à « " + l.nom + " »", corps: `<input class="champ grand" data-q placeholder="Titre ou auteur"><div data-res></div>`, large: true });
    let t;
    $("[data-q]", m).oninput = e => { clearTimeout(t); const v = e.target.value.trim(); if (v.length < 2) return; t = setTimeout(async () => {
      const r = await S.api("/api/recherche?q=" + encodeURIComponent(v)); r.livres.forEach(S.retenir);
      $("[data-res]", m).innerHTML = `<div class="lignes">${r.livres.slice(0, 10).map(x => `<button class="ligne-bt" data-add="${x.k}">${S.couverture(x, "S", "petite")}<span><b>${esc(S.titre(x))}</b><small>${esc(S.auteurs(x))}</small></span></button>`).join("")}</div>`;
      $$("[data-add]", m).forEach(b => b.onclick = () => { S.agir("liste_item", { id, cle: b.dataset.add, val: true }, { toast: "Ajouté" }); b.disabled = true; });
    }, 300); };
    setTimeout(() => $("[data-q]", m).focus(), 30);
  };
};

// ---------------------------------------------------------------- auteur
P.auteur = async (vue, args) => {
  vue.innerHTML = S.chargement();
  const d = await S.api("/api/auteur/" + args[0]);
  d.livres.forEach(x => { S.retenir(x); if (d.preds[x.k] != null) S.preds[x.k] = d.preds[x.k]; });
  S.memo["aut:" + args[0]] = d.a.nom;
  const fav = S.vivants(S.moi.favoris)[args[0]];
  const lus = d.livres.filter(x => S.monLivre(x.k).lu).length;
  vue.innerHTML = `<header class="auteur-tete">${d.a.photo ? `<img src="${esc(d.a.photo)}" alt="" class="auteur-photo">` : ""}<div><h1>${esc(d.a.nom)}</h1>
      <p class="muet">${[d.a.naissance, d.a.mort].filter(Boolean).join(" – ")}${lus ? ` · tu en as lu ${lus}` : ""}</p>
      <div class="boutons gauche"><button class="bouton${fav ? " actif" : ""}" data-fav>${fav ? "Auteur favori" : "Ajouter aux favoris"}</button></div></div></header>
    ${d.a.bio ? `<p class="muet bio">${esc(d.a.bio.slice(0, 600))}${d.a.bio.length > 600 ? "…" : ""}</p>` : ""}
    <div class="section-titre"><h2>Ses livres</h2><span class="muet">les plus lus d'abord</span></div>${S.grille(d.livres.map(x => x.k))}`;
  $("[data-fav]", vue).onclick = () => S.agir("favori", { auteur: { id: args[0], nom: d.a.nom, photo: d.a.photo }, val: !fav });
};

// ---------------------------------------------------------------- bienvenue (aucun profil sur cet appareil)
P.bienvenue = async vue => {
  vue.innerHTML = `<div class="bienvenue"><img src="oeil.svg" alt="" class="bv-logo"><h1>Muad'Dib</h1><p class="muet">Ton journal de lecture : ce que tu lis, ce que tu en as pensé, ce que tu devrais lire ensuite.</p>
    <div class="bv-choix">
      <section class="carte"><h2>Nouveau profil</h2><input class="champ" data-nom placeholder="Ton prénom"><button class="bouton plein" data-creer>Commencer</button></section>
      <section class="carte"><h2>J'ai déjà un compte</h2><input class="champ" data-id placeholder="Identifiant"><input class="champ" type="password" data-mdp placeholder="Mot de passe"><button class="bouton" data-connexion>Me connecter</button><p class="mini discret">Ton compte Muad'Dib (créé sur le PC dans Réglages › Compte et amis). Ton compte Silencio ne marche pas ici.</p></section>
      <section class="carte"><h2>Une invitation ?</h2><input class="champ" data-code placeholder="Colle le code d'invitation"><button class="bouton" data-rejoindre>Rejoindre</button></section>
    </div></div>`;
  $("[data-creer]", vue).onclick = async () => { const nom = $("[data-nom]", vue).value.trim(); if (!nom) return S.toast("Écris ton prénom."); try { await S.post("/api/profil/choisir", { id: nom, nom }); await S.chargerEtat(); await S.chargerBase(); S.aller("#/"); } catch (e) { S.toast(e.message); } };
  $("[data-connexion]", vue).onclick = async () => { try { await S.post("/api/compte/connexion", { identifiant: $("[data-id]", vue).value, mot_de_passe: $("[data-mdp]", vue).value }); await S.chargerEtat(); await S.chargerBase(); S.aller("#/"); } catch (e) { S.toast(e.message); } };
  $("[data-rejoindre]", vue).onclick = () => S.aller("#/invitation?code=" + encodeURIComponent($("[data-code]", vue).value.trim()));
};
})();

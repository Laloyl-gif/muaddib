/* Muad'Dib — Découvrir (suggestions, explorer, palmarès), amis, profil, réglages, invitation. */
"use strict";
(() => {
const { $, $$, esc } = MD;
const S = MD, P = S.pages;

// ---------------------------------------------------------------- Découvrir
const ONG_DEC = [["", "Pour toi"], ["explorer", "Explorer"], ["palmares", "Prix littéraires"]];
P.decouvrir = async (vue, args, params) => {
  const o = args[0] || "";
  vue.innerHTML = `<header class="entete"><h1>Découvrir</h1></header>
    <div class="onglets">${ONG_DEC.map(([k, l]) => `<a href="#/decouvrir${k ? "/" + k : ""}" class="${k === o ? "actif" : ""}">${l}</a>`).join("")}</div><div data-z></div>`;
  const z = $("[data-z]", vue);
  if (o === "explorer") return explorer(z, params);
  if (o === "palmares") return palmaresListe(z);
  z.innerHTML = S.chargement("Je cherche des livres pour toi…");
  const d = await S.api("/api/decouvrir" + (params.forcer ? "?forcer=1" : ""));
  Object.entries(d.metas).forEach(([k, m]) => S.retenir({ ...m, k }));
  if (!d.sections.length) {
    z.innerHTML = S.vide(d.en_cours ? "Je prépare tes suggestions : une minute la première fois (il faut parcourir des centaines de livres)." : "Pas encore de suggestions : note quelques livres, puis reviens.");
    if (d.en_cours) setTimeout(() => { if (location.hash.startsWith("#/decouvrir") && !location.hash.includes("/", 3)) S.rafraichir(); }, 12000);
    return;
  }
  z.innerHTML = d.sections.map(s => { s.livres.forEach(x => S.preds[x.k] = x.pred); return S.rangee(s.titre, s.livres.map(x => x.k), "", { sous: s.sous }); }).join("")
    + `<p class="mini discret">Suggestions calculées ${d.t ? "le " + new Date(d.t * 1000).toLocaleString("fr-FR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : ""}. <button class="lien" data-forcer>Recalculer</button></p>`;
  $("[data-forcer]", z).onclick = () => S.aller("#/decouvrir?forcer=1");
};
async function explorer(z, params) {
  const genres = Object.entries(S.base.genres || {});
  const g = params.genre || "litterature", tri = params.tri || "note";
  const lib = S.base.genres?.[g] || g.replace(/_/g, " ");
  z.innerHTML = `<div class="puces explorer-g">${genres.map(([k, l]) => `<a class="puce${k === g ? " actif" : ""}" href="#/decouvrir/explorer?genre=${k}&tri=${tri}">${esc(l)}</a>`).join("")}</div>
    <div class="filtres"><h2>${esc(lib)}</h2><div class="segments"><a class="${tri === "note" ? "actif" : ""}" href="#/decouvrir/explorer?genre=${encodeURIComponent(g)}&tri=note">Les mieux notés</a><a class="${tri === "lus" ? "actif" : ""}" href="#/decouvrir/explorer?genre=${encodeURIComponent(g)}&tri=lus">Les plus lus</a><a class="${tri === "pred" ? "actif" : ""}" href="#/decouvrir/explorer?genre=${encodeURIComponent(g)}&tri=pred">Pour toi</a></div></div>
    <div data-l>${S.chargement()}</div>`;
  const r = await S.api(`/api/explorer?genre=${encodeURIComponent(g)}&tri=${tri === "lus" ? "" : "note"}`);
  r.livres.forEach(x => { S.retenir(x); if (x.pred != null) S.preds[x.k] = x.pred; });
  let l = r.livres.filter(x => !x.moi);
  if (tri === "pred") l.sort((a, b) => (b.pred ?? 0) - (a.pred ?? 0));
  $("[data-l]", z).innerHTML = l.length ? S.grille(l.map(x => x.k)) : S.vide("Rien trouvé pour ce thème.");
}
async function palmaresListe(z) {
  z.innerHTML = S.chargement();
  const cer = await S.api("/api/palmares");
  const ouverte = S.filtres.palm_ceremonie;
  z.innerHTML = `<p class="mini discret">Choisis une famille de prix, puis un prix : tous les livres primés, ceux que tu as lus, et le prochain à lire selon ta note prédite.</p>
    <div class="palm-cer">${cer.map(c => `<div class="palm-ce${c.code === ouverte ? " ouverte" : ""}"><button class="palm-ce-t" data-cer="${c.code}"><svg><use href="#i-trophee"/></svg><b>${esc(c.nom)}</b><small>${S.pluriel(c.prix.length, "prix", "prix")}</small><i class="fleche"></i></button>
      <div class="palm-cats">${c.prix.map(p => `<a class="puce" href="#/palmares/${p.code}">${esc(p.nom)}</a>`).join("")}</div></div>`).join("")}</div>`;
  $$("[data-cer]", z).forEach(b => b.onclick = () => { const bloc = b.parentNode, on = !bloc.classList.contains("ouverte"); $$(".palm-ce", z).forEach(x => x.classList.remove("ouverte")); bloc.classList.toggle("ouverte", on); S.filtres.palm_ceremonie = on ? b.dataset.cer : null; });
}
P.palmares = async (vue, args) => {
  vue.innerHTML = S.chargement("Je lis le palmarès (Wikidata)…");
  const p = await S.api("/api/palmares/" + args[0]);
  Object.assign(S.preds, p.preds || {});
  const lus = p.livres.filter(x => x.cle && S.monLivre(x.cle).lu);
  const prochain = p.livres.filter(x => x.cle && !S.monLivre(x.cle).lu && S.preds[x.cle] != null).sort((a, b) => S.preds[b.cle] - S.preds[a.cle])[0];
  vue.innerHTML = `<header class="entete"><h1>${esc(p.nom)}</h1><span class="muet">${lus.length} / ${p.livres.length} lus</span></header>
    ${prochain ? `<p>Le prochain à lire selon ta note prédite : <a class="lien" href="#/livre/${prochain.cle}"><b>${esc(prochain.titre)}</b></a> (≈ ${S.fmtNote(S.preds[prochain.cle])})</p>` : ""}
    ${p.livres.length ? `<div class="lignes">${p.livres.map(x => `<a class="ligne palm-livre" ${x.cle ? `href="#/livre/${x.cle}"` : `href="#" data-resoudre="${esc(x.titre)}" data-auteur="${esc(x.auteurs[0] || "")}"`}>
      <span class="palm-an">${x.annee || ""}</span><span class="l-corps"><b>${esc(x.titre)}</b><span>${esc(x.auteurs.join(", "))}</span></span>
      <span class="l-droite">${x.cle && S.monLivre(x.cle).note != null ? `<span class="badge moi">${S.fmtNote(S.monLivre(x.cle).note)}</span>` : x.cle && S.preds[x.cle] != null ? `<span class="badge pred">${S.fmtNote(S.preds[x.cle])}</span>` : ""}</span></a>`).join("")}</div>`
      : S.vide("Cette liste n'a pas pu être lue (Wikidata). Réessaie plus tard.")}`;
  $$("[data-resoudre]", vue).forEach(a => a.onclick = async e => {
    e.preventDefault();
    S.toast("Je cherche ce livre…");
    const r = await S.api(`/api/resoudre?t=${encodeURIComponent(a.dataset.resoudre)}&a=${encodeURIComponent(a.dataset.auteur)}`).catch(() => ({}));
    if (r.cle) S.aller("#/livre/" + r.cle); else S.toast("Livre introuvable sur Open Library.");
  });
};

// ---------------------------------------------------------------- amis
P.amis = async vue => {
  const cercle = S.etat.cercle || [];
  const amis = Object.entries(S.amis || {});
  const recues = cercle.filter(x => x.statut === "recue"), autres = cercle.filter(x => x.statut === "cercle" || x.statut === "envoyee");
  vue.innerHTML = `<header class="entete"><h1>Amis</h1><button class="bouton" data-inviter>Inviter quelqu'un</button></header>
    ${recues.length ? `<section class="carte"><h2>Demandes reçues</h2>${recues.map(x => `<div class="ami-l">${S.avatar(x.pid, x.nom, 30)}<b>${esc(x.nom)}</b><button class="bouton plein petit" data-accepter="${x.pid}">Accepter</button></div>`).join("")}</section>` : ""}
    ${amis.length ? `<div class="amis-grille">${amis.map(([pid, d]) => { const l = S.lectures(d).filter(e => !e.abandon); const cours = S.enCours(d);
      return `<a class="carte ami-carte" href="#/ami/${pid}">${S.avatar(pid, d.profil?.nom, 44)}<b>${esc(d.profil?.nom || pid)}</b><small class="muet">${S.pluriel(l.length, "livre")} lu${l.length > 1 ? "s" : ""}${cours.length ? ` · lit ${esc(S.titre(S.info(cours[0].cle) || {}))}` : ""}</small></a>`; }).join("")}</div>`
      : S.vide(S.etat.compte?.connecte ? "Pas encore d'amis : invite quelqu'un, il apparaîtra ici." : "Pour avoir des amis, crée d'abord un compte (Réglages › Compte et amis).")}
    ${autres.length ? `<section><h2>Sur Muad'Dib</h2>${autres.map(x => `<div class="ami-l">${S.avatar(x.pid, x.nom, 30)}<b>${esc(x.nom)}</b>${x.statut === "envoyee" ? `<span class="muet mini">demande envoyée</span>` : `<button class="bouton petit" data-accepter="${x.pid}">Demander en ami</button>`}</div>`).join("")}</section>` : ""}`;
  $$("[data-accepter]", vue).forEach(b => b.onclick = async () => { await S.post("/api/amis/demande", { pid: b.dataset.accepter }); S.toast("Demande envoyée"); await S.chargerEtat(); S.rafraichir(); });
  $("[data-inviter]", vue).onclick = async () => {
    const r = await S.api("/api/invitation");
    if (r.erreur) return S.toast(r.erreur);
    const m = S.modale({ titre: "Inviter quelqu'un", corps: `<p>Envoie ce code à la personne : sur Muad'Dib (première ouverture), elle choisit « Une invitation ? » et le colle.</p><textarea class="champ" rows="4" readonly data-code>${esc(r.code)}</textarea><div class="boutons"><button class="bouton plein" data-copier>Copier</button></div>` });
    $("[data-copier]", m).onclick = () => { navigator.clipboard?.writeText(r.code); S.toast("Copié"); };
  };
};
P.ami = async (vue, args) => {
  const pid = args[0], d = S.amis[pid];
  if (!d) { vue.innerHTML = S.vide("Ami introuvable."); return; }
  const l = S.lectures(d).filter(e => !e.abandon), cours = S.enCours(d);
  const siens = S.vivants(d.titres), miens = S.vivants(S.moi.titres);
  const communs = Object.keys(siens).filter(c => siens[c].note != null && miens[c]?.note != null);
  const ecart = communs.length ? communs.reduce((s, c) => s + Math.abs(siens[c].note - miens[c].note), 0) / communs.length : null;
  const coeurs = Object.keys(siens).filter(c => siens[c].coeur && !miens[c]?.lu);
  vue.innerHTML = `<header class="profil-tete">${S.avatar(pid, d.profil?.nom, 64)}<div><h1>${esc(d.profil?.nom || pid)}</h1><p class="muet">${S.pluriel(l.length, "livre")} lu${l.length > 1 ? "s" : ""}${communs.length ? ` · ${communs.length} en commun avec toi, ${ecart < 1 ? "goûts très proches" : ecart < 1.8 ? "goûts assez proches" : "goûts différents"} (écart moyen ${S.fmtNote(ecart)})` : ""}</p></div></header>
    ${cours.length ? S.rangee("En ce moment", cours.map(t => t.cle)) : ""}
    ${coeurs.length ? S.rangee("Ses coups de cœur que tu n'as pas lus", coeurs) : ""}
    ${l.length ? `<section><h2>Ses dernières lectures</h2><div class="lignes">${l.slice(0, 40).map(e => S.ligne(e.cle, { sous: `${e.date ? "lu le " + S.fmtDate(e.date) : "lu"}${e.critique && !e.critique_privee ? ` · « ${esc(e.critique.slice(0, 80))} »` : ""}`, droite: e.note != null ? `<span class="badge ami">${S.fmtNote(e.note)}</span>` : "" })).join("")}</div></section>` : ""}
    <button class="lien danger" data-retirer>Retirer de mes amis</button>`;
  $("[data-retirer]", vue).onclick = async () => { if (await S.confirmer(`Retirer ${d.profil?.nom || pid} de tes amis ?`, "Retirer")) { await S.post("/api/amis/retirer", { pid }); await S.chargerEtat(); S.aller("#/amis"); } };
};

// ---------------------------------------------------------------- profil
P.profil = async vue => {
  const p = S.moi.profil || {};
  const l = S.lectures().filter(e => !e.abandon);
  const titres = S.vivants(S.moi.titres);
  const coeurs = Object.keys(titres).filter(c => titres[c].coeur);
  const favs = Object.entries(S.vivants(S.moi.favoris));
  const notes = Object.values(titres).map(t => t.note).filter(n => n != null);
  vue.innerHTML = `<header class="profil-tete">${S.avatar(S.etat.compte?.id || S.etat.appareil?.profil, p.nom, 72)}<div><h1>${esc(p.nom || "Moi")}</h1>${p.bio ? `<p class="muet">${esc(p.bio)}</p>` : ""}
      <p class="muet">${S.pluriel(l.length, "livre")} lu${l.length > 1 ? "s" : ""}${notes.length ? ` · note moyenne ${S.fmtNote(notes.reduce((a, b) => a + b, 0) / notes.length)}` : ""}</p>
      <div class="boutons gauche"><a class="bouton" href="#/reglages?o=profil">Modifier le profil</a><a class="bouton" href="#/stats">Mes stats</a></div></div></header>
    ${coeurs.length ? S.rangee("Coups de cœur", coeurs) : ""}
    ${favs.length ? `<section><h2>Auteurs favoris</h2><div class="puces">${favs.map(([id, f]) => `<a class="puce" href="#/auteur/${id}">${esc(f.nom)}</a>`).join("")}</div></section>` : ""}
    ${S.rangee("Dernières lectures", l.slice(0, 16).map(e => e.cle), "#/journal")}
    <nav class="liens-profil"><a href="#/journal">Journal</a><a href="#/listes">Listes</a><a href="#/amis">Amis</a><a href="#/stats">Stats</a><a href="#/reglages">Réglages</a></nav>`;
};

// ---------------------------------------------------------------- invitation
P.invitation = async (vue, args, params) => {
  const code = params.code || params.d || "";
  vue.innerHTML = S.chargement();
  const r = await S.post("/api/invitation/lire", { code }).catch(e => ({ erreur: e.message }));
  if (r.erreur || r.ok === false) { vue.innerHTML = S.vide("Invitation illisible : " + (r.erreur || "code incomplet")); return; }
  vue.innerHTML = `<div class="bienvenue"><h1>${esc(r.inviteur)} t'invite</h1><p class="muet">Crée ton compte : tu retrouveras tes lectures sur tous tes appareils, et ${esc(r.inviteur)} deviendra ton ami.</p>
    <section class="carte"><input class="champ" data-ident placeholder="Identifiant (lettres, chiffres, tirets)"><input class="champ" data-nom placeholder="Ton prénom"><input class="champ" type="password" data-mdp placeholder="Mot de passe (10 caractères au moins)">
    <div class="boutons"><button class="bouton" data-connexion>J'ai déjà un compte</button><button class="bouton plein" data-creer>Créer mon compte</button></div></section></div>`;
  const envoyer = async mode => {
    const res = await S.post("/api/invitation/rejoindre", { code, mode, identifiant: $("[data-ident]", vue).value, nom: $("[data-nom]", vue).value, mot_de_passe: $("[data-mdp]", vue).value });
    if (res.ok === false) return S.toast(res.erreur);
    await S.chargerEtat(); await S.chargerBase();
    if (res.secours) S.modale({ titre: "Garde ce code de secours", corps: `<p>Si tu oublies ton mot de passe, ce code te permettra d'en choisir un nouveau. Note-le quelque part.</p><p class="code-secours">${esc(res.secours)}</p>` });
    S.aller("#/");
  };
  $("[data-creer]", vue).onclick = () => envoyer("creer");
  $("[data-connexion]", vue).onclick = () => envoyer("connexion");
};

// ---------------------------------------------------------------- réglages
const RUBRIQUES = [["lecture", "Lecture"], ["notes", "Notes prédites"], ["profil", "Profil"], ["compte", "Compte et amis"], ["donnees", "Données"]];
const PRIO_CASES = [["accessibles", "Faciles à lire", "pour reprendre l'habitude en douceur"], ["courts", "Livres courts", "250 pages au plus"], ["pepites", "Pépites", "peu connus, mais adorés"],
  ["originalite", "Originalité", "thèmes que tu n'as jamais lus, livres confidentiels"], ["classiques", "Classiques", "écrits avant 1950"], ["recents", "Récents", "parus ces trois dernières années"]];
P.reglages = async (vue, args, params) => {
  const o = params.o || "lecture";
  vue.innerHTML = `<header class="entete"><h1>Réglages</h1><span class="muet mini">Muad'Dib ${esc(S.etat.app)}</span></header>
    <div class="onglets">${RUBRIQUES.map(([k, l]) => `<a href="#/reglages?o=${k}" class="${k === o ? "actif" : ""}">${l}</a>`).join("")}</div><div data-z class="reglages"></div>`;
  const z = $("[data-z]", vue);
  ({ lecture: rLecture, notes: rNotes, profil: rProfil, compte: rCompte, donnees: rDonnees }[o] || rLecture)(z);
};
const regler = (champs, toast = "Enregistré") => S.agir("profil", { champs: { reglages: champs } }, { toast, sansAnnuler: true });
async function rLecture(z) {
  const v = await S.api("/api/vitesse");
  const an = new Date().getFullYear(), obj = S.vivants(S.moi.objectifs)[String(an)] || {};
  z.innerHTML = `<section><h2>Ta vitesse de lecture</h2><p class="muet">Sert à estimer le temps de lecture de chaque livre. ${v.source === "seances" ? `Mesurée sur tes ${S.pluriel(v.n, "séance")} de lecture chronométrées : ${S.fmtNote(v.v)} pages par heure.` : v.source === "mesure" ? `Mesurée sur ${S.pluriel(v.n, "lecture")} où tu as noté le temps passé : ${S.fmtNote(v.v)} pages par heure.` : v.source === "reglage" ? "" : "Par défaut : 40 pages par heure (un roman courant). Note le temps passé quand tu finis un livre : Muad'Dib apprendra ta vitesse."}</p>
      <div class="imp-l"><span>Pages par heure</span><input type="range" min="15" max="90" step="5" value="${S.reglage("vitesse", null) || v.v}" data-vitesse><b data-vitesse-v>${S.reglage("vitesse", null) || Math.round(v.v)}</b></div>
      ${S.reglage("vitesse", null) ? `<button class="lien" data-auto>Revenir à la vitesse mesurée</button>` : ""}</section>
    <section><h2>Objectif ${an}</h2><p class="muet">Un nombre de livres, ou de pages, à lire cette année. Il s'affiche sur l'accueil, avec où tu devrais en être aujourd'hui.</p>
      <div class="deux"><label class="champ-l">Livres<input class="champ" type="number" min="0" data-obj-livres value="${obj.livres || ""}" placeholder="ex. 12"></label><label class="champ-l">ou pages<input class="champ" type="number" min="0" data-obj-pages value="${obj.pages || ""}" placeholder="ex. 4000"></label></div>
      <button class="bouton plein" data-obj>Enregistrer l'objectif</button></section>
    <section><h2>Séances de lecture</h2><p class="muet">Le bouton « Je lis » (accueil et fiche d'un livre en cours) ouvre un écran noir avec le temps qui passe. L'écran reste allumé, et à la fin tu notes la page où tu en es. Une playlist Spotify peut se lancer toute seule : sur la fiche du livre, « Ajouter une musique ».</p>
      <label class="case"><input type="checkbox" data-ndd ${S.reglage("seance_ndd", true) ? "checked" : ""}> Activer « Ne pas déranger » pendant la séance (téléphone Android ; la première fois, Android demande d'autoriser Muad'Dib)</label></section>`;
  const r = $("[data-vitesse]", z);
  r.oninput = () => { $("[data-vitesse-v]", z).textContent = r.value; };
  r.onchange = () => regler({ vitesse: +r.value }, "Vitesse enregistrée");
  const a = $("[data-auto]", z); if (a) a.onclick = () => regler({ vitesse: null }, "Vitesse mesurée");
  $("[data-ndd]", z).onchange = e => regler({ seance_ndd: e.target.checked }, e.target.checked ? "Ne pas déranger pendant les séances" : "Ne pas déranger désactivé");
  $("[data-obj]", z).onclick = () => S.agir("objectif", { annee: an, livres: +$("[data-obj-livres]", z).value || 0, pages: +$("[data-obj-pages]", z).value || 0 });
}
function rNotes(z) {
  const P_ = Object.assign({ force: 5, themes: [], decennies: [] }, S.reglage("priorites_pred", {}) || {});
  const envies = S.reglage("envies", []) || [];
  const nomTheme = id => id.startsWith("g:") ? S.genre(id.slice(2)) : id.slice(2);
  const decs = ["avant 1900", 1900, 1920, 1940, 1960, 1980, 2000, 2010, 2020];
  const ecrire = (maj, t) => regler({ priorites_pred: Object.assign({}, P_, maj) }, t || "Priorités enregistrées : les notes prédites se recalculent");
  z.innerHTML = `<section><h2>Priorités</h2><p class="muet">Ce que tu veux voir monter dans tes notes prédites. Ce n'est pas appris de tes notes : un coup de pouce que tu choisis, visible dans « Pourquoi ? » sur chaque livre.</p>
      <div class="prio-cases">${PRIO_CASES.map(([k, l, s]) => `<label class="prio-case"><input type="checkbox" data-prio="${k}" ${P_[k] ? "checked" : ""}><span>${l}<small>${s}</small></span></label>`).join("")}</div>
      <div class="prio-bloc"><span class="libelle">Genres et thèmes</span><div class="puces">${(P_.themes || []).map(id => `<button class="puce actif" data-retire="${esc(id)}">${esc(nomTheme(id))} ×</button>`).join("") || `<span class="mini discret">aucun</span>`}</div>
        <div class="puces">${Object.entries(S.base.genres || {}).filter(([k]) => !(P_.themes || []).includes("g:" + k)).map(([k, l]) => `<button class="puce discrete" data-ajoute="g:${k}">${esc(l)}</button>`).join("")}</div>
        <div class="prio-ajout"><input class="champ" data-theme placeholder="Un thème précis (ex. : time travel, mer, dystopie) puis Entrée"></div></div>
      <div class="prio-bloc"><span class="libelle">Époques</span><div class="puces">${decs.map(d => `<button class="puce${(P_.decennies || []).map(String).includes(String(d)) ? " actif" : ""}" data-dec="${d}">${typeof d === "number" ? d + "s" : d}</button>`).join("")}</div></div>
      <div class="imp-l"><span>Force des priorités<small>à 5 : jusqu'à environ 1 point ; à 10, le double</small></span><input type="range" min="1" max="10" value="${P_.force || 5}" data-force><b data-force-v>${P_.force || 5}</b></div></section>
    <section><h2>Envies du moment</h2>${envies.length ? `<p class="muet">Les livres qui ressemblent à ceux-ci montent dans tes notes prédites (jusqu'à 0,8 point).</p><div class="lignes">${envies.map(e => `<div class="ligne-envie"><a href="#/livre/${e.cle}">${esc(e.t)}</a><span class="mini discret">depuis le ${S.fmtDate(e.date)}</span><button class="lien" data-envie-retire="${e.cle}">Retirer</button></div>`).join("")}</div>`
      : `<p class="muet">Aucune. Sur la fiche d'un livre : « Je cherche des livres dans ce genre ».</p>`}</section>
    <section><h2>Contraste</h2><div class="imp-l"><span>Contraste des notes prédites<small>plus c'est haut, plus ce que tu vas aimer monte et le reste descend</small></span><input type="range" min="1" max="1.6" step="0.05" value="${S.reglage("contraste_pred", 1.15)}" data-contraste><b data-contraste-v>×${String(S.reglage("contraste_pred", 1.15)).replace(".", ",")}</b></div></section>
    <section data-modele></section>`;
  $$("[data-prio]", z).forEach(c => c.onchange = () => ecrire({ [c.dataset.prio]: c.checked }));
  $$("[data-dec]", z).forEach(b => b.onclick = () => { const l = (P_.decennies || []).map(String), d = b.dataset.dec; ecrire({ decennies: l.includes(d) ? l.filter(x => x !== d) : [...l, d] }); });
  $$("[data-retire]", z).forEach(b => b.onclick = () => ecrire({ themes: P_.themes.filter(x => x !== b.dataset.retire) }));
  $$("[data-ajoute]", z).forEach(b => b.onclick = () => ecrire({ themes: [...(P_.themes || []), b.dataset.ajoute] }, "Thème ajouté"));
  $("[data-theme]", z).onkeydown = e => { const v = e.target.value.trim().toLowerCase(); if (e.key === "Enter" && v) ecrire({ themes: [...(P_.themes || []), "s:" + v] }, "Thème ajouté"); };
  $$("[data-envie-retire]", z).forEach(b => b.onclick = () => regler({ envies: envies.filter(e => e.cle !== b.dataset.envieRetire) }, "Envie retirée"));
  const f = $("[data-force]", z); f.oninput = () => { $("[data-force-v]", z).textContent = f.value; }; f.onchange = () => ecrire({ force: +f.value });
  const c = $("[data-contraste]", z); c.oninput = () => { $("[data-contraste-v]", z).textContent = "×" + String(c.value).replace(".", ","); }; c.onchange = () => regler({ contraste_pred: +c.value });
  S.api("/api/modele").then(r => {
    const zm = $("[data-modele]", z); if (!zm || !r.n) return;
    zm.innerHTML = `<h2>Ce que Muad'Dib a compris de tes goûts</h2><p class="muet">Sur ${S.pluriel(r.n, "livre")} noté${r.n > 1 ? "s" : ""} : ta moyenne ${S.fmtNote(r.ta_moy)}, tu suis les lecteurs à ${Math.round(r.pente * 100)} %.${r.mae != null ? ` La prédiction se trompe en moyenne de ${S.fmtNote(r.mae)} point (${S.fmtNote(r.mae_base)} avec la seule note des lecteurs).` : ""}</p>
      <div class="lignes">${r.gouts.slice(0, 14).map(g => `<div class="gout-l"><span>${g.famille === "genre" ? esc(S.genre(g.id)) : g.famille === "auteur" ? esc(g.nom || "Un auteur") : esc(g.id)} <small class="muet">${{ auteur: "auteur", genre: "genre", sujet: "thème", decennie: "époque", longueur: "longueur", difficulte: "difficulté" }[g.famille] || g.famille} · ${S.pluriel(g.n, "livre")}</small></span><b class="${g.effet > 0 ? "plus" : "moins"}">${g.effet > 0 ? "+" : "−"}${S.fmtNote(Math.abs(g.effet))}</b></div>`).join("")}</div>`;
  }).catch(() => {});
}
function rProfil(z) {
  const p = S.moi.profil || {};
  z.innerHTML = `<section><label class="champ-l">Nom<input class="champ" data-nom value="${esc(p.nom || "")}"></label><label class="champ-l">Quelques mots sur toi<textarea class="champ" rows="3" data-bio>${esc(p.bio || "")}</textarea></label>
    <label class="champ-l">Photo<input type="file" accept="image/*" data-photo></label><div class="boutons"><button class="bouton plein" data-ok>Enregistrer</button></div></section>`;
  $("[data-ok]", z).onclick = () => S.agir("profil", { champs: { nom: $("[data-nom]", z).value.trim() || p.nom, bio: $("[data-bio]", z).value } });
  $("[data-photo]", z).onchange = e => {
    const f = e.target.files[0]; if (!f) return;
    const img = new Image();
    img.onload = () => { const c = document.createElement("canvas"); const t = 256, s = Math.min(img.width, img.height); c.width = c.height = t;
      c.getContext("2d").drawImage(img, (img.width - s) / 2, (img.height - s) / 2, s, s, 0, 0, t, t);
      S.agir("profil", { champs: { photo_perso: c.toDataURL("image/jpeg", 0.85) } }, { toast: "Photo enregistrée" }); };
    img.src = URL.createObjectURL(f);
  };
}
function rCompte(z) {
  const c = S.etat.compte || {}, g = S.etat.appareil?.github || {}, s = S.etat.sync || {};
  z.innerHTML = `<section><h2>Compte</h2>${c.connecte ? `<p>Connecté : <b>${esc(c.id)}</b>. ${s.erreur ? `<span class="danger">Mais la synchro échoue : ${esc(s.erreur)}</span>` : "Tes lectures te suivent sur tous tes appareils : sur le téléphone, « J'ai déjà un compte » avec cet identifiant."}</p><div class="boutons gauche"><button class="bouton" data-deco>Me déconnecter</button></div>`
      : `<p class="muet">Un compte (identifiant et mot de passe) garde tes lectures sur GitHub, chiffrées pour ce qui est privé, et permet d'avoir des amis. Il faut d'abord régler le dépôt ci-dessous.</p>
      <div class="deux"><input class="champ" data-ident placeholder="Identifiant" value="${esc(S.etat.appareil?.profil || "")}"><input class="champ" type="password" data-mdp placeholder="Mot de passe (10 caractères au moins)"></div>
      <div class="boutons gauche"><button class="bouton plein" data-creer>Créer le compte (avec mes lectures)</button><button class="bouton" data-connexion>Me connecter</button></div>`}</section>
    <section><h2>Synchronisation (GitHub)</h2><p class="muet">${s.active ? (s.erreur ? "Erreur : " + esc(s.erreur) : s.derniere ? "Dernière synchro : " + new Date(s.derniere * 1000).toLocaleString("fr-FR") : "En attente") : "Pas encore réglée."}</p>
      <label class="champ-l">Dépôt (compte/nom)<input class="champ" data-depot value="${esc(g.depot || "")}" placeholder="Laloyl-gif/MuadDib"></label>
      <label class="champ-l">Jeton GitHub (Contents : Read and write)<input class="champ" type="password" data-jeton value="${g.jeton ? "••••" : ""}" placeholder="github_pat_…"></label>
      <div class="boutons gauche"><button class="bouton plein" data-sync-ok>Enregistrer</button></div></section>
    <section><h2>Hardcover (facultatif)</h2><p class="muet">Plus de notes de lecteurs. Crée un compte gratuit sur hardcover.app, puis Paramètres › API : colle la clé ici.</p>
      <input class="champ" type="password" data-hc value="${S.etat.appareil?.hardcover ? "••••" : ""}" placeholder="Clé Hardcover"><div class="boutons gauche"><button class="bouton" data-hc-ok>Enregistrer</button></div></section>`;
  const on = (s, f) => { const b = $(s, z); if (b) b.onclick = f; };
  const recharger = async () => { await S.chargerEtat(); await S.chargerBase(); S.rafraichir(); };
  on("[data-deco]", async () => { if (await S.confirmer("Te déconnecter sur cet appareil ?", "Me déconnecter")) { await S.post("/api/compte/deconnexion"); await S.chargerEtat(); S.aller("#/"); } });
  on("[data-creer]", async () => {
    const ident = $("[data-ident]", z).value.trim().toLowerCase(), local = S.etat.appareil?.profil || "";
    try {
      // même identifiant que le profil de cet appareil : il devient le compte ; sinon, nouveau compte qui garde tes lectures
      const r = await S.post("/api/compte/creer", ident === local ? { convertir: true, mot_de_passe: $("[data-mdp]", z).value } : { identifiant: ident, garder_local: true, mot_de_passe: $("[data-mdp]", z).value });
      S.modale({ titre: r.avertissement ? "Compte créé, pas encore en ligne" : "Compte créé", corps: `<p>Ton identifiant : <b>${esc(r.identifiant)}</b>. Sur le téléphone : « J'ai déjà un compte », avec cet identifiant et ce mot de passe.</p>${r.avertissement ? `<p class="danger">${esc(r.avertissement)}</p>` : ""}` });
      recharger();
    } catch (e) { S.toast(e.message); }
  });
  on("[data-connexion]", async () => { try { await S.post("/api/compte/connexion", { identifiant: $("[data-ident]", z).value, mot_de_passe: $("[data-mdp]", z).value, garder_local: true }); S.toast("Connecté"); recharger(); } catch (e) { S.toast(e.message); } });
  on("[data-sync-ok]", async () => { await S.post("/api/reglages", { github: { depot: $("[data-depot]", z).value, jeton: $("[data-jeton]", z).value } }); S.toast("Enregistré"); recharger(); });
  on("[data-hc-ok]", async () => { await S.post("/api/reglages", { hardcover: $("[data-hc]", z).value }); S.toast("Clé Hardcover enregistrée"); recharger(); });
}
function rDonnees(z) {
  z.innerHTML = `<section><h2>Importer tes lectures</h2><p class="muet">Une sauvegarde de Muad'Dib (le fichier .json de « Télécharger mes données », ou son CSV), un CSV exporté de <b>Goodreads</b> (My Books › Import and export › Export library) ou de <b>StoryGraph</b> (Manage account › Export), ou un tableur avec les colonnes Titre, Auteur, Note (sur 5 ou 10, ou une colonne « Note /10 »), Date de lecture, Statut (lu, en cours, à lire, abandonné). Rien n'est écrasé : ce qui est déjà là et plus récent reste.</p>
      <input type="file" accept=".csv,.json,text/csv,application/json" data-fichier><div data-tache></div></section>
    ${/Windows/i.test(navigator.userAgent) ? `<section><h2>Raccourci du bureau</h2><p class="muet">Crée le raccourci « Muad'Dib » sur le bureau et dans le menu Démarrer.</p><button class="bouton" data-raccourci>Créer le raccourci du bureau</button></section>` : ""}
    <section><h2>Hors ligne</h2><p class="muet">Muad'Dib garde sur l'appareil les fiches, couvertures, auteurs et palmarès de tes livres (en cours, pile à lire, listes, lus) : tout s'ouvre sans réseau, dans le train ou en avion. Ça se met à jour seul une fois par jour.</p>
      <label class="case"><input type="checkbox" data-hl ${S.reglage("hors_ligne", true) !== false ? "checked" : ""}> Tout garder pour le hors ligne</label>
      <p class="mini discret" data-hl-etat></p><button class="bouton" data-hl-go>Préparer maintenant</button></section>
    <section><h2>Exporter</h2><p class="muet">Tout ton profil dans un fichier (lectures, notes, listes, réglages).</p><a class="bouton" href="/api/export" download="muaddib.json">Télécharger mes données</a></section>`;
  const hlEtat = $("[data-hl-etat]", z);
  const suivreHL = async () => {
    const h = await S.api("/api/hors_ligne").catch(() => null);
    if (!h || !hlEtat.isConnected) return;
    const t = h.tache;
    hlEtat.textContent = t && !t.fini ? `Préparation… ${t.fait} / ${t.total} livres` : t?.erreur ? t.erreur : h.t ? `Prêt : ${S.pluriel(h.n || 0, "livre")} disponible${(h.n || 0) > 1 ? "s" : ""} hors ligne (mis à jour le ${S.fmtDate(new Date(h.t * 1000).toISOString().slice(0, 10))}).` : "Pas encore préparé.";
    if (t && !t.fini) setTimeout(suivreHL, 1500);
  };
  suivreHL();
  $("[data-hl]", z).onchange = e => regler({ hors_ligne: e.target.checked }, e.target.checked ? "Hors ligne activé" : "Hors ligne désactivé");
  $("[data-hl-go]", z).onclick = async () => { await S.post("/api/hors_ligne").catch(er => S.toast(er.message)); setTimeout(suivreHL, 400); };
  const rac = $("[data-raccourci]", z);
  if (rac) rac.onclick = async () => { try { await S.post("/api/raccourci"); S.toast("Raccourci créé sur le bureau et dans le menu Démarrer"); } catch (er) { S.toast(er.message); } };
  $("[data-fichier]", z).onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    const r = await S.post("/api/import", await f.arrayBuffer(), true).catch(err => ({ erreur: err.message }));
    if (r.erreur) return S.toast(r.erreur);
    const zt = $("[data-tache]", z);
    const suivre = async () => {
      const t = await S.api("/api/tache/" + r.tache).catch(() => null);
      if (!t) return;
      zt.innerHTML = `<p>${t.fini ? (t.erreur ? "Erreur : " + esc(t.erreur) : `Fini : ${S.pluriel(t.trouves, "livre")} importé${t.trouves > 1 ? "s" : ""}.`) : `Import… ${t.fait} / ${t.total}`}</p>${t.fini && t.non_trouves.length ? `<details><summary>${S.pluriel(t.non_trouves.length, "livre")} introuvable${t.non_trouves.length > 1 ? "s" : ""}</summary><p class="mini">${t.non_trouves.map(esc).join("<br>")}</p></details>` : ""}`;
      if (!t.fini) setTimeout(suivre, 1200); else { await S.chargerEtat(); await S.chargerBase(); }
    };
    suivre();
  };
}
})();

"""Les données de Muad'Dib : ton profil (fusionnable entre appareils), ceux de tes amis, et cet appareil.

Un profil est un document JSON fait de sections (titres = tes livres, journal = tes lectures, pal = ta pile à lire…). Chaque section est un dictionnaire
clé -> entrée, et chaque entrée porte sa date de modification « maj ». Deux copies d'un même profil (téléphone et PC)
se fusionnent donc sans conflit : pour chaque clé, l'entrée la plus récente gagne. Une suppression est une entrée
{"x": true} (pierre tombale), pour qu'elle se propage elle aussi.
"""
import base64
import copy
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import uuid

import config

FORMAT = 1
SECTIONS = ("titres", "journal", "pal", "listes", "favoris", "objectifs", "classements", "seances")
PRIVEES = ("seances",)                               # sections jamais montrées aux amis (tes séances de lecture)
# un livre : note, coup de cœur, état (en cours, lu, abandonné), page où tu en es, ta difficulté ressentie…
CHAMPS_TITRE = {"note", "coeur", "lu", "etat", "page", "debut", "etiquettes", "citations", "prive", "difficulte", "format",
                "pages", "possede", "conseils", "musique"}
# une lecture terminée (ou abandonnée) : dates, note, critique, format, temps passé
CHAMPS_JOURNAL = {"cle", "date", "debut", "note", "relecture", "critique", "critique_privee", "format", "heures", "pages",
                  "prive", "coeur", "approx", "abandon", "page"}
CHAMPS_PROFIL = {"nom", "bio", "banniere", "reglages", "accueil", "couleur", "photo", "amis", "photo_perso"}
FORMATS = ("papier", "poche", "numerique", "audio")


def maintenant():
    return round(time.time(), 3)


def ecrire_json(chemin, donnees):
    """Écriture atomique (un fichier à moitié écrit ne remplace jamais le bon)."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = f"{chemin}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, chemin)


def lire_json(chemin, defaut=None):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return copy.deepcopy(defaut)


def slug(nom):
    s = nom.lower()
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for c in a:
            s = s.replace(c, b)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "profil"


def profil_vide(pid, nom):
    d = {"format": FORMAT, "id": pid, "profil": {"nom": nom, "bio": "", "banniere": None, "reglages": {},
                                                  "accueil": None, "maj": maintenant()}}
    for s in SECTIONS:
        d[s] = {}
    return d


# ---------------------------------------------------------------- fusion
def _plus_recente(a, b):
    """L'entrée qui gagne entre deux versions de la même clé."""
    if a is None:
        return b
    if b is None:
        return a
    ma, mb = a.get("maj", 0), b.get("maj", 0)
    if ma != mb:
        return a if ma > mb else b
    if a.get("masque") != b.get("masque"):          # à égalité, la version complète (non expurgée) gagne
        return b if a.get("masque") else a
    return a if json.dumps(a, sort_keys=True) >= json.dumps(b, sort_keys=True) else b


def fusionner(a, b):
    """Fusionne deux copies d'un même profil (aucune n'est modifiée)."""
    if not b:
        return copy.deepcopy(a)
    if not a:
        return copy.deepcopy(b)
    r = copy.deepcopy(a)
    r["profil"] = copy.deepcopy(_plus_recente(a.get("profil"), b.get("profil")))
    for s in SECTIONS:
        sa, sb = r.setdefault(s, {}), b.get(s) or {}
        for k, v in sb.items():
            avant = sa.get(k)
            g = _plus_recente(avant, v)
            if g is v:
                sa[k] = copy.deepcopy(v)
            if s == "titres":
                sa[k] = _completer_titre(sa[k], v if g is avant else avant)
    return r


def _completer_titre(gagnant, autre):
    """Un film : la version la plus récente gagne, mais une information qu'elle ne connaît pas du tout (clé absente,
    par exemple un coup de cœur venu d'un import que l'autre appareil n'a pas fait) est reprise de l'autre version.
    Une valeur posée exprès (coup de cœur retiré = False) reste telle quelle."""
    if not gagnant or not autre or gagnant.get("x") or autre.get("x") or gagnant.get("masque") or autre.get("masque"):
        return gagnant
    manque = {c: v for c, v in autre.items() if c not in gagnant and c not in ("maj", "x")}
    return dict(gagnant, **copy.deepcopy(manque)) if manque else gagnant


# ---------------------------------------------------------------- partie privée
def _est_cache(doc, s, k, v):
    if s in PRIVEES:
        return True
    if v.get("x"):
        return False
    if s == "titres":
        return bool(v.get("prive"))
    if s == "journal":
        t = (doc.get("titres") or {}).get(v.get("cle")) or {}
        return bool(v.get("prive") or t.get("prive"))
    if s == "listes":
        return bool(v.get("privee"))
    return False


def separer(doc):
    """(public, prive) : ce que tes amis peuvent lire, et ce qui reste à toi (films cachés, critiques privées…)."""
    pub = {k: copy.deepcopy(v) for k, v in doc.items() if k not in SECTIONS}
    priv = {"format": FORMAT, "id": doc.get("id")}
    for s in SECTIONS:
        pub[s], priv[s] = {}, {}
        if s in PRIVEES:                        # rien dans la partie publique, pas même les clés
            priv[s] = copy.deepcopy(doc.get(s) or {})
            continue
        for k, v in (doc.get(s) or {}).items():
            if _est_cache(doc, s, k, v):
                priv[s][k] = v
                pub[s][k] = {"x": True, "masque": True, "maj": v.get("maj", 0)}
            elif s == "journal" and v.get("critique_privee") and v.get("critique"):
                priv[s][k] = v
                e = dict(v, critique="", masque=True)
                pub[s][k] = e
            else:
                pub[s][k] = v
    return pub, priv


def _cles(phrase, pid):
    if phrase.startswith("cle:"):                 # clé déjà dérivée d'un mot de passe de compte (voir compte.py)
        base = bytes.fromhex(phrase[4:])
        return base[:32], base[32:]
    base = hashlib.pbkdf2_hmac("sha256", phrase.encode("utf-8"), b"muaddib:" + pid.encode("utf-8"), 120_000, 64)
    return base[:32], base[32:]


def _flux(cle, nonce, n):
    sortie, i = bytearray(), 0
    while len(sortie) < n:
        sortie += hmac.new(cle, nonce + i.to_bytes(8, "big"), hashlib.sha256).digest()
        i += 1
    return bytes(sortie[:n])


def chiffrer(donnees, phrase, pid):
    """Chiffre la partie privée avec ta phrase secrète (HMAC-SHA256 en mode compteur + authentification)."""
    k_chif, k_auth = _cles(phrase, pid)
    clair = json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    nonce = secrets.token_bytes(16)
    chif = bytes(a ^ b for a, b in zip(clair, _flux(k_chif, nonce, len(clair))))
    tag = hmac.new(k_auth, nonce + chif, hashlib.sha256).digest()
    return {"format": FORMAT, "chiffre": base64.b64encode(nonce + tag + chif).decode("ascii")}


def dechiffrer(enveloppe, phrase, pid):
    """La partie privée en clair, ou None (mauvaise phrase secrète, fichier abîmé)."""
    try:
        brut = base64.b64decode(enveloppe["chiffre"])
    except (KeyError, TypeError, ValueError):
        return None
    nonce, tag, chif = brut[:16], brut[16:48], brut[48:]
    k_chif, k_auth = _cles(phrase, pid)
    if not hmac.compare_digest(tag, hmac.new(k_auth, nonce + chif, hashlib.sha256).digest()):
        return None
    clair = bytes(a ^ b for a, b in zip(chif, _flux(k_chif, nonce, len(chif))))
    try:
        return json.loads(clair.decode("utf-8"))
    except ValueError:
        return None


# ---------------------------------------------------------------- le stock
def est_livre(cle):
    return isinstance(cle, str) and cle.startswith("b:")


def livres_seulement(doc):
    """Ce qui n'est pas un livre (des films de Silencio arrivés par un mauvais dépôt, par exemple) ne rentre pas."""
    if not isinstance(doc, dict):
        return doc
    d = dict(doc)
    for s in ("titres", "pal"):
        if isinstance(d.get(s), dict):
            d[s] = {k: v for k, v in d[s].items() if est_livre(k)}
    if isinstance(d.get("journal"), dict):
        d["journal"] = {k: v for k, v in d["journal"].items() if not isinstance(v, dict) or v.get("x") or est_livre(v.get("cle"))}
    if isinstance(d.get("listes"), dict):
        d["listes"] = {k: (dict(v, items=[i for i in v.get("items") or [] if est_livre(i)]) if isinstance(v, dict) and not v.get("x") else v)
                       for k, v in d["listes"].items()}
    for s in [k for k in d if k not in SECTIONS and k not in ("id", "profil", "format", "maj", "prive")]:
        d.pop(s, None)                       # sections d'une autre appli (watchlist, episodes…)
    return d


def _details_pal(d):
    """Les détails facultatifs d'un livre de ta pile à lire : raison, priorité, conseillé par, envie."""
    r = {"note": str(d.get("note") or "")[:120]}
    if d.get("prio") is not None:
        r["prio"] = _prio(d["prio"])
    if isinstance(d.get("conseils"), list):
        r["conseils"] = [str(x)[:40] for x in d["conseils"] if str(x).strip()][:8]
    if d.get("possede") is not None:
        r["possede"] = bool(d["possede"])
    return r


def _prio(v):
    try:
        return max(0, min(3, int(v or 0)))
    except (TypeError, ValueError):
        return 0


def _jour(v, defaut=None):
    v = str(v or "")[:10]
    return v if re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", v) else defaut


class Stock:
    """Ton profil, celui de tes amis et les réglages de cet appareil. Toutes les modifications passent par action()."""

    def __init__(self, dossier=None):
        self.dossier = dossier or config.DONNEES
        self.verrou = threading.RLock()
        self.f_appareil = os.path.join(self.dossier, "appareil.json")
        self.appareil = lire_json(self.f_appareil, {}) or {}
        if not self.appareil.get("app"):
            self.appareil["app"] = uuid.uuid4().hex[:10]
            self.sauver_appareil()
        self.doc = None
        self.amis = {}
        self.historique = []
        self.ecoutes = []
        self.version = 0
        self.charger()

    @property
    def pid(self):
        return self.appareil.get("profil") or ""

    def _f_profil(self, pid=None):
        return os.path.join(self.dossier, "profils", f"{pid or self.pid}.json")

    def sauver_appareil(self):
        with self.verrou:
            ecrire_json(self.f_appareil, self.appareil)

    def charger(self):
        with self.verrou:
            self.doc = lire_json(self._f_profil()) if self.pid else None
            if self.doc:
                for s in SECTIONS:
                    self.doc.setdefault(s, {})
            self.amis = {}
            dossier = os.path.join(self.dossier, "amis")
            if os.path.isdir(dossier):
                for f in sorted(os.listdir(dossier)):
                    if f.endswith(".json") and f[:-5] != self.pid:
                        d = lire_json(os.path.join(dossier, f))
                        if d and d.get("id"):
                            self.amis[d["id"]] = livres_seulement(d)
            self.version += 1

    def sauver(self):
        with self.verrou:
            if self.doc:
                ecrire_json(self._f_profil(), self.doc)

    def choisir_profil(self, pid, nom=None, doc=None):
        with self.verrou:
            pid = slug(pid)
            self.appareil["profil"] = pid
            self.sauver_appareil()
            existant = lire_json(self._f_profil(pid))
            base = existant or doc or self.amis.get(pid) or profil_vide(pid, nom or pid)
            if doc and existant:
                base = fusionner(existant, doc)
            base["id"] = pid
            for s in SECTIONS:
                base.setdefault(s, {})
            if nom and not existant and not doc:
                base["profil"]["nom"] = nom
            self.doc = base
            self.amis.pop(pid, None)
            self.historique = []
            self.sauver()
            self.version += 1
            return self.doc

    def enregistrer_ami(self, doc):
        with self.verrou:
            if not doc or not doc.get("id") or doc["id"] == self.pid:
                return
            doc = livres_seulement(doc)
            self.amis[doc["id"]] = doc
            ecrire_json(os.path.join(self.dossier, "amis", f"{doc['id']}.json"), doc)
            self.version += 1

    def integrer(self, autre):
        with self.verrou:
            if not self.doc or not autre:
                return False
            autre = livres_seulement(autre)
            avant = json.dumps(self.doc, sort_keys=True)
            self.doc = fusionner(self.doc, autre)
            self.doc["id"] = self.pid
            if json.dumps(self.doc, sort_keys=True) == avant:
                return False
            self.sauver()
            self.version += 1
            return True

    # ---- modifications
    def _poser(self, trace, section, cle, entree):
        ancien = self.doc[section].get(cle)
        trace.append((section, cle, copy.deepcopy(ancien)))
        entree = dict(entree)
        entree["maj"] = max(maintenant(), (ancien or {}).get("maj", 0) + 0.001)
        entree.pop("masque", None)
        self.doc[section][cle] = entree
        return entree

    def _supprimer(self, trace, section, cle):
        if cle in self.doc[section] and not self.doc[section][cle].get("x"):
            self._poser(trace, section, cle, {"x": True})

    def titre(self, cle):
        t = self.doc["titres"].get(cle)
        return {} if not t or t.get("x") else dict(t)

    def action(self, type_, d):
        """Applique une action du navigateur. Renvoie {"modifs": [[section, clé, entrée]]}."""
        with self.verrou:
            if not self.doc:
                raise ValueError("Aucun profil choisi sur cet appareil.")
            if type_ == "annuler":
                return self.annuler()
            trace = []
            f = getattr(self, "_a_" + str(type_), None)
            if f is None:
                raise ValueError(f"Action inconnue : {type_}")
            libelle = f(trace, d)
            if not trace:
                return {"modifs": []}
            if not d.get("silencieux"):
                self.historique.append((libelle or type_, trace, time.time()))
                del self.historique[:-60]
            self.sauver()
            self.version += 1
            return {"modifs": [[s, k, self.doc[s].get(k) if s != "profil" else self.doc["profil"]] for s, k, _ in trace]}

    def annuler(self):
        if not self.historique:
            return {"modifs": [], "libelle": ""}
        libelle, trace, _ = self.historique.pop()
        modifs = []
        for s, k, ancien in reversed(trace):
            if s == "profil":
                self.doc["profil"] = dict(ancien or {}, maj=maintenant())
                modifs.append(["profil", "", self.doc["profil"]])
                continue
            e = dict(ancien) if ancien else {"x": True}
            e["maj"] = max(maintenant(), (self.doc[s].get(k) or {}).get("maj", 0) + 0.001)
            self.doc[s][k] = e
            modifs.append([s, k, e])
        self.sauver()
        self.version += 1
        return {"modifs": modifs, "libelle": libelle}

    def journal_recent(self):
        return [{"libelle": l, "quand": q, "n": len(t)} for l, t, q in reversed(self.historique[-30:])]

    # ---- les actions (une méthode par type)
    def _maj_titre(self, trace, cle, **champs):
        t = self.titre(cle)
        t.update(champs)
        return self._poser(trace, "titres", cle, t)

    def _quitte_pal(self, trace, cle):
        """Commencé ou lu : le livre quitte ta pile à lire (qui te l'a conseillé reste noté sur le livre)."""
        p = self.doc["pal"].get(cle)
        if not p or p.get("x"):
            return
        if p.get("conseils"):
            self._maj_titre(trace, cle, conseils=p["conseils"][:8])
        self._supprimer(trace, "pal", cle)

    def _a_noter(self, trace, d):
        cle, note = d["cle"], _note(d.get("note"))
        champs = {"note": note}
        if note is not None:
            champs["lu"] = True
            if self.titre(cle).get("etat") in (None, "", "en_cours"):
                champs["etat"] = "lu"
        self._maj_titre(trace, cle, **champs)
        if note is not None:
            self._quitte_pal(trace, cle)
        return "Note" if note is not None else "Note retirée"

    def _a_coeur(self, trace, d):
        self._maj_titre(trace, d["cle"], coeur=bool(d.get("val")))
        return "Coup de cœur"

    def _a_titre(self, trace, d):
        champs = {k: v for k, v in (d.get("champs") or {}).items() if k in CHAMPS_TITRE}
        if "note" in champs:
            champs["note"] = _note(champs["note"])
        if "difficulte" in champs:
            champs["difficulte"] = max(1, min(5, int(champs["difficulte"]))) if champs["difficulte"] else None
        if "musique" in champs:
            champs["musique"] = str(champs["musique"] or "").strip()[:300] or None
        self._maj_titre(trace, d["cle"], **champs)
        return "Fiche du livre"

    def _a_commencer(self, trace, d):
        """Je commence ce livre : il passe « en cours » (page 0, date du jour) et quitte la pile à lire."""
        cle = d["cle"]
        t = self.titre(cle)
        self._maj_titre(trace, cle, etat="en_cours", page=int(d.get("page") or 0), debut=_jour(d.get("debut"), time.strftime("%Y-%m-%d")),
                        relecture=bool(t.get("lu")), **({"format": d["format"]} if d.get("format") in FORMATS else {}))
        self._quitte_pal(trace, cle)
        return "Lecture commencée"

    def _a_progression(self, trace, d):
        """J'en suis page N (ou : à N %)."""
        cle = d["cle"]
        t = self.titre(cle)
        page = max(0, int(d.get("page") or 0))
        champs = {"page": page}
        if t.get("etat") != "en_cours":
            champs.update(etat="en_cours", debut=t.get("debut") or time.strftime("%Y-%m-%d"))
        self._maj_titre(trace, cle, **champs)
        return f"Page {page}"

    def _a_terminer(self, trace, d):
        """J'ai fini ce livre : une lecture rejoint ton journal (dates, note, critique), le livre est « lu »."""
        cle = d["cle"]
        t = self.titre(cle)
        e = {k: v for k, v in (d.get("entree") or {}).items() if k in CHAMPS_JOURNAL}
        e["cle"] = cle
        e["date"] = _jour(e.get("date"), time.strftime("%Y-%m-%d")) if not (d.get("entree") or {}).get("date_inconnue") else ""
        if not e["date"]:
            e["approx"] = True
        e["debut"] = _jour(e.get("debut") or t.get("debut"))
        e["note"] = _note(e.get("note"))
        if e.get("format") not in FORMATS:
            e.pop("format", None)
        e["relecture"] = bool(t.get("lu")) or any(v.get("cle") == cle and not v.get("x") and not v.get("abandon")
                                                  for v in self.doc["journal"].values())
        jid = (d.get("entree") or {}).get("id") or ("j" + uuid.uuid4().hex[:12])
        nouveau = jid not in self.doc["journal"] or self.doc["journal"][jid].get("x")
        ancien = self.doc["journal"].get(jid) or {}
        if ancien and not ancien.get("x"):
            e = dict({k: v for k, v in ancien.items() if k != "maj"}, **e)
        self._poser(trace, "journal", jid, e)
        champs = {"lu": True, "etat": "lu", "page": None, "debut": None}
        if e["note"] is not None:
            champs["note"] = e["note"]
        if e.get("coeur"):
            champs["coeur"] = True
        if e.get("format"):
            champs["format"] = e["format"]
        self._maj_titre(trace, cle, **champs)
        self._quitte_pal(trace, cle)
        return "Lecture ajoutée" if nouveau else "Lecture modifiée"

    def _a_abandonner(self, trace, d):
        """J'arrête ce livre : il garde la page atteinte, une lecture « abandonnée » rejoint le journal."""
        cle = d["cle"]
        t = self.titre(cle)
        jid = "j" + uuid.uuid4().hex[:12]
        self._poser(trace, "journal", jid, {"cle": cle, "date": time.strftime("%Y-%m-%d"), "debut": t.get("debut"), "abandon": True,
                                            "page": t.get("page") or int(d.get("page") or 0), "note": _note(d.get("note")),
                                            "critique": str(d.get("critique") or "")[:4000]})
        self._maj_titre(trace, cle, etat="abandon", **({"note": _note(d["note"])} if d.get("note") else {}))
        self._quitte_pal(trace, cle)
        return "Livre abandonné"

    def _a_lu(self, trace, d):
        """Marqué lu (sans date), ou plus lu."""
        cle, val = d["cle"], bool(d.get("val", True))
        if val:
            self._maj_titre(trace, cle, lu=True, etat="lu")
            self._quitte_pal(trace, cle)
        else:
            self._maj_titre(trace, cle, lu=False, note=None, etat=None)
        return "Marqué lu" if val else "Marqué pas lu"

    def _a_journal(self, trace, d):
        """Modifie une lecture du journal (dates, note, critique…)."""
        e = {k: v for k, v in (d.get("entree") or {}).items() if k in CHAMPS_JOURNAL}
        jid = (d.get("entree") or {}).get("id")
        if not jid or jid not in self.doc["journal"]:
            return self._a_terminer(trace, {"cle": e.get("cle"), "entree": d.get("entree")})
        ancien = self.doc["journal"][jid]
        if "note" in e:
            e["note"] = _note(e["note"])
        self._poser(trace, "journal", jid, dict({k: v for k, v in ancien.items() if k != "maj"}, **e))
        return "Lecture modifiée"

    def _a_suppr_journal(self, trace, d):
        e = self.doc["journal"].get(d["id"]) or {}
        self._supprimer(trace, "journal", d["id"])
        cle = e.get("cle")
        if cle and not any(v.get("cle") == cle and not v.get("x") for v in self.doc["journal"].values()):
            t = self.titre(cle)
            if t.get("etat") in ("lu", "abandon"):
                self._maj_titre(trace, cle, etat=None, lu=False)
            return "Lecture supprimée"
        return "Lecture supprimée"

    def _a_suppr_titre(self, trace, d):
        """Retire un livre de ton profil : ses lectures, sa note, son coup de cœur, sa pile à lire."""
        cle = d["cle"]
        for k, v in list(self.doc["journal"].items()):
            if v.get("cle") == cle and not v.get("x"):
                self._supprimer(trace, "journal", k)
        self._supprimer(trace, "titres", cle)
        self._supprimer(trace, "pal", cle)
        return "Livre retiré de ton profil"

    def _a_pal(self, trace, d):
        cle = d["cle"]
        if d.get("val", True):
            ancien = self.doc["pal"].get(cle) or {}
            if ancien and not ancien.get("x"):
                return ""
            self._poser(trace, "pal", cle, {"ajout": time.strftime("%Y-%m-%d"), **_details_pal(d)})
            return "Ajouté à ta pile à lire"
        self._supprimer(trace, "pal", cle)
        return "Retiré de ta pile à lire"

    def _a_pal_details(self, trace, d):
        p = self.doc["pal"].get(d["cle"])
        if not p or p.get("x"):
            return ""
        self._poser(trace, "pal", d["cle"], dict({k: v for k, v in p.items() if k != "maj"}, **_details_pal(d)))
        return "Pile à lire modifiée"

    def _a_liste(self, trace, d):
        l = dict(d.get("liste") or {})
        lid = l.get("id") or ("l" + uuid.uuid4().hex[:10])
        ancien = self.doc["listes"].get(lid) or {}
        e = {"nom": l.get("nom", ancien.get("nom", "Nouvelle liste"))[:120],
             "description": l.get("description", ancien.get("description", ""))[:2000],
             "classee": bool(l.get("classee", ancien.get("classee", False))),
             "privee": bool(l.get("privee", ancien.get("privee", False))),
             "items": list(dict.fromkeys(l.get("items", ancien.get("items", [])))),
             "cree": ancien.get("cree") or time.strftime("%Y-%m-%d"),
             "epinglee": bool(l.get("epinglee", ancien.get("epinglee", False)))}
        self._poser(trace, "listes", lid, e)
        return "Liste « " + e["nom"] + " »"

    def _a_liste_item(self, trace, d):
        lid, cle = d["id"], d["cle"]
        l = self.doc["listes"].get(lid)
        if not l or l.get("x"):
            raise ValueError("Liste introuvable.")
        items = [i for i in l.get("items", []) if i != cle]
        if d.get("val", True):
            items.append(cle)
        self._poser(trace, "listes", lid, dict(l, items=items))
        return "Liste « " + l.get("nom", "") + " »"

    def _a_suppr_liste(self, trace, d):
        self._supprimer(trace, "listes", d["id"])
        return "Liste supprimée"

    def _a_classement(self, trace, d):
        self._poser(trace, "classements", str(d["pid"]), {"items": list(dict.fromkeys(d.get("items") or []))})
        return "Classement"

    def _a_favori(self, trace, d):
        """Un auteur ou une autrice favori(te) (★ à ★★★) ou « à suivre » (0)."""
        p = d.get("auteur") or {}
        aid = str(p.get("id") or d.get("id"))
        if d.get("val", True):
            ancien = self.doc["favoris"].get(aid) or {}
            try:
                niveau = max(0, min(3, int(d.get("niveau", ancien.get("niveau", 3)))))
            except (TypeError, ValueError):
                niveau = 3
            self._poser(trace, "favoris", aid, {"nom": p.get("nom", "") or ancien.get("nom", ""), "photo": p.get("photo") or ancien.get("photo"),
                                                "niveau": niveau, "ajout": ancien.get("ajout") or time.strftime("%Y-%m-%d")})
            return "Auteur favori"
        self._supprimer(trace, "favoris", aid)
        return "Auteur retiré des favoris"

    def _a_profil(self, trace, d):
        champs = {k: v for k, v in (d.get("champs") or {}).items() if k in CHAMPS_PROFIL}
        ancien = copy.deepcopy(self.doc["profil"])
        trace.append(("profil", "", ancien))
        p = dict(ancien, **champs)
        if "reglages" in champs:
            p["reglages"] = dict(ancien.get("reglages") or {}, **(champs["reglages"] or {}))
        p["maj"] = max(maintenant(), ancien.get("maj", 0) + 0.001)
        self.doc["profil"] = p
        return "Profil"

    def _a_objectif(self, trace, d):
        """Ton défi de lecture de l'année : nombre de livres, ou de pages, ou minutes par jour."""
        an = str(int(d.get("annee") or time.strftime("%Y")))
        if d.get("suppr"):
            self._supprimer(trace, "objectifs", an)
            return "Objectif retiré"
        self._poser(trace, "objectifs", an, {"livres": int(d.get("livres") or 0), "pages": int(d.get("pages") or 0),
                                             "minutes": int(d.get("minutes") or 0)})
        return f"Objectif {an}"

    def _a_nettoyer(self, trace, d):
        """Retire tout ce qui n'est pas un livre (films, séries…) : effacé aussi sur tes autres appareils."""
        for s in ("titres", "pal"):
            for k in [k for k, v in self.doc[s].items() if not est_livre(k) and not v.get("x")]:
                self._supprimer(trace, s, k)
        for k, v in list(self.doc["journal"].items()):
            if not v.get("x") and not est_livre(v.get("cle")):
                self._supprimer(trace, "journal", k)
        for k, v in list(self.doc["listes"].items()):
            if not v.get("x") and any(not est_livre(i) for i in v.get("items") or []):
                self._poser(trace, "listes", k, dict({c: x for c, x in v.items() if c != "maj"}, items=[i for i in v["items"] if est_livre(i)]))
        return "Films et séries retirés"

    def intrus(self):
        """Combien d'entrées ne sont pas des livres."""
        if not self.doc:
            return 0
        n = sum(1 for s in ("titres", "pal") for k, v in self.doc[s].items() if not est_livre(k) and not v.get("x"))
        return n + sum(1 for v in self.doc["journal"].values() if not v.get("x") and not est_livre(v.get("cle")))

    def _a_seance(self, trace, d):
        """Une séance de lecture chronométrée : début, durée, pages lues. La page atteinte devient ta progression."""
        sid = str(d.get("id") or ("s" + uuid.uuid4().hex[:10]))
        cle = d["cle"]
        if d.get("suppr"):
            self._supprimer(trace, "seances", sid)
            return "Séance retirée"
        debut = float(d.get("debut") or time.time())
        minutes = max(0.0, min(24 * 60.0, float(d.get("minutes") or 0)))
        p0, p1 = int(d.get("page_debut") or 0), int(d.get("page_fin") or 0)
        self._poser(trace, "seances", sid, {"cle": cle, "debut": round(debut), "jour": time.strftime("%Y-%m-%d", time.localtime(debut)),
                                            "heure": time.localtime(debut).tm_hour, "minutes": round(minutes, 1), "page_debut": p0, "page_fin": p1})
        t = self.titre(cle)
        if p1 and p1 != t.get("page") and t.get("etat") in (None, "", "en_cours"):
            self._maj_titre(trace, cle, page=p1, etat="en_cours", debut=t.get("debut") or time.strftime("%Y-%m-%d", time.localtime(debut)))
        return f"Séance de {round(minutes)} min"

    def _a_import(self, trace, d):
        """Ajoute en bloc des entrées importées (Goodreads, Babelio…) sans écraser plus récent."""
        for s, entrees in (livres_seulement(d.get("sections") or {})).items():
            if s not in SECTIONS:
                continue
            for k, e in entrees.items():
                ancien = self.doc[s].get(k)
                if ancien and not ancien.get("x"):
                    if s == "titres":
                        fusion = dict(e, **{c: v for c, v in ancien.items() if v not in (None, [], "", False)})
                        if fusion != {c: v for c, v in ancien.items() if c != "maj"}:
                            self._poser(trace, s, k, {c: v for c, v in fusion.items() if c != "maj"})
                    elif s == "listes":
                        items = list(dict.fromkeys(ancien.get("items", []) + e.get("items", [])))
                        self._poser(trace, s, k, dict({c: v for c, v in ancien.items() if c != "maj"}, items=items))
                    continue
                self._poser(trace, s, k, e)
        return d.get("libelle") or "Import"


def _note(n):
    if n in (None, "", 0):
        return None
    n = float(n)
    n = max(0.5, min(10.0, round(n * 2) / 2))
    return int(n) if n == int(n) else n

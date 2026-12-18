"""Le serveur de Muad'Dib : la page (web/), et une petite API JSON pour elle (/api/…)."""
import base64
import csv
import gzip
import hashlib
import io
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler

import cercle
import compte
import config
import livres
import prediction
import prix
from reseau import ErreurHTTP, HorsLigne, requete
from stockage import Stock, SECTIONS, lire_json, ecrire_json, slug
from synchro import Synchro

# les sujets Open Library qui correspondent aux grandes familles (pour Découvrir › Explorer)
SUJETS_OL = {"sf": "science_fiction", "fantasy": "fantasy", "policier": "mystery_and_detective_stories", "thriller": "thrillers",
             "horreur": "horror", "romance": "romance", "classique": "classic_literature", "litterature": "literary_fiction",
             "historique": "historical_fiction", "aventure": "adventure", "humour": "humor", "poesie": "poetry", "theatre": "drama",
             "bd": "graphic_novels", "jeunesse": "young_adult_fiction", "philosophie": "philosophy", "histoire": "history",
             "biographie": "biography", "essai": "essays", "sciences": "science", "developpement": "self-help",
             "nouvelles": "short_stories", "guerre": "war"}
CHAMPS_BASE = ("t", "tfr", "st", "au", "aid", "a", "cv", "cvfr", "gbimg", "pg", "pgfr", "g", "np", "npn", "diff", "lec", "envie", "nn", "nm")


def _vivants(d):
    return {k: v for k, v in (d or {}).items() if isinstance(v, dict) and not v.get("x")}


def _gzip_memo(corps, _memo={}):
    h = hashlib.sha1(corps).digest()
    if h in _memo:
        return _memo[h]
    z = gzip.compress(corps, compresslevel=4)
    if len(corps) > 100_000:
        _memo.clear()
        _memo[h] = z
    return z


DOSSIER_COUV = os.path.join(config.CACHE, "couvertures")
_couv_compte = [0]


def ouvrir_musique(uri):
    """Ouvre un lien Spotify dans l'application de l'ordinateur (sinon dans le navigateur)."""
    if not re.fullmatch(r"spotify:(playlist|album|artist|show|track|episode):[A-Za-z0-9]{10,40}", uri or ""):
        raise ValueError("Ce lien Spotify n'est pas reconnu.")
    if App.est_android():
        return "android"
    if os.environ.get("MUADDIB_SANS_NAVIGATEUR"):          # tests : rien ne s'ouvre
        return "spotify"
    web = "https://open.spotify.com/" + uri[8:].replace(":", "/")
    try:
        if sys.platform.startswith("win"):
            os.startfile(uri)  # noqa: S606 - l'application Spotify reçoit le lien
        elif sys.platform == "darwin":
            subprocess.Popen(["open", uri])
        elif shutil.which("spotify") or shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(web)
        return "spotify"
    except OSError:
        webbrowser.open(web)
        return "web"


def couverture(cv, taille):
    """Une couverture Open Library, gardée sur l'appareil (elle s'affiche ensuite hors ligne et tout de suite)."""
    f = os.path.join(DOSSIER_COUV, taille, f"{cv}.jpg")
    try:
        with open(f, "rb") as x:
            return x.read()
    except OSError:
        pass
    if os.path.exists(f + ".absente") and time.time() - os.path.getmtime(f + ".absente") < 7 * 86400:
        return None
    try:
        octets = requete(f"{config.COUVERTURES}/b/id/{cv}-{taille}.jpg", params={"default": "false"}, brut=True, delai=20)
    except ErreurHTTP:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f + ".absente", "w").close()
        return None
    except HorsLigne:
        return None
    if len(octets) < 200:
        return None
    os.makedirs(os.path.dirname(f), exist_ok=True)
    tmp = f"{f}.{threading.get_ident()}.tmp"
    with open(tmp, "wb") as x:
        x.write(octets)
    os.replace(tmp, f)
    _couv_compte[0] += 1
    if _couv_compte[0] % 200 == 0:                  # on garde les 4 000 plus récentes
        tous = []
        for r, _, fs in os.walk(DOSSIER_COUV):
            tous += [os.path.join(r, n) for n in fs if n.endswith(".jpg")]
        if len(tous) > 4000:
            tous.sort(key=os.path.getmtime)
            for n in tous[:len(tous) - 4000]:
                try:
                    os.remove(n)
                except OSError:
                    pass
    return octets


class Notifications:
    """Les notifications (le téléphone les montre comme des notifications Android) : nouvelles lectures des amis…"""

    def __init__(self):
        self.l = []

    def ajouter(self, titre, texte, lien=""):
        self.l.append({"titre": titre, "texte": texte, "lien": lien, "date": time.time()})
        del self.l[:-50]

    def nouvelles(self, depuis):
        return [n for n in self.l if n["date"] > depuis]


class App:
    def __init__(self):
        os.makedirs(config.DONNEES, exist_ok=True)
        self.stock = Stock()
        self.synchro = Synchro(self.stock)
        self.notifs = Notifications()
        self.port = config.PORT
        self._verrou_modele = threading.Lock()
        self._modele = (None, None)
        self._decouvrir_en_cours = set()
        self.taches = {}
        livres.poser_cle_hardcover(self.stock.appareil.get("hardcover") or "")

    def demarrer(self):
        if self.stock.doc and self.stock.intrus():          # des films de Silencio arrivés par erreur : on les retire
            try:
                self.stock.action("nettoyer", {"silencieux": True})
            except Exception:  # noqa: BLE001
                pass
        self.synchro.demarrer()
        threading.Thread(target=self._entretien, daemon=True).start()

    def _entretien(self):
        time.sleep(1.5)
        tour = 0
        while True:
            try:
                self.assurer_fiches()
            except Exception:  # noqa: BLE001
                pass
            # le mode hors ligne : une fois par jour, tout ce qui manque pour lire tes livres sans réseau
            if tour % 30 == 2 and self.reglage_hors_ligne() and time.time() - self.stock.appareil.get("hors_ligne_t", 0) > 20 * 3600:
                try:
                    self.preparer_hors_ligne("auto")
                except Exception:  # noqa: BLE001
                    pass
            tour += 1
            time.sleep(60)

    def reglage_hors_ligne(self):
        regl = ((self.stock.doc or {}).get("profil") or {}).get("reglages") or {}
        return regl.get("hors_ligne", True) is not False

    def cles_hors_ligne(self):
        """Tes livres d'abord : en cours, pile à lire, listes, puis tout ce que tu as lu."""
        doc = self.stock.doc or {}
        titres = _vivants(doc.get("titres"))
        cours = [c for c, t in titres.items() if t.get("etat") == "en_cours"]
        pal = sorted(_vivants(doc.get("pal")), key=lambda c: -(_vivants(doc.get("pal"))[c].get("t") or 0))
        listes = [c for l in _vivants(doc.get("listes")).values() for c in (l.get("items") or [])]
        vus, ordre = set(), []
        for c in cours + pal + listes + sorted(titres) + self.cles_utiles(amis=False):
            if c and c.startswith("b:") and c not in vus:
                vus.add(c)
                ordre.append(c)
        return ordre

    def preparer_hors_ligne(self, tid="hors_ligne"):
        """Garde sur l'appareil les fiches, couvertures, auteurs et palmarès de tes livres."""
        if (self.taches.get("hors_ligne") or {}).get("fini") is False:
            return "hors_ligne"
        cles = self.cles_hors_ligne()
        t = self.taches["hors_ligne"] = {"fait": 0, "total": len(cles), "fini": False, "erreur": "", "couv": 0}
        prioritaires = set(cles[:300])
        try:
            for c in cles:
                try:
                    m = livres.fiche(c)
                    for taille in ("M", "L") if c in prioritaires else ("M",):
                        for cv in {m.get("cvfr"), m.get("cv")} - {None}:
                            if couverture(str(cv), taille):
                                t["couv"] += 1
                    for aid in (m.get("aid") or [])[:1]:
                        livres.auteur_court(aid)
                    if c in prioritaires:
                        self.prix_livre(c)
                except HorsLigne:
                    t["erreur"] = "Pas de connexion : je reprendrai plus tard."
                    break
                except Exception:  # noqa: BLE001
                    pass
                t["fait"] += 1
            else:
                self.stock.appareil["hors_ligne_t"] = time.time()
                self.stock.appareil["hors_ligne_n"] = len(cles)
                try:
                    self.stock.sauver_appareil()
                except Exception:  # noqa: BLE001
                    pass
        finally:
            t["fini"] = True
            self.stock.version += 1
        return "hors_ligne"

    @staticmethod
    def est_android():
        return bool(os.environ.get("ANDROID_ROOT") or os.environ.get("ANDROID_DATA"))

    # ---- les livres dont on garde la fiche (tes livres, ta PAL, tes listes, ceux de tes amis)
    def cles_utiles(self, amis=True):
        doc = self.stock.doc or {}
        cles = set(_vivants(doc.get("titres"))) | set(_vivants(doc.get("pal")))
        cles |= {e.get("cle") for e in _vivants(doc.get("journal")).values() if e.get("cle")}
        for l in _vivants(doc.get("listes")).values():
            cles |= set(l.get("items") or [])
        if amis:
            for d in cercle.mes_amis(self).values():
                cles |= set(_vivants(d.get("titres"))) | set(_vivants(d.get("pal")))
        return sorted(c for c in cles if c and c.startswith("b:"))

    def assurer_fiches(self, cles=None, limite=40):
        """Récupère en arrière-plan les fiches complètes qui manquent (quelques-unes à chaque passage)."""
        n = 0
        for c in cles or self.cles_utiles():
            d = lire_json(livres._f_meta(c))
            if d and d.get("complet"):
                continue
            try:
                livres.fiche(c)
            except (HorsLigne, ErreurHTTP):
                return n
            except Exception:  # noqa: BLE001
                continue
            n += 1
            if n >= limite:
                break
        if n:
            self.stock.version += 1
        return n

    def meta(self, cle):
        return livres.meta(cle)

    def base_json(self, si=None):
        cles = self.cles_utiles()
        mt = []
        for c in cles:
            try:
                mt.append(str(int(os.path.getmtime(livres._f_meta(c)))))
            except OSError:
                mt.append("0")
        sig = hashlib.sha1(("|".join(cles) + "#" + ",".join(mt)).encode()).hexdigest()[:16]
        if si and si == sig:
            return {"inchange": True, "sig": sig}
        livres_ = {}
        for c in cles:
            m = livres.meta(c)
            if m:
                livres_[c] = {k: m[k] for k in CHAMPS_BASE if m.get(k) not in (None, "", [])}
                livres_[c]["sj"] = prediction.sujets_utiles(m)[:8]
        return {"sig": sig, "livres": livres_, "genres": {k: lib for k, lib, _ in config.GENRES}}

    # ---- état
    @staticmethod
    def _sans_photo(pid, doc):
        p = (doc or {}).get("profil") or {}
        ph = p.get("photo_perso")
        if not (isinstance(ph, str) and ph.startswith("data:")):
            return doc
        v = hashlib.sha1(ph.encode()).hexdigest()[:10]
        return dict(doc, profil=dict(p, photo_perso=f"/api/photo/{pid}?v={v}"))

    def photo(self, pid):
        doc = self.stock.doc if pid == self.stock.pid else self.stock.amis.get(pid)
        ph = (((doc or {}).get("profil") or {}).get("photo_perso") or "")
        m = re.match(r"data:(image/[\w.+-]+);base64,(.+)$", ph, re.S)
        return (m.group(1), base64.b64decode(m.group(2))) if m else None

    def _sig_amis(self, amis):
        return hashlib.sha1("|".join(f"{p}:{len(d.get('titres') or {})}:{len(d.get('journal') or {})}:{(d.get('profil') or {}).get('maj', '')}:"
                                     f"{max([v.get('maj', 0) for v in (d.get('titres') or {}).values()] or [0])}"
                                     for p, d in sorted(amis.items())).encode()).hexdigest()[:12]

    def etat(self, amis_sig=None):
        app = self.stock.appareil
        g = self.synchro.reglages
        amis = cercle.mes_amis(self)
        sig = self._sig_amis(amis)
        return {
            "version": self.stock.version, "app": config.VERSION, "relancer": config.version_disque() != config.VERSION,
            "profil": self._sans_photo(self.stock.pid, self.stock.doc) if self.stock.doc else None,
            **({"amis_inchanges": True} if amis_sig and amis_sig == sig else {"amis": {p: self._sans_photo(p, d) for p, d in amis.items()}}),
            "amis_sig": sig,
            "cercle": [dict(x, photo=f"/api/photo/{x['pid']}?v={hashlib.sha1(x['photo'].encode()).hexdigest()[:10]}")
                       if str(x.get("photo", "")).startswith("data:") else x for x in cercle.cercle(self)],
            "appareil": {"profil": self.stock.pid, "github": {"depot": g.get("depot", ""), "branche": g.get("branche"), "jeton": bool(g.get("jeton"))},
                         "hardcover": bool(app.get("hardcover"))},
            "sync": dict(self.synchro.etat, active=self.synchro.active),
            "historique": self.stock.journal_recent(),
            "compte": {"id": self.stock.pid, "connecte": compte.connecte(self.stock), "depuis": (app.get("compte") or {}).get("depuis"),
                       "depot": bool(self.synchro.reglages.get("depot"))},
        }

    # ---- modifications
    def action(self, corps):
        if corps.get("type") != "nettoyer" and self.stock.intrus():
            self.stock.action("nettoyer", {"silencieux": True})
        res = self.stock.action(corps.get("type"), corps.get("d") or {})
        cle = (corps.get("d") or {}).get("cle")
        if cle and cle.startswith("b:"):
            threading.Thread(target=self.assurer_fiches, args=([cle],), daemon=True).start()
        self.synchro.demander(3)
        res["version"] = self.stock.version
        return res

    def choisir_profil(self, corps):
        pid = slug(corps.get("id") or corps.get("nom") or "")
        if not pid:
            raise ValueError("Choisis un nom de profil.")
        doc = self.stock.amis.get(pid)
        local = lire_json(os.path.join(config.DONNEES, "profils", f"{pid}.json")) or {}
        if ((doc or {}).get("profil") or {}).get("compte") or (local.get("profil") or {}).get("compte"):
            raise ValueError("Ce profil est protégé par un compte : connecte-toi avec son mot de passe.")
        self.stock.choisir_profil(pid, corps.get("nom"), doc=doc)
        self.stock.appareil["sync"] = {}
        self.stock.sauver_appareil()
        self.synchro.demander(1)
        return self.etat()

    def profils_disponibles(self):
        locaux = []
        d = os.path.join(config.DONNEES, "profils")
        if os.path.isdir(d):
            for f in os.listdir(d):
                if f.endswith(".json"):
                    doc = lire_json(os.path.join(d, f)) or {}
                    if not (doc.get("profil") or {}).get("compte"):
                        locaux.append({"id": f[:-5], "nom": (doc.get("profil") or {}).get("nom", f[:-5]), "nb": len(_vivants(doc.get("titres")))})
        return {"locaux": locaux}

    def reglages(self, corps):
        app = self.stock.appareil
        if "github" in corps:
            g = dict(app.get("github") or {})
            for k in ("depot", "branche", "jeton", "phrase"):
                v = (corps["github"] or {}).get(k)
                if v is None:
                    continue
                v = v.strip()
                if k == "depot":
                    v = re.sub(r"^https?://github\.com/", "", v).strip("/").removesuffix(".git")
                    if "silencio" in v.lower():
                        raise ValueError("Ce dépôt est celui de Silencio. Pour Muad'Dib, mets le dépôt MuadDib (par exemple Laloyl-gif/MuadDib).")
                if k in ("jeton", "phrase") and v == "••••":
                    continue
                g[k] = v
            if g.get("depot") != (app.get("github") or {}).get("depot") or g.get("branche") != (app.get("github") or {}).get("branche"):
                app["sync"] = {}
                self.synchro._branche_ok = False
            app["github"] = g
        if "hardcover" in corps:
            v = (corps["hardcover"] or "").strip()
            if v != "••••":
                app["hardcover"] = v
                livres.poser_cle_hardcover(v)
        if compte.connecte(self.stock):
            g = app.get("github") or {}
            compte.poser_secrets(self.stock, {"jeton_github": g.get("jeton", ""), "hardcover_cle": app.get("hardcover", "")})
        self.stock.sauver_appareil()
        self.synchro.demander(1)
        return self.etat()

    def creer_raccourci(self):
        """Windows : le raccourci « Muad'Dib » sur le bureau et dans le menu Démarrer."""
        if os.name != "nt":
            raise ValueError("Le raccourci ne se crée que sur Windows (sur Linux ou Mac : installer.sh).")
        import subprocess
        script = os.path.join(config.RACINE, "outils", "raccourci.ps1")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script],
                           capture_output=True, text=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        texte = (r.stdout + r.stderr).strip()
        if r.returncode != 0:
            raise ValueError("Raccourci impossible : " + texte[-300:])
        return {"ok": True, "message": texte}

    def _apres_compte(self):
        livres.poser_cle_hardcover(self.stock.appareil.get("hardcover") or "")
        threading.Thread(target=self.assurer_fiches, daemon=True).start()

    # ---- fiches
    def amis_sur(self, cle):
        res = []
        for pid, d in cercle.mes_amis(self).items():
            t = _vivants(d.get("titres")).get(cle)
            lectures = [e for e in _vivants(d.get("journal")).values() if e.get("cle") == cle]
            pal = cle in _vivants(d.get("pal"))
            if not t and not lectures and not pal:
                continue
            p = d.get("profil") or {}
            res.append({"pid": pid, "nom": p.get("nom") or pid, "note": (t or {}).get("note"), "coeur": bool((t or {}).get("coeur")),
                        "etat": (t or {}).get("etat"), "page": (t or {}).get("page"), "pal": pal, "difficulte": (t or {}).get("difficulte"),
                        "critiques": [{"texte": e["critique"], "date": e.get("date")} for e in lectures if e.get("critique") and not e.get("critique_privee")]})
        return res

    def livre(self, cle, frais=False):
        m = livres.fiche(cle, frais=frais)
        doc = self.stock.doc or {}
        moi = _vivants(doc.get("titres")).get(cle) or {}
        amis = self.amis_sur(cle)
        notes_diff = [x for x in [moi.get("difficulte")] + [a["difficulte"] for a in amis] if x]
        diff = livres.difficulte(m, notes_diff)
        vitesse = self.vitesse()
        pages = moi.get("pages") or m.get("pgfr") or m.get("pg")
        seances = sorted([dict(x, id=k) for k, x in _vivants(doc.get("seances")).items() if x.get("cle") == cle], key=lambda x: x.get("debut", 0))
        return {"m": m, "amis": amis, "diff": dict(diff, niveau=livres.niveau(diff["v"])), "vitesse": vitesse, "seances": seances,
                "minutes": livres.temps_lecture(pages, vitesse["v"], diff["v"]), "pages": pages,
                "lectures": sorted([dict(e, id=k) for k, e in _vivants(doc.get("journal")).items() if e.get("cle") == cle],
                                   key=lambda e: e.get("date") or "")}

    def vitesse(self):
        """Ta vitesse de lecture (pages par heure) : réglée à la main, sinon mesurée sur les lectures où tu as noté les heures."""
        doc = self.stock.doc or {}
        regl = (doc.get("profil") or {}).get("reglages") or {}
        if regl.get("vitesse"):
            return {"v": float(regl["vitesse"]), "source": "reglage"}
        # les séances chronométrées d'abord : le temps réel et les pages réellement lues
        pages_s = minutes_s = 0
        nb_s = 0
        for x in _vivants(doc.get("seances")).values():
            dp = (x.get("page_fin") or 0) - (x.get("page_debut") or 0)
            if dp > 0 and (x.get("minutes") or 0) >= 3:
                pages_s += dp
                minutes_s += x["minutes"]
                nb_s += 1
        if nb_s >= 3 and minutes_s >= 30:
            return {"v": round(pages_s / (minutes_s / 60), 1), "source": "seances", "n": nb_s}
        mesures = []
        for e in _vivants(doc.get("journal")).values():
            if e.get("heures") and not e.get("abandon"):
                pg = e.get("pages") or (livres.meta(e.get("cle") or "") or {}).get("pgfr") or (livres.meta(e.get("cle") or "") or {}).get("pg")
                if pg:
                    mesures.append(pg / float(e["heures"]))
        if len(mesures) >= 2:
            mesures.sort()
            return {"v": round(mesures[len(mesures) // 2], 1), "source": "mesure", "n": len(mesures)}
        return {"v": float(config.VITESSE_DEFAUT), "source": "defaut"}

    def auteur(self, aid):
        a = livres.auteur_court(aid)
        l = livres.par_auteur(aid)
        return {"a": a, "livres": l, "preds": self.preds([m["k"] for m in l], {m["k"]: m for m in l})}

    def prix_livre(self, cle):
        try:
            return prix.prix_oeuvre(cle)
        except (HorsLigne, ErreurHTTP):
            return []

    # ---- note prédite
    def _sig_modele(self):
        doc = self.stock.doc or {}
        h = hashlib.sha1()
        for c, t in sorted(_vivants(doc.get("titres")).items()):
            if t.get("note") is not None:
                h.update(f"{c}:{t['note']}:{'1' if livres.meta(c) else '0'};".encode())
        regl = (doc.get("profil") or {}).get("reglages") or {}
        h.update(json.dumps([regl.get("priorites_pred"), regl.get("envies"), regl.get("contraste_pred")], sort_keys=True).encode())
        h.update(self._sig_amis(cercle.mes_amis(self)).encode())
        return h.hexdigest()[:16]

    def modele(self):
        sig = self._sig_modele()
        with self._verrou_modele:
            if self._modele[0] == sig:
                return self._modele[1]
            doc = self.stock.doc or {}
            titres = _vivants(doc.get("titres"))
            notes = {c: t["note"] for c, t in titres.items() if t.get("note") is not None}
            metas = {c: m for c in notes for m in [livres.meta(c)] if m}
            amis, metas_ext = {}, {}
            for pid, d in cercle.mes_amis(self).items():
                nts = {c: t["note"] for c, t in _vivants(d.get("titres")).items() if t.get("note") is not None}
                if nts:
                    amis["s:" + pid] = {"nom": (d.get("profil") or {}).get("nom") or pid, "notes": nts}
                    for c in nts:
                        if c not in metas and c not in metas_ext:
                            m = livres.meta(c)
                            if m:
                                metas_ext[c] = m
            regl = (doc.get("profil") or {}).get("reglages") or {}
            mo = prediction.Modele(notes, metas, amis=amis, metas_ext=metas_ext, priorites=regl.get("priorites_pred") or {},
                                   envies=regl.get("envies") or [], contraste=regl.get("contraste_pred"))
            self._modele = (sig, mo)
            return mo

    def prediction(self, cle):
        m = livres.meta(cle)
        if not m:
            try:
                m = livres.fiche(cle)
            except (HorsLigne, ErreurHTTP):
                return {"indispo": True}
        mo = self.modele()
        d = mo.predire(m, cle=cle, detail=True)
        t = _vivants((self.stock.doc or {}).get("titres")).get(cle) or {}
        if cle in mo.loo and t.get("note") is not None:
            d["avant"] = mo.loo[cle]
        noms = dict(zip(m.get("aid") or [], m.get("au") or []))
        for x in d.get("pourquoi") or []:
            if x.get("famille") == "auteur":
                for tr in x.get("traits") or []:
                    tr["nom"] = noms.get(tr["id"]) or ""
        return d

    def preds(self, cles, metas=None):
        mo = self.modele()
        res = {}
        for c in cles:
            m = (metas or {}).get(c) or livres.meta(c)
            if m:
                res[c] = mo.predire(m, cle=c)
        return res

    # ---- Découvrir
    def _f_decouvrir(self):
        return os.path.join(config.CACHE, f"decouvrir_{self.stock.pid or 'local'}.json")

    def decouvrir(self, forcer=False):
        """Des suggestions rangées par ta note prédite (calculées en arrière-plan, gardées 12 heures)."""
        d = lire_json(self._f_decouvrir()) or {}
        vieux = time.time() - d.get("t", 0) > 12 * 3600
        if (forcer or vieux or not d.get("sections")) and self.stock.pid not in self._decouvrir_en_cours:
            self._decouvrir_en_cours.add(self.stock.pid)
            threading.Thread(target=self._calculer_decouvrir, daemon=True).start()
        if d.get("sections"):
            mo = self.modele()                          # les notes prédites suivent tes dernières notes
            for s in d["sections"]:
                for x in s["livres"]:
                    m = d["metas"].get(x["k"])
                    if m:
                        x["pred"] = mo.predire(m, cle=x["k"])
        return {"sections": d.get("sections") or [], "metas": d.get("metas") or {}, "t": d.get("t"),
                "en_cours": self.stock.pid in self._decouvrir_en_cours}

    def _candidats(self):
        doc = self.stock.doc or {}
        titres = _vivants(doc.get("titres"))
        notes = {c: t["note"] for c, t in titres.items() if t.get("note") is not None}
        cand, origine = {}, {}

        def ajouter(ms, pourquoi):
            for m in ms:
                if m["k"] not in cand:
                    cand[m["k"]] = m
                    origine[m["k"]] = pourquoi
        # auteurs favoris et auteurs de tes meilleures notes
        auteurs = list(_vivants(doc.get("favoris")))
        for c, n in sorted(notes.items(), key=lambda x: -x[1]):
            if n >= 8:
                auteurs += (livres.meta(c) or {}).get("aid") or []
        for aid in list(dict.fromkeys(auteurs))[:8]:
            try:
                ajouter(livres.par_auteur(aid, n=25), "auteur")
            except (HorsLigne, ErreurHTTP):
                pass
        # tes genres préférés (les mieux notés, puis les plus lus)
        par_g = {}
        for c, n in notes.items():
            for g in (livres.meta(c) or {}).get("g") or []:
                par_g.setdefault(g, []).append(n)
        genres = sorted(par_g, key=lambda g: -(sum(par_g[g]) / len(par_g[g]) + 0.15 * len(par_g[g])))[:4] or ["litterature", "sf", "policier"]
        for g in genres:
            s = SUJETS_OL.get(g)
            if s:
                for tri in ("rating", None):
                    try:
                        ajouter(livres.par_sujet(s, n=30, tri=tri), "genre")
                    except (HorsLigne, ErreurHTTP):
                        pass
        # les livres que tes amis ont aimés
        for pid, d in cercle.mes_amis(self).items():
            for c, t in _vivants(d.get("titres")).items():
                if (t.get("note") or 0) >= 7.5 or t.get("coeur"):
                    m = livres.meta(c)
                    if m:
                        ajouter([m], "amis")
        for per in ("weekly",):
            try:
                ajouter(livres.tendances(per), "tendance")
            except (HorsLigne, ErreurHTTP):
                pass
        for s in ("classic_literature", "short_stories"):
            try:
                ajouter(livres.par_sujet(s, n=30, tri="rating"), "classique" if s.startswith("classic") else "court")
            except (HorsLigne, ErreurHTTP):
                pass
        lus = {c for c, t in titres.items() if t.get("lu") or t.get("etat") in ("lu", "en_cours", "abandon") or t.get("note") is not None}
        return {k: m for k, m in cand.items() if k not in lus}, origine

    def _calculer_decouvrir(self):
        pid = self.stock.pid
        try:
            cand, origine = self._candidats()
            mo = self.modele()
            pal = set(_vivants((self.stock.doc or {}).get("pal")))
            notes = []
            for k, m in cand.items():
                notes.append((k, mo.predire(m, cle=k), m))
            notes.sort(key=lambda x: -x[1])

            def sect(cle, titre, sous, filtre, n=24):
                l = [{"k": k, "pred": p, "pal": k in pal} for k, p, m in notes if filtre(k, m)][:n]
                return {"cle": cle, "titre": titre, "sous": sous, "livres": l} if l else None
            lecteurs = lambda m: (m.get("lec") or 0) + (m.get("envie") or 0)  # noqa: E731
            diff = lambda m: livres.difficulte(m)["v"]  # noqa: E731
            secs = [
                sect("pourtoi", "Pour toi", "Les livres que tu devrais le plus aimer, d'après tes notes", lambda k, m: True),
                sect("reprendre", "Pour reprendre la lecture", "Courts, faciles à lire et très appréciés", lambda k, m: 0 < (m.get("pg") or 999) <= 260 and diff(m) <= 2.6 and (m.get("np") or 0) >= 7.0),
                sect("pepites", "Pépites", "Peu connus, mais adorés par ceux qui les ont lus", lambda k, m: (m.get("np") or 0) >= 7.6 and 0 < lecteurs(m) < 2500),
                sect("auteurs", "Tes auteurs", "D'autres livres des auteurs que tu aimes", lambda k, m: origine.get(k) == "auteur"),
                sect("amis", "Aimés par tes amis", "Notés 7,5 ou plus, ou coups de cœur", lambda k, m: origine.get(k) == "amis"),
                sect("classiques", "Classiques", "Les grands classiques les mieux notés, pour toi", lambda k, m: origine.get(k) == "classique" or (m.get("a") or 3000) < 1950),
                sect("tendances", "En ce moment", "Ce qui se lit cette semaine sur Open Library", lambda k, m: origine.get(k) == "tendance"),
            ]
            ecrire_json(self._f_decouvrir(), {"t": time.time(), "sections": [s for s in secs if s],
                                              "metas": {k: {c: m[c] for c in CHAMPS_BASE if m.get(c) not in (None, "", [])} for k, _, m in notes[:400]}})
        finally:
            self._decouvrir_en_cours.discard(pid)
            self.stock.version += 1

    def explorer(self, genre, tri):
        s = SUJETS_OL.get(genre) or genre
        l = livres.par_sujet(s, n=60, tri="rating" if tri == "note" else None)
        lus = set(_vivants((self.stock.doc or {}).get("titres")))
        p = self.preds([m["k"] for m in l], {m["k"]: m for m in l})
        return {"livres": [dict(m, pred=p.get(m["k"]), moi=m["k"] in lus) for m in l]}

    def recherche(self, q):
        l = livres.recherche(q)
        p = self.preds([m["k"] for m in l], {m["k"]: m for m in l})
        return {"livres": [dict(m, pred=p.get(m["k"])) for m in l]}

    # ---- import (Goodreads, StoryGraph, Babelio, tableur)
    def importer(self, octets, nom=""):
        tid = hashlib.sha1(octets[:2000] + str(time.time()).encode()).hexdigest()[:10]
        t = self.taches[tid] = {"fait": 0, "total": 0, "fini": False, "trouves": 0, "non_trouves": [], "erreur": ""}
        threading.Thread(target=self._importer, args=(tid, octets), daemon=True).start()
        return tid

    def _importer_sauvegarde(self, t, doc):
        """Une sauvegarde Muad'Dib (Réglages › Données › Exporter) : tout revient, réglages des notes prédites compris."""
        if not isinstance(doc, dict) or "titres" not in doc:
            raise ValueError("Ce fichier JSON n'est pas une sauvegarde de Muad'Dib.")
        secs = _sauvegarde_sections(doc)
        t["total"] = t["fait"] = t["trouves"] = len(secs["titres"]) + len(secs["pal"])
        self.stock.action("import", {"sections": secs, "libelle": "Sauvegarde restaurée"})
        regl = (doc.get("profil") or {}).get("reglages") or {}
        if regl:
            mien = ((self.stock.doc or {}).get("profil") or {}).get("reglages") or {}
            self.stock.action("profil", {"champs": {"reglages": {k: v for k, v in regl.items() if k not in mien}}, "silencieux": True})
        self.synchro.demander(2)
        threading.Thread(target=self.assurer_fiches, kwargs={"limite": 200}, daemon=True).start()

    def _importer(self, tid, octets):
        t = self.taches[tid]
        try:
            texte = octets.decode("utf-8-sig", errors="replace")
            if texte.lstrip().startswith("{"):
                return self._importer_sauvegarde(t, json.loads(texte))
            lignes = list(csv.DictReader(io.StringIO(texte), delimiter=";" if texte.count(";") > texte.count(",") else ","))
            t["total"] = len(lignes)
            sections = {"titres": {}, "journal": {}, "pal": {}}
            formats = {"papier": "papier", "broché": "papier", "relié": "papier", "paperback": "poche", "poche": "poche", "mass market paperback": "poche",
                       "numérique": "numerique", "numerique": "numerique", "liseuse": "numerique", "ebook": "numerique", "kindle edition": "numerique",
                       "digital": "numerique", "audio": "audio", "audiobook": "audio", "livre audio": "audio"}
            jour = lambda v: (v or "").replace("/", "-")[:10] if re.fullmatch(r"\d{4}([-/]\d{2}([-/]\d{2})?)?", (v or "").strip()[:10]) else ""  # noqa: E731
            for i, l in enumerate(lignes):
                t["fait"] = i + 1
                l = {(k or "").strip().lower(): (v or "").strip() for k, v in l.items()}
                titre = l.get("title") or l.get("titre") or ""
                auteur = l.get("author") or l.get("authors") or l.get("auteur") or ""
                cle = None
                ol = re.search(r"OL\d+W", l.get("open library") or l.get("cle") or l.get("clé") or "")
                if ol:                                   # une sauvegarde de Muad'Dib : la clé Open Library suffit
                    cle = "b:" + ol.group(0)
                isbn = re.sub(r"[^\dX]", "", l.get("isbn13") or l.get("isbn") or l.get("isbn/uid") or "")
                if not cle and len(isbn) in (10, 13):
                    try:
                        r = livres.recherche(isbn, n=1)
                        cle = r[0]["k"] if r else None
                    except (HorsLigne, ErreurHTTP):
                        cle = None
                cle = cle or (livres.resoudre(titre, auteur) if titre else None)
                if not cle:
                    t["non_trouves"].append(f"{titre} ({auteur})".strip())
                    continue
                t["trouves"] += 1
                note = None
                brut = (l.get("note /10") or l.get("note sur 10") or "").replace(",", ".")
                if brut:
                    try:
                        note = float(brut)
                    except ValueError:
                        note = None
                else:
                    brut = (l.get("my rating") or l.get("star rating") or l.get("note") or "").replace(",", ".")
                    try:
                        note = float(brut) * (2 if float(brut) <= 5 else 1) if brut else None
                    except ValueError:
                        note = None
                if note is not None and note <= 0:
                    note = None
                note = round(note * 2) / 2 if note else None
                etat = livres.sans_accents(l.get("exclusive shelf") or l.get("read status") or l.get("statut") or "lu")
                date = jour(l.get("date read") or l.get("last date read") or l.get("date de lecture"))
                debut = jour(l.get("date started") or l.get("date de début") or l.get("date de debut"))
                fmt = formats.get((l.get("format") or l.get("binding") or "").lower())
                coeur = livres.sans_accents(l.get("coup de cœur") or l.get("coup de coeur") or "") in ("oui", "1", "x", "true")
                page = int(l["page"]) if (l.get("page") or "").isdigit() else 0
                pages = int(l["pages"]) if (l.get("pages") or "").isdigit() else None
                avis = l.get("my review") or l.get("avis") or l.get("review") or ""
                if etat in ("to-read", "to read", "a lire", "pal"):
                    if cle not in sections["titres"]:
                        sections["pal"][cle] = {"ajout": jour(l.get("date added") or l.get("date d'ajout")) or time.strftime("%Y-%m-%d"), "note": ""}
                    continue
                sections["pal"].pop(cle, None)
                if etat in ("currently-reading", "currently reading", "en cours", "reading"):
                    sections["titres"][cle] = dict(sections["titres"].get(cle) or {}, etat="en_cours", page=page, debut=debut or time.strftime("%Y-%m-%d"))
                    continue
                if etat in ("abandonne", "abandon", "did-not-finish", "dnf"):
                    jid = "imp" + hashlib.sha1(f"{cle}abandon{date}".encode()).hexdigest()[:10]
                    sections["journal"][jid] = {"cle": cle, "date": date, "debut": debut or None, "abandon": True, "page": page, "note": note, "critique": avis[:4000]}
                    if cle not in sections["titres"]:
                        sections["titres"][cle] = {"etat": "abandon"}
                    continue
                titre_ = dict(sections["titres"].get(cle) or {}, lu=True, etat="lu")
                titre_.update({k: v for k, v in (("note", note), ("coeur", coeur or None), ("format", fmt)) if v})
                sections["titres"][cle] = titre_
                jid = "imp" + hashlib.sha1(f"{cle}{date}{i}".encode()).hexdigest()[:10]
                sections["journal"][jid] = {"cle": cle, "date": date, "approx": not date, "debut": debut or None,
                                            **({"note": note} if note else {}), **({"coeur": True} if coeur else {}), **({"format": fmt} if fmt else {}),
                                            **({"pages": pages} if pages else {}), **({"critique": avis[:4000]} if avis else {})}
            self.stock.action("import", {"sections": sections, "libelle": "Import"})
            self.synchro.demander(2)
            threading.Thread(target=self.assurer_fiches, kwargs={"limite": 200}, daemon=True).start()
        except Exception as e:  # noqa: BLE001
            t["erreur"] = str(e)[:300]
        finally:
            t["fini"] = True


def _sauvegarde_sections(doc):
    return {k: {c: v for c, v in (doc.get(k) or {}).items() if isinstance(v, dict) and not v.get("x")}
            for k in ("titres", "journal", "pal", "listes", "favoris", "objectifs", "classements")}


def fabriquer_handler(app):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _envoyer(self, code, corps, type_="application/json; charset=utf-8", entetes=None):
            if isinstance(corps, (dict, list)):
                corps = json.dumps(corps, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            elif isinstance(corps, str):
                corps = corps.encode("utf-8")
            gz = len(corps) > 24000 and "gzip" in (self.headers.get("Accept-Encoding") or "") and \
                type_.startswith(("application/json", "text/", "application/javascript"))
            if gz:
                corps = _gzip_memo(corps)
            self.send_response(code)
            self.send_header("Content-Type", type_)
            if gz:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(corps)))
            for k, v in (entetes or {}).items():
                self.send_header(k, v)
            if "Cache-Control" not in (entetes or {}):
                self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corps)

        def _fichier(self, chemin, cache="no-cache"):
            try:
                with open(chemin, "rb") as f:
                    corps = f.read()
            except OSError:
                return self._envoyer(404, {"erreur": "introuvable"})
            type_ = mimetypes.guess_type(chemin)[0] or "application/octet-stream"
            if type_.startswith("text/") or type_ in ("application/javascript", "application/json", "image/svg+xml"):
                type_ += "; charset=utf-8"
            self._envoyer(200, corps, type_, {"Cache-Control": cache})

        def _corps(self):
            if getattr(self, "_lu", None) is None:
                n = int(self.headers.get("Content-Length") or 0)
                self._lu = self.rfile.read(n) if n else b""
            return self._lu

        def _json(self):
            b = self._corps()
            return json.loads(b.decode("utf-8")) if b else {}

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            p = u.path
            try:
                if p.startswith("/api/"):
                    return self._api_get(p[5:], q)
                m = re.fullmatch(r"/couv/(\d+)-([SML])\.jpg", p)
                if m:
                    octets = couverture(m.group(1), m.group(2))
                    if not octets:
                        return self._envoyer(404, b"", "image/jpeg", {"Cache-Control": "public, max-age=86400"})
                    return self._envoyer(200, octets, "image/jpeg", {"Cache-Control": "public, max-age=31536000, immutable"})
                if p in ("/", "/index.html"):
                    return self._fichier(os.path.join(config.WEB, "index.html"))
                chemin = os.path.normpath(os.path.join(config.WEB, p.lstrip("/")))
                if chemin.startswith(config.WEB) and os.path.isfile(chemin):
                    return self._fichier(chemin, "public, max-age=3600" if "?v=" in self.path else "no-cache")
                return self._fichier(os.path.join(config.WEB, "index.html"))
            except HorsLigne:
                self._envoyer(503, {"erreur": "hors ligne", "hors_ligne": True})
            except ErreurHTTP as e:
                self._envoyer(502, {"erreur": str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except ValueError as e:
                self._envoyer(400, {"erreur": str(e)})

        def do_POST(self):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            self._lu = None                  # la connexion est réutilisée : chaque requête lit son propre contenu
            self._corps()
            try:
                if u.path.startswith("/api/"):
                    return self._api_post(u.path[5:], q)
                self._envoyer(404, {"erreur": "inconnu"})
            except ValueError as e:
                self._envoyer(400, {"erreur": str(e)})
            except HorsLigne:
                self._envoyer(503, {"erreur": "hors ligne", "hors_ligne": True})
            except ErreurHTTP as e:
                self._envoyer(502, {"erreur": str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _api_get(self, r, q):
            if r == "version":
                return self._envoyer(200, {"app": config.APP, "v": app.stock.version, "code": config.VERSION})
            if r == "etat":
                app.synchro.client_vu = time.time()
                return self._envoyer(200, app.etat(q.get("amis_sig")))
            m = re.fullmatch(r"photo/([\w.-]+)", r)
            if m:
                ph = app.photo(m.group(1))
                if not ph:
                    return self._envoyer(404, {"erreur": "pas de photo"})
                return self._envoyer(200, ph[1], ph[0], {"Cache-Control": "public, max-age=31536000, immutable"})
            if r == "base":
                return self._envoyer(200, app.base_json(q.get("si")))
            if r == "recherche":
                return self._envoyer(200, app.recherche(q.get("q", "")))
            m = re.fullmatch(r"livre/(b:OL\d+W)", r)
            if m:
                return self._envoyer(200, app.livre(m.group(1), frais=q.get("frais") == "1"))
            m = re.fullmatch(r"prix/(b:OL\d+W)", r)
            if m:
                return self._envoyer(200, {"r": app.prix_livre(m.group(1))})
            m = re.fullmatch(r"prediction/(b:OL\d+W)", r)
            if m:
                return self._envoyer(200, app.prediction(m.group(1)))
            if r == "predictions":
                cles = [c for c in (q.get("cles") or "").split(",") if re.fullmatch(r"b:OL\d+W", c)][:300]
                return self._envoyer(200, {"r": app.preds(cles)})
            if r == "modele":
                res = app.modele().resume()
                for g in res["gouts"]:
                    if g["famille"] == "auteur":
                        try:
                            g["nom"] = livres.auteur_court(g["id"])["nom"]
                        except (HorsLigne, ErreurHTTP, KeyError):
                            pass
                return self._envoyer(200, res)
            m = re.fullmatch(r"auteur/(OL\d+A)", r)
            if m:
                return self._envoyer(200, app.auteur(m.group(1)))
            if r == "decouvrir":
                return self._envoyer(200, app.decouvrir(q.get("forcer") == "1"))
            if r == "explorer":
                return self._envoyer(200, app.explorer(q.get("genre", "litterature"), q.get("tri", "")))
            if r == "palmares":
                return self._envoyer(200, prix.ceremonies())
            m = re.fullmatch(r"palmares/(\w+)", r)
            if m and m.group(1) in config.PRIX:
                p = prix.palmares(m.group(1))
                return self._envoyer(200, dict(p, preds=app.preds([x["cle"] for x in p["livres"] if x.get("cle")])))
            if r == "resoudre":
                return self._envoyer(200, {"cle": livres.resoudre(q.get("t", ""), q.get("a", ""))})
            if r == "vitesse":
                return self._envoyer(200, app.vitesse())
            if r == "hors_ligne":
                a = app.stock.appareil
                return self._envoyer(200, {"t": a.get("hors_ligne_t"), "n": a.get("hors_ligne_n"), "actif": app.reglage_hors_ligne(),
                                           "tache": app.taches.get("hors_ligne")})
            if r == "invitation":
                try:
                    return self._envoyer(200, cercle.invitation(app))
                except ValueError as e:
                    return self._envoyer(200, {"erreur": str(e)})
            if r == "profils":
                return self._envoyer(200, app.profils_disponibles())
            if r == "notifs/nouvelles":
                return self._envoyer(200, {"r": app.notifs.nouvelles(float(q.get("depuis") or 0)), "maintenant": time.time()})
            m = re.fullmatch(r"tache/(\w+)", r)
            if m:
                t = app.taches.get(m.group(1))
                return self._envoyer(200 if t else 404, dict(t, non_trouves=t.get("non_trouves", [])[:200]) if t else {})
            if r == "github/versions":
                return self._envoyer(200, {"r": app.synchro.versions()})
            if r == "export":
                doc = app.stock.doc or {}
                return self._envoyer(200, json.dumps(doc, ensure_ascii=False, indent=1), "application/json; charset=utf-8",
                                     {"Content-Disposition": "attachment; filename=muaddib.json"})
            return self._envoyer(404, {"erreur": "inconnu"})

        def _api_post(self, r, q):
            if r in ("invitation/lire", "invitation/rejoindre", "amis/demande", "amis/retirer", "compte/secours", "compte/code_secours"):
                c = self._json()
                try:
                    if r == "invitation/lire":
                        return self._envoyer(200, cercle.lire(app, c.get("code")))
                    if r == "invitation/rejoindre":
                        return self._envoyer(200, cercle.rejoindre(app, c))
                    if r == "amis/demande":
                        cercle.demander(app, c.get("pid"))
                    elif r == "amis/retirer":
                        cercle.retirer(app, c.get("pid"))
                    elif r == "compte/secours":
                        res = cercle.secours(app, c)
                        app._apres_compte()
                        return self._envoyer(200, res)
                    elif r == "compte/code_secours":
                        return self._envoyer(200, {"ok": True, "secours": cercle.poser_secours(app, c.get("mot_de_passe") or "")})
                    return self._envoyer(200, {"ok": True})
                except ValueError as e:
                    return self._envoyer(200, {"ok": False, "erreur": str(e)})
            if r == "action":
                return self._envoyer(200, app.action(self._json()))
            if r == "profil/choisir":
                return self._envoyer(200, app.choisir_profil(self._json()))
            if r == "reglages":
                return self._envoyer(200, app.reglages(self._json()))
            if r == "raccourci":
                return self._envoyer(200, app.creer_raccourci())
            if r == "hors_ligne":
                threading.Thread(target=app.preparer_hors_ligne, daemon=True).start()
                return self._envoyer(200, {"tache": "hors_ligne"})
            if r == "musique":                    # sur PC : ouvre la playlist dans l'application Spotify
                return self._envoyer(200, {"r": ouvrir_musique(self._json().get("uri", ""))})
            if r == "sync":
                app.synchro.demander(0)
                return self._envoyer(200, {"ok": True})
            if r == "compte/creer":
                g = app.synchro.reglages
                if not g.get("depot") or not g.get("jeton"):
                    raise ValueError("Avant de créer le compte : colle le dépôt et un jeton GitHub qui peut écrire dans ce dépôt (juste en dessous), puis « Enregistrer ».")
                pid = compte.creer(app, self._json())
                app._apres_compte()
                # le compte doit être en ligne pour qu'on puisse s'y connecter ailleurs : on l'envoie tout de suite
                try:
                    app.synchro.cycle()
                except Exception:  # noqa: BLE001
                    pass
                err = app.synchro.etat.get("erreur") or ""
                return self._envoyer(200, dict(app.etat(), identifiant=pid,
                                               avertissement=f"Compte créé sur cet appareil, mais pas encore envoyé sur GitHub : {err}" if err else ""))
            if r == "compte/connexion":
                compte.connexion(app, self._json())
                app._apres_compte()
                return self._envoyer(200, app.etat())
            if r == "compte/deconnexion":
                compte.deconnexion(app)
                return self._envoyer(200, app.etat())
            if r == "compte/mot_de_passe":
                compte.changer_mot_de_passe(app, self._json())
                return self._envoyer(200, {"ok": True})
            if r == "github/restaurer":
                app.synchro.restaurer(self._json()["sha"])
                return self._envoyer(200, app.etat())
            if r == "import":
                octets = self._corps()
                if not octets:
                    raise ValueError("Fichier vide.")
                return self._envoyer(200, {"tache": app.importer(octets)})
            return self._envoyer(404, {"erreur": "inconnu"})
    return H


__all__ = ["App", "fabriquer_handler", "SECTIONS"]

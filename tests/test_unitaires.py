"""Tests de Muad'Dib, sans Internet (faux Open Library, Google Books et Wikidata).   python tests/test_unitaires.py"""
import os
import shutil
import sys
import tempfile
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
sys.path.insert(0, ICI)
PORT = 8871
DOSS = tempfile.mkdtemp(prefix="muaddib_test_")
os.environ.update(MUADDIB_DONNEES=DOSS, MUADDIB_OPENLIBRARY=f"http://127.0.0.1:{PORT}/ol", MUADDIB_GOOGLE_BOOKS=f"http://127.0.0.1:{PORT}/gb",
                  MUADDIB_WIKIDATA=f"http://127.0.0.1:{PORT}/wd", MUADDIB_COUVERTURES=f"http://127.0.0.1:{PORT}/couv", MUADDIB_SANS_NTFY="1",
                  MUADDIB_GITHUB=f"http://127.0.0.1:{PORT}/gh")
import faux_services  # noqa: E402
faux_services.demarrer(PORT)
import livres  # noqa: E402
import prediction  # noqa: E402
import prix  # noqa: E402
import serveur  # noqa: E402
import stockage  # noqa: E402
from stockage import Stock, fusionner, separer  # noqa: E402

N = [0]


def verifier(cond, msg):
    N[0] += 1
    if not cond:
        raise AssertionError(msg)


# ---------------------------------------------------------------- sources
r = livres.recherche("dune herbert")
verifier([m["k"] for m in r] == ["b:OL1001W", "b:OL1002W", "b:OL1021W"], ("recherche", [m["k"] for m in r]))
verifier(r[0]["g"] == ["sf"] and r[0]["np"] and 8.0 < r[0]["np"] < 8.7, ("genres et note publique", r[0]))
m = livres.fiche("b:OL1001W")
verifier(m["tfr"] == "Dune" and m["pgfr"] == 617 and m["pg"] == 617 and m["isbnfr"] == "9782221001", ("édition française", m))
verifier(m["desc_fr"].startswith("Un résumé en français de Dune") and "<b>" not in m["desc_fr"], ("résumé français (Google Books)", m.get("desc_fr")))
verifier(m["au"] == ["Frank Herbert"] and m["aid"] == ["OL1A"] and m["lec"] == 9000, ("auteur et lecteurs", m))
verifier(m["nn"] == 1200 and m["gbn"] == 30 and m["npn"] == 1230, ("notes réunies", m))
m2 = livres.fiche("b:OL1003W")
verifier(m2["tfr"] == "Le Petit Prince" and m2["diff"] < 2.0, ("un livre court et jeunesse est facile", m2["diff"]))
m3 = livres.fiche("b:OL1015W")
verifier(m3["diff"] >= 3.4, ("un pavé du XIXe est exigeant", m3["diff"]))
verifier(livres.temps_lecture(300, 40, 2.5) == 450 and livres.temps_lecture(300, 40, 4.5) > 450, "temps de lecture")
verifier(livres.difficulte(m, [4, 5])["v"] == 4.5, "difficulté des lecteurs prioritaire")
verifier(livres.resoudre("Fondation", "Asimov") == "b:OL1006W", "retrouver un livre par titre et auteur")
p = prix.palmares("goncourt")
verifier([x["titre"] for x in p["livres"]] == ["L'Anomalie", "Chanson douce", "Les Furtifs"] and p["livres"][0]["cle"] == "b:OL1011W" and p["livres"][2]["cle"] is None, ("palmarès Goncourt", p))
verifier([x["prix"] for x in prix.prix_oeuvre("b:OL1001W")] == ["prix Nebula du meilleur roman", "prix Hugo du meilleur roman"], "prix d'une œuvre")

# ---------------------------------------------------------------- profil : PAL, lecture en cours, fin, abandon, listes
st = Stock(tempfile.mkdtemp(prefix="md_stock_"))
st.choisir_profil("etienne", "Etienne")
st.action("pal", {"cle": "b:OL1009W", "conseils": ["Lily"]})
verifier("b:OL1009W" in st.doc["pal"], "pile à lire")
st.action("commencer", {"cle": "b:OL1009W"})
verifier(st.titre("b:OL1009W")["etat"] == "en_cours" and st.doc["pal"]["b:OL1009W"].get("x") and st.titre("b:OL1009W")["conseils"] == ["Lily"], "commencer : quitte la PAL, garde le conseil")
st.action("progression", {"cle": "b:OL1009W", "page": 120})
verifier(st.titre("b:OL1009W")["page"] == 120, "progression")
st.action("terminer", {"cle": "b:OL1009W", "entree": {"date": "2026-12-10", "debut": "2026-12-01", "note": 8.5, "format": "poche", "heures": 6}})
j = [e for e in st.doc["journal"].values() if e.get("cle") == "b:OL1009W"]
verifier(len(j) == 1 and j[0]["note"] == 8.5 and j[0]["format"] == "poche" and not j[0]["relecture"] and st.titre("b:OL1009W")["etat"] == "lu" and st.titre("b:OL1009W")["note"] == 8.5, ("fin de lecture", j, st.titre("b:OL1009W")))
st.action("commencer", {"cle": "b:OL1009W"})
st.action("terminer", {"cle": "b:OL1009W", "entree": {"date": "2026-12-15", "note": 9}})
verifier(sum(1 for e in st.doc["journal"].values() if e.get("cle") == "b:OL1009W" and e.get("relecture")) == 1, "relecture")
st.action("commencer", {"cle": "b:OL1015W"})
st.action("progression", {"cle": "b:OL1015W", "page": 80})
st.action("abandonner", {"cle": "b:OL1015W", "critique": "Pas le moment"})
ab = [e for e in st.doc["journal"].values() if e.get("abandon")]
verifier(ab and ab[0]["page"] == 80 and st.titre("b:OL1015W")["etat"] == "abandon", "abandon")
st.action("annuler", {})
verifier(st.titre("b:OL1015W")["etat"] == "en_cours", "annuler l'abandon")
st.action("liste", {"liste": {"id": "l1", "nom": "SF", "items": ["b:OL1001W"]}})
st.action("liste_item", {"id": "l1", "cle": "b:OL1006W"})
verifier(st.doc["listes"]["l1"]["items"] == ["b:OL1001W", "b:OL1006W"], "listes")
st.action("objectif", {"annee": 2026, "livres": 12})
verifier(st.doc["objectifs"]["2026"]["livres"] == 12, "objectif annuel")
# des films de Silencio arrivés par erreur (mauvais dépôt) : refusés à l'entrée, retirés s'ils sont déjà là
st.integrer({"id": "etienne", "titres": {"m:603": {"note": 9, "lu": True, "maj": time.time()}}, "journal": {"jx": {"cle": "m:603", "date": "2026-01-01", "maj": time.time()}},
             "watchlist": {"m:1": {"maj": time.time()}}})
verifier("m:603" not in st.doc["titres"] and "jx" not in st.doc["journal"] and "watchlist" not in st.doc, "films refusés à la fusion")
st.doc["titres"]["m:550"] = {"note": 8, "lu": True, "maj": 1.0}
st.doc["journal"]["jy"] = {"cle": "m:550", "date": "2025-01-01", "maj": 1.0}
st.doc["listes"]["l1"]["items"].append("m:550")
verifier(st.intrus() == 2, "films repérés")
st.action("nettoyer", {})
verifier(st.intrus() == 0 and st.doc["titres"]["m:550"].get("x") and st.doc["journal"]["jy"].get("x") and "m:550" not in st.doc["listes"]["l1"]["items"], "films retirés (et effacés ailleurs)")
pub, priv = separer(st.doc)
verifier(fusionner(pub, priv)["titres"]["b:OL1009W"]["note"] == 9, "fusion public + privé")

# ---------------------------------------------------------------- note prédite
metas = {c: livres.fiche(c) for c in [f"b:OL{i}W" for i in range(1001, 1025)]}
notes = {"b:OL1001W": 9.5, "b:OL1002W": 8.5, "b:OL1005W": 8.5, "b:OL1006W": 8, "b:OL1009W": 8.5, "b:OL1016W": 8.5, "b:OL1017W": 8,
         "b:OL1004W": 6, "b:OL1008W": 5, "b:OL1013W": 6.5, "b:OL1020W": 5.5, "b:OL1012W": 6}
mo = prediction.Modele(notes, metas)
p_sf = mo.predire(metas["b:OL1014W"], cle="b:OL1014W")
p_cl = mo.predire(metas["b:OL1023W"], cle="b:OL1023W")
verifier(p_sf > p_cl + 0.8, ("la SF qu'il adore passe devant le classique", p_sf, p_cl))
d = mo.predire(metas["b:OL1021W"], cle="b:OL1021W", detail=True)
verifier(any(x["famille"] == "auteur" and x["c"] > 0.3 for x in d["pourquoi"]), ("Frank Herbert fait monter Les Enfants de Dune", d["pourquoi"]))
verifier(mo.mae is not None and mo.mae <= mo.mae_base + 0.05, ("meilleur que la seule note des lecteurs", mo.mae, mo.mae_base))
mop = prediction.Modele(notes, metas, priorites={"courts": True, "accessibles": True, "force": 5})
verifier(mop.predire(metas["b:OL1003W"]) > mo.predire(metas["b:OL1003W"]) + 0.5, "priorités : courts et faciles")
moe = prediction.Modele(notes, metas, envies=[{"cle": "b:OL1013W", "t": "Le Nom de la rose", "g": ["policier", "historique"], "sj": ["murder", "monks"], "a": 1980}])
verifier(moe.predire(metas["b:OL1012W"]) > mo.predire(metas["b:OL1012W"]) + 0.2, "envie : les polars montent")
amis = {"s:lily": {"nom": "Lily", "notes": dict({c: n - 0.5 for c, n in notes.items()}, **{"b:OL1010W": 10, "b:OL1022W": 9.5})}}
moa = prediction.Modele(notes, metas, amis=amis)
verifier(moa.predire(metas["b:OL1010W"], cle="b:OL1010W") > mo.predire(metas["b:OL1010W"], cle="b:OL1010W") + 0.3, "l'avis d'une amie qui te ressemble")
notes_bas = dict(notes, **{"b:OL1019W": 1.5})
mob = prediction.Modele(notes_bas, metas)
e_sf = mob.effets.get(("genre", "sf"))
verifier(e_sf and e_sf[3] == 1, ("une note très basse isolée en SF est amortie", e_sf))

# ---------------------------------------------------------------- l'appli : base, fiche, découvrir, import
app = serveur.App()
app.stock.choisir_profil("etienne", "Etienne")
for c, n in notes.items():
    app.stock.action("terminer", {"cle": c, "entree": {"date": "2026-0" + str(1 + list(notes).index(c) % 9) + "-15", "note": n}})
app.stock.action("pal", {"cle": "b:OL1022W"})
verifier(app.assurer_fiches() >= 0, "fiches")
b = app.base_json()
verifier(len(b["livres"]) == 13 and b["livres"]["b:OL1001W"]["tfr"] == "Dune" and app.base_json(b["sig"]).get("inchange"), "base des livres")
f = app.livre("b:OL1001W")
verifier(f["pages"] == 617 and f["minutes"] and f["diff"]["niveau"] and f["lectures"][0]["note"] == 9.5, ("fiche complète", f["pages"], f["minutes"]))
pr = app.prediction("b:OL1021W")
verifier(pr["pred"] and any(tr.get("nom") == "Frank Herbert" for x in pr["pourquoi"] if x["famille"] == "auteur" for tr in x["traits"]), ("prédiction détaillée, noms d'auteurs", pr))
app._calculer_decouvrir()
dd = app.decouvrir()
cles_secs = {s["cle"] for s in dd["sections"]}
verifier("pourtoi" in cles_secs and all(x["k"] not in notes for s in dd["sections"] for x in s["livres"]), ("Découvrir sans les livres lus", cles_secs))
pt = next(s for s in dd["sections"] if s["cle"] == "pourtoi")
verifier(pt["livres"][0]["pred"] >= pt["livres"][-1]["pred"], "Pour toi : rangé par note prédite")
csv_gr = ("Book Id,Title,Author,ISBN,ISBN13,My Rating,Date Read,Exclusive Shelf,My Review\n"
          '1,Fahrenheit 451,Ray Bradbury,,"=""9780001017""",4,2025/03/02,read,Brûlant\n'
          "2,Le Horla,Guy de Maupassant,,,0,,to-read,\n"
          "3,Livre Inexistant,Personne,,,5,2024/01/01,read,\n").encode()
tid = app.importer(csv_gr)
for _ in range(100):
    if app.taches[tid]["fini"]:
        break
    time.sleep(0.05)
t = app.taches[tid]
verifier(t["trouves"] == 2 and t["non_trouves"] == ["Livre Inexistant (Personne)"] and not t["erreur"], ("import Goodreads", t))
verifier(app.stock.titre("b:OL1017W")["note"] == 8 and "b:OL1024W" in app.stock.doc["pal"], "import : note sur 10 et PAL")
oct_ = serveur.couverture("10001", "M")
verifier(oct_ and oct_[:2] == b"\xff\xd8" and serveur.couverture("10024", "M") is None, "couvertures gardées, absentes signalées")
# séances de lecture : temps réel, pages lues, la page atteinte devient la progression, et la vitesse en découle
app.stock.action("commencer", {"cle": "b:OL1022W"})
t0 = time.time() - 3 * 86400
for i, (a_, b_) in enumerate([(0, 30), (30, 62), (62, 90)]):
    app.stock.action("seance", {"cle": "b:OL1022W", "debut": t0 + i * 86400, "minutes": 40, "page_debut": a_, "page_fin": b_})
se = [x for x in app.stock.doc["seances"].values() if not x.get("x")]
verifier(len(se) == 3 and app.stock.titre("b:OL1022W")["page"] == 90 and se[0]["minutes"] == 40, ("séances", se, app.stock.titre("b:OL1022W")))
v = app.vitesse()
verifier(v.get("source") == "seances" and 40 < v["v"] < 50 or v.get("source") == "reglage", ("vitesse mesurée sur les séances", v))
fl = app.livre("b:OL1022W")
verifier(len(fl["seances"]) == 3 and fl["seances"][0]["page_fin"] == 30, "séances sur la fiche")
pub_, priv_ = stockage.separer(app.stock.doc)
verifier(not pub_["seances"] and len(priv_["seances"]) == 3, "séances privées (jamais montrées aux amis)")
sid = next(k for k, x in app.stock.doc["seances"].items() if x.get("page_fin") == 90)
app.stock.action("seance", {"id": sid, "suppr": True, "cle": ""})
verifier(len(app.livre("b:OL1022W")["seances"]) == 2, "retirer une séance")
app.stock.action("titre", {"cle": "b:OL1022W", "champs": {"musique": " https://open.spotify.com/playlist/37i9dQZF1DX4sWSpwq3LiO?si=1 "}})
verifier(app.stock.titre("b:OL1022W")["musique"].startswith("https://open.spotify.com/playlist/"), "musique d'un livre")
try:
    serveur.ouvrir_musique("javascript:alert(1)")
    verifier(False, "lien musique refusé")
except ValueError:
    verifier(True, "lien musique refusé")
# mode hors ligne : fiches et couvertures de tes livres gardées sur l'appareil
verifier(app.cles_hors_ligne()[0] == "b:OL1022W", ("hors ligne : le livre en cours d'abord", app.cles_hors_ligne()[:3]))
app.preparer_hors_ligne()
th = app.taches["hors_ligne"]
verifier(th["fini"] and th["fait"] == th["total"] and th["couv"] > 0 and app.stock.appareil.get("hors_ligne_t"), ("hors ligne préparé", th))
shutil.rmtree(DOSS, ignore_errors=True)
print(f"{N[0]} vérifications réussies")

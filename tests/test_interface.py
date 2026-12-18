"""Parcours complet de Muad'Dib dans un vrai navigateur (Playwright), au PC et au téléphone, sans Internet.
python tests/test_interface.py      (captures dans /tmp/muaddib_captures)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
PF, PS = 8872, 8873
import faux_services  # noqa: E402
faux_services.demarrer(PF)
DOSS = tempfile.mkdtemp(prefix="muaddib_ui_")
CAP = "/tmp/muaddib_captures"
shutil.rmtree(CAP, ignore_errors=True)
os.makedirs(CAP)
env = dict(os.environ, MUADDIB_DONNEES=DOSS, MUADDIB_PORT=str(PS), MUADDIB_SANS_NAVIGATEUR="1", MUADDIB_SANS_NTFY="1",
           MUADDIB_OPENLIBRARY=f"http://127.0.0.1:{PF}/ol", MUADDIB_GOOGLE_BOOKS=f"http://127.0.0.1:{PF}/gb",
           MUADDIB_WIKIDATA=f"http://127.0.0.1:{PF}/wd", MUADDIB_COUVERTURES=f"http://127.0.0.1:{PF}/couv", MUADDIB_GITHUB=f"http://127.0.0.1:{PF}/gh")
srv = subprocess.Popen([sys.executable, os.path.join(RACINE, "main.py"), "--serveur-seul"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
URL = f"http://127.0.0.1:{PS}"
for _ in range(50):
    try:
        urllib.request.urlopen(URL + "/api/version", timeout=1)
        break
    except Exception:  # noqa: BLE001
        time.sleep(0.2)


def api(chemin, corps=None):
    req = urllib.request.Request(URL + chemin, data=json.dumps(corps).encode() if corps is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if corps is not None else "GET")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


erreurs = []
from playwright.sync_api import sync_playwright  # noqa: E402

CHEV = """() => { const pb = []; const vus = [...document.querySelectorAll('#vue *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; });
  const larg = document.documentElement.clientWidth;
  for (const e of vus) { const r = e.getBoundingClientRect(); if (r.right > larg + 1 && !e.closest('.rangee, .frise, .onglets, .colonnes, .modale-fond, .puces')) pb.push(e.className || e.tagName); }
  return [...new Set(pb)].slice(0, 6); }"""


def calme():
    """Attend que le serveur ait fini de rapatrier les fiches (sinon la page se redessine sous les clics)."""
    v, depuis = None, time.time()
    while time.time() - depuis < 2.5:
        n = api("/api/version")["v"]
        if n != v:
            v, depuis = n, time.time()
        time.sleep(0.3)
    time.sleep(7.5)          # la page a vu la dernière version


def capture(p, nom, plein=False):
    p.screenshot(path=f"{CAP}/{nom}.png", full_page=plein)


try:
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        pc = nav.new_context(viewport={"width": 1360, "height": 860})
        pp = pc.new_page()
        pp.on("pageerror", lambda e: erreurs.append(("pc", str(e))))
        pp.on("console", lambda m: erreurs.append(("pc", m.text)) if m.type == "error" and "404" not in m.text else None)
        # bienvenue : nouveau profil
        pp.goto(URL + "/")
        pp.wait_for_selector(".bienvenue [data-creer]")
        capture(pp, "01_bienvenue")
        pp.fill("[data-nom]", "Etienne")
        pp.click("[data-creer]")
        pp.wait_for_selector(".accueil-t")
        assert api("/api/etat")["profil"]["profil"]["nom"] == "Etienne", "profil créé"
        capture(pp, "02_accueil_vide")
        # recherche rapide (Ctrl+K), fiche de Dune, « Je l'ai lu »
        pp.keyboard.press("Control+k")
        pp.fill(".modale [data-q]", "dune")
        pp.wait_for_selector(".modale .ligne[data-cle='b:OL1001W']")
        capture(pp, "03_recherche_rapide")
        pp.click(".modale .ligne[data-cle='b:OL1001W']")
        pp.wait_for_selector(".lv-tete h1")
        assert pp.inner_text(".lv-tete h1") == "Dune"
        assert "617" in pp.inner_text(".lv-chiffres") and "de lecture" in pp.inner_text(".lv-chiffres"), "pages et temps de lecture"
        pp.wait_for_selector("[data-palmares]:not([hidden])")
        capture(pp, "04_fiche_dune")
        pp.click("[data-terminer]")
        pp.click(".modale [data-n='9']")
        pp.click(".modale [data-f='poche']")
        pp.fill(".modale [data-heures]", "14")
        pp.fill(".modale [data-critique]", "Le désert, l'épice, et une écologie entière.")
        capture(pp, "05_form_fin")
        pp.click(".modale [data-ok]")
        pp.wait_for_selector(".lecture")
        t = api("/api/etat")["profil"]["titres"]["b:OL1001W"]
        assert t["note"] == 9 and t["etat"] == "lu" and t["format"] == "poche", ("lecture enregistrée", t)
        # beaucoup de lectures d'un coup (pour la note prédite et les stats)
        notes = {1002: 8.5, 1005: 8.5, 1006: 8, 1009: 8.5, 1016: 8.5, 1017: 8, 1004: 6, 1008: 5, 1013: 6.5, 1020: 5.5, 1012: 6, 1003: 7}
        for i, (n, note) in enumerate(notes.items()):
            api("/api/action", {"type": "terminer", "d": {"cle": f"b:OL{n}W", "entree": {"date": f"202{5 + i % 2}-{1 + i % 12:02d}-1{i % 9}", "debut": f"202{5 + i % 2}-{1 + i % 12:02d}-01", "note": note}}})
        for _ in range(40):
            if len(api("/api/base")["livres"]) >= 13:
                break
            time.sleep(0.3)
        calme()
        # en cours : « Les Enfants de Dune »
        pp.goto(URL + "/#/livre/b:OL1021W")
        pp.wait_for_selector("[data-commencer]")
        pp.wait_for_selector(".pred-grand")
        pp.click("[data-pourquoi]")
        pp.wait_for_selector(".modale table.pourquoi")
        assert "Frank Herbert" in pp.inner_text(".modale"), "le pourquoi nomme l'auteur"
        capture(pp, "06_pourquoi")
        pp.keyboard.press("Escape")
        pp.click("[data-commencer]")
        try:
            pp.wait_for_selector(".lv-cours", timeout=8000)
        except Exception:
            capture(pp, "99_echec_commencer")
            print("DEBUG", api("/api/etat")["profil"]["titres"].get("b:OL1021W"), erreurs, pp.evaluate("location.hash"), pp.evaluate("document.querySelector('.lv-actions')?.innerText"))
            raise
        pp.click("[data-progression]")
        pp.fill(".modale [data-page]", "120")
        capture(pp, "06b_progression")
        pp.click(".modale [data-ok]")
        pp.wait_for_timeout(800)
        tt = api("/api/etat")["profil"]["titres"]["b:OL1021W"]
        assert tt.get("page") == 120, ("progression", tt, erreurs)
        # musique de lecture, puis une séance : écran noir, fin de séance, page atteinte
        pp.click("[data-musique]")
        pp.fill(".modale [data-lien]", "pas un lien")
        pp.click(".modale [data-ok]")
        pp.wait_for_selector(".modale [data-err]:not([hidden])")
        pp.fill(".modale [data-lien]", "https://open.spotify.com/playlist/37i9dQZF1DX4sWSpwq3LiO?si=abc")
        pp.click(".modale [data-ok]")
        pp.wait_for_timeout(600)
        assert api("/api/etat")["profil"]["titres"]["b:OL1021W"].get("musique", "").startswith("https://open.spotify.com/"), "musique enregistrée"
        pp.wait_for_selector("[data-seance]")
        pp.click("[data-seance]")
        pp.wait_for_selector(".seance [data-temps]")
        pp.wait_for_timeout(2200)
        assert pp.inner_text(".seance [data-temps]") in ("0:01", "0:02", "0:03"), pp.inner_text(".seance [data-temps]")
        capture(pp, "06c_seance")
        pp.reload()                                    # la séance survit à un redémarrage
        pp.wait_for_selector(".seance [data-temps]")
        pp.click(".seance [data-fin]")
        pp.fill(".modale [data-page]", "150")
        capture(pp, "06d_fin_seance")
        pp.click(".modale [data-ok]")
        pp.wait_for_timeout(900)
        et = api("/api/etat")["profil"]
        se = [x for x in (et.get("seances") or {}).values() if not x.get("x")]
        assert len(se) == 1 and se[0]["page_debut"] == 120 and se[0]["page_fin"] == 150 and et["titres"]["b:OL1021W"]["page"] == 150, ("séance", se, erreurs)
        assert not pp.locator(".seance").count(), "écran de séance fermé"
        pp.wait_for_selector(".se-liste")
        pp.click("[data-envie]")
        pp.wait_for_timeout(500)
        assert api("/api/etat")["profil"]["profil"]["reglages"]["envies"][0]["cle"] == "b:OL1021W", "envie enregistrée"
        # PAL
        pp.goto(URL + "/#/livre/b:OL1014W")
        pp.wait_for_selector("[data-pal]")
        pp.click("[data-pal]")
        pp.wait_for_timeout(400)
        assert "b:OL1014W" in api("/api/etat")["profil"]["pal"], "pile à lire"
        # accueil : en cours, pile, suggestions
        api("/api/action", {"type": "objectif", "d": {"annee": time.localtime().tm_year, "livres": 12}})
        api("/api/decouvrir?forcer=1")
        for _ in range(60):
            if api("/api/decouvrir")["sections"]:
                break
            time.sleep(0.3)
        pp.goto(URL + "/#/")
        pp.wait_for_selector(".carte-cours")
        pp.wait_for_selector("[data-decouvrir] .rangee .vignette")
        capture(pp, "07_accueil", plein=True)
        # Découvrir, explorer, prix
        pp.goto(URL + "/#/decouvrir")
        pp.wait_for_selector(".rangee .vignette")
        capture(pp, "08_decouvrir", plein=True)
        pp.goto(URL + "/#/decouvrir/explorer?genre=sf&tri=note")
        pp.wait_for_selector("[data-l] .vignette")
        capture(pp, "09_explorer")
        pp.goto(URL + "/#/decouvrir/palmares")
        pp.click("[data-cer='france']")
        pp.click("a[href='#/palmares/goncourt']")
        pp.wait_for_selector(".palm-livre")
        assert pp.locator(".palm-livre").count() == 3
        capture(pp, "10_goncourt")
        pp.click("[data-resoudre='Les Furtifs']")
        pp.wait_for_selector(".lv-tete h1")
        assert pp.inner_text(".lv-tete h1") == "Les Furtifs", "livre du palmarès retrouvé"
        # stats et frise
        pp.goto(URL + "/#/stats")
        pp.wait_for_selector(".frise-an:not(.vide)")
        an = pp.locator(".frise-an:not(.vide)").first
        num = an.get_attribute("data-an")
        an.click()
        pp.wait_for_selector(".frise-detail h3")
        assert pp.inner_text(".frise-detail h3") in (num, "Avant 1900"), "frise des années de parution"
        capture(pp, "11_stats", plein=True)
        an_ = time.localtime().tm_year
        api("/api/action", {"type": "seance", "d": {"cle": "b:OL1021W", "debut": time.time() - 86400 * 2 - 3600 * 3, "minutes": 52, "page_debut": 150, "page_fin": 190}})
        api("/api/action", {"type": "seance", "d": {"cle": "b:OL1021W", "debut": time.time() - 86400 * 9, "minutes": 35, "page_debut": 190, "page_fin": 215}})
        pp.goto(URL + f"/#/stats?an={an_}")
        pp.reload()
        pp.wait_for_selector(".bilan-lien")
        assert "3 séances" in pp.inner_text(".carte"), pp.inner_text(".carte")
        capture(pp, "11b_stats_temps", plein=True)
        pp.goto(URL + "/#/bilan?an=2025")
        pp.wait_for_selector(".bl-mur a")
        assert pp.locator(".bl-mur a").count() >= 5 and pp.locator(".bl-livre-an").count() == 1, "bilan de l'année"
        capture(pp, "11c_bilan", plein=True)
        # bibliothèque, journal, listes, réglages
        pp.goto(URL + "/#/bibliotheque?o=lus")
        pp.wait_for_selector(".grille .vignette")
        pp.select_option("[data-tri]", "pred")
        pp.wait_for_timeout(300)
        capture(pp, "12_biblio")
        pp.goto(URL + "/#/journal")
        pp.wait_for_selector(".lignes .ligne")
        capture(pp, "13_journal")
        pp.goto(URL + "/#/livre/b:OL1006W")
        pp.wait_for_selector("[data-listes]")
        pp.click("[data-listes]")
        pp.fill(".modale [data-nom]", "Ma SF")
        pp.click(".modale [data-creer]")
        pp.wait_for_timeout(500)
        assert any(l.get("nom") == "Ma SF" for l in api("/api/etat")["profil"]["listes"].values()), "liste créée"
        pp.goto(URL + "/#/reglages?o=notes")
        pp.wait_for_selector("[data-prio='accessibles']")
        pp.check("[data-prio='accessibles']")
        pp.wait_for_timeout(500)
        assert api("/api/etat")["profil"]["profil"]["reglages"]["priorites_pred"]["accessibles"], "priorité enregistrée"
        pp.wait_for_selector("[data-modele] .gout-l")
        capture(pp, "14_reglages_notes", plein=True)
        pp.goto(URL + "/#/reglages?o=lecture")
        pp.wait_for_selector("[data-vitesse]")
        capture(pp, "15_reglages_lecture")
        pp.goto(URL + "/#/reglages?o=donnees")
        pp.click("[data-hl-go]")
        pp.wait_for_function("document.querySelector('[data-hl-etat]').textContent.startsWith('Prêt')", timeout=30000)
        capture(pp, "16_hors_ligne")
        # téléphone
        tel = nav.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pt = tel.new_page()
        pt.on("pageerror", lambda e: erreurs.append(("tel", str(e))))
        chev = {}
        for nom, h in [("accueil", "#/"), ("livre", "#/livre/b:OL1021W"), ("decouvrir", "#/decouvrir"), ("biblio", "#/bibliotheque"), ("stats", "#/stats"),
                       ("journal", "#/journal"), ("reglages", "#/reglages?o=notes"), ("bilan", "#/bilan?an=2025"), ("profil", "#/profil"), ("goncourt", "#/palmares/goncourt")]:
            pt.goto(URL + "/" + h)
            pt.wait_for_timeout(1600)
            capture(pt, "20_tel_" + nom, plein=True)
            c = pt.evaluate(CHEV)
            if c:
                chev[nom] = c
        print("Débordements (téléphone) :", chev or "aucun")
        nav.close()
finally:
    srv.terminate()
    sortie = srv.stdout.read().decode(errors="replace")
    shutil.rmtree(DOSS, ignore_errors=True)
print("Erreurs navigateur :", erreurs or "aucune")
print("Serveur :", "\n".join(l for l in sortie.splitlines() if "Traceback" in l or "Error" in l) or "aucune erreur")
assert not erreurs, erreurs
print("Parcours complet OK")

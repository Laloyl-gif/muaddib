"""Les livres : Open Library (fiches, couvertures, pages, notes et nombre de lecteurs), Google Books (résumés et éditions
en français), Hardcover en option (notes). Tout est gardé en cache sur l'appareil : une fiche déjà vue s'ouvre hors ligne.

Un livre est une « œuvre » Open Library : clé « b:OL45804W » (toutes ses éditions et traductions réunies).
"""
import hashlib
import json
import os
import re
import threading
import time
import unicodedata

import config
from reseau import ErreurHTTP, HorsLigne, requete
from stockage import ecrire_json, lire_json

DOSSIER = os.path.join(config.CACHE, "livres")
CHAMPS_RECHERCHE = ("key,title,subtitle,author_name,author_key,first_publish_year,cover_i,number_of_pages_median,ratings_average,"
                    "ratings_count,want_to_read_count,currently_reading_count,already_read_count,subject,language,edition_count")
_verrou = threading.Lock()


# ---------------------------------------------------------------- petits outils
def _f(espace, cle):
    h = hashlib.sha1(cle.encode("utf-8")).hexdigest()
    return os.path.join(DOSSIER, espace, h[:2], h + ".json")


def _cache(espace, cle, ttl, fabriquer):
    """Lit en cache, sinon fabrique (et garde). Hors ligne : la vieille copie si on l'a."""
    f = _f(espace, cle)
    c = lire_json(f)
    if c and time.time() - c.get("t", 0) < ttl:
        return c["d"]
    try:
        d = fabriquer()
    except (HorsLigne, ErreurHTTP):
        if c:
            return c["d"]
        raise
    ecrire_json(f, {"t": time.time(), "d": d})
    return d


def _ol(chemin, params=None, delai=20):
    return requete(config.OPENLIBRARY + chemin, params=params, delai=delai, entetes={"User-Agent": config.USER_AGENT})


def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn").lower()


def cle_ol(cle):
    """« b:OL45804W » → « OL45804W »."""
    return cle.split(":", 1)[1] if ":" in cle else cle


def couverture(cv, taille="M"):
    return f"{config.COUVERTURES}/b/id/{cv}-{taille}.jpg" if cv else None


def _texte(v):
    if isinstance(v, dict):
        v = v.get("value")
    return str(v or "").strip()


# ---------------------------------------------------------------- genres et difficulté
def _motif(m):
    return re.compile(r"(^|[^a-z0-9])" + re.escape(sans_accents(m).replace("science fiction", "sciencefiction").replace("science-fiction", "sciencefiction")) + r"($|[^a-z0-9])")


_MOTIFS = [(k, [_motif(x) for x in motifs]) for k, _lib, motifs in config.GENRES]


def genres_de(sujets):
    """Les grandes familles (config.GENRES) reconnues dans les sujets Open Library / Google Books (mots entiers :
    « science » ne se lit pas dans « science fiction »)."""
    res = []
    for x in (sujets or [])[:25]:
        s = sans_accents(x).replace("science fiction", "sciencefiction").replace("science-fiction", "sciencefiction")
        for k, motifs in _MOTIFS:
            if k not in res and any(m.search(s) for m in motifs):
                res.append(k)
    if "litterature" in res and len(res) > 2:
        res.remove("litterature")
    return res[:5]


def difficulte(m, notes_lecteurs=None):
    """1 (très accessible) à 5 (ardu) : estimée d'après la longueur, l'âge du texte et le genre ; tes notes de
    difficulté (et celles de tes amis) l'emportent quand il y en a."""
    if notes_lecteurs:
        v = sum(notes_lecteurs) / len(notes_lecteurs)
        return {"v": round(v, 1), "n": len(notes_lecteurs), "source": "lecteurs"}
    d = 2.2
    pg = m.get("pg") or 0
    if pg:
        d += -0.6 if pg < 150 else -0.2 if pg < 250 else 0 if pg < 450 else 0.5 if pg < 700 else 1.0
    a = m.get("a")
    if a:
        d += 1.0 if a < 1850 else 0.6 if a < 1920 else 0.2 if a < 1960 else 0
    d += sum(config.DIFFICULTE_SUJETS.get(g, 0) for g in m.get("g") or []) / max(1, min(2, len(m.get("g") or [])))
    return {"v": round(max(1.0, min(5.0, d)), 1), "n": 0, "source": "estimation"}


def niveau(v):
    return config.NIVEAUX_DIFFICULTE[max(1, min(5, int(round(v))))]


def temps_lecture(pages, vitesse=None, diff=None):
    """Minutes pour lire tant de pages, à ta vitesse (pages par heure), un peu plus lent si le livre est exigeant."""
    if not pages:
        return None
    v = float(vitesse or config.VITESSE_DEFAUT)
    f = 1.0 + 0.12 * ((diff or 2.5) - 2.5)
    return round(pages / v * 60 * max(0.75, f))


def note_publique(m):
    """(note sur 10, nombre de notes) : Open Library, Google Books et Hardcover réunis, tirés vers une note moyenne
    quand il y a peu de notes (un 5/5 donné par 2 personnes ne fait pas un chef-d'œuvre)."""
    tot = n = 0.0
    for moy, nb in ((m.get("nm"), m.get("nn")), (m.get("gbm"), m.get("gbn")), (m.get("hcm"), m.get("hcn"))):
        if moy and nb:
            tot += float(moy) * float(nb)
            n += float(nb)
    if not n:
        return None, 0
    p, k = config.NOTE_PRIOR
    return round(2 * (tot + p * k) / (n + k), 2), int(n)


# ---------------------------------------------------------------- recherche
def _compact_recherche(d):
    k = (d.get("key") or "").split("/")[-1]
    if not k.endswith("W"):
        return None
    m = {"k": "b:" + k, "t": d.get("title") or "", "st": d.get("subtitle") or "", "au": (d.get("author_name") or [])[:3],
         "aid": (d.get("author_key") or [])[:3], "a": d.get("first_publish_year"), "cv": d.get("cover_i"),
         "pg": d.get("number_of_pages_median"), "nm": round(d["ratings_average"], 2) if d.get("ratings_average") else None,
         "nn": d.get("ratings_count") or 0, "lec": d.get("already_read_count") or 0, "envie": d.get("want_to_read_count") or 0,
         "cours": d.get("currently_reading_count") or 0, "sj": (d.get("subject") or [])[:25], "ed": d.get("edition_count") or 0,
         "lgs": (d.get("language") or [])[:12]}
    m["g"] = genres_de(m["sj"])
    m["np"], m["npn"] = note_publique(m)
    m["sj"] = m["sj"][:12]
    return m


def recherche(q, n=24, page=1):
    """Livres correspondant à une recherche (titre, auteur, ISBN) : les plus lus d'abord à pertinence égale."""
    q = (q or "").strip()
    if not q:
        return []
    params = {"q": q, "fields": CHAMPS_RECHERCHE, "limit": n, "page": page}
    if re.fullmatch(r"[\d-]{10,17}X?", q):
        params = {"isbn": q.replace("-", ""), "fields": CHAMPS_RECHERCHE, "limit": n}
    d = _cache("recherche", json.dumps(params, sort_keys=True), 3 * 86400, lambda: _ol("/search.json", params))
    res = [m for m in (_compact_recherche(x) for x in d.get("docs") or []) if m]
    for m in res:
        memoriser(m)
    return res


def par_sujet(sujet, n=40, tri=None):
    """Les livres d'un sujet (Open Library) : les plus lus, ou les mieux notés (tri="rating")."""
    params = {"subject": sujet.replace("_", " "), "fields": CHAMPS_RECHERCHE, "limit": n}
    if tri:
        params["sort"] = tri
    d = _cache("sujet", json.dumps(params, sort_keys=True), 7 * 86400, lambda: _ol("/search.json", params))
    res = [m for m in (_compact_recherche(x) for x in d.get("docs") or []) if m]
    for m in res:
        memoriser(m)
    return res


def par_auteur(aid, n=60):
    params = {"q": f"author_key:{aid}", "fields": CHAMPS_RECHERCHE, "limit": n, "sort": "readinglog"}
    d = _cache("auteur_livres", json.dumps(params, sort_keys=True), 7 * 86400, lambda: _ol("/search.json", params))
    res = [m for m in (_compact_recherche(x) for x in d.get("docs") or []) if m]
    for m in res:
        memoriser(m)
    return res


def tendances(periode="weekly", n=30):
    d = _cache("tendances", periode, 86400, lambda: _ol(f"/trending/{periode}.json", {"limit": n}))
    res = []
    for w in d.get("works") or []:
        k = (w.get("key") or "").split("/")[-1]
        if k.endswith("W"):
            m = {"k": "b:" + k, "t": w.get("title") or "", "au": (w.get("author_name") or [])[:3], "aid": (w.get("author_key") or [])[:3],
                 "a": w.get("first_publish_year"), "cv": w.get("cover_i"), "pg": w.get("number_of_pages_median"),
                 "nm": w.get("ratings_average"), "nn": w.get("ratings_count") or 0, "lec": w.get("already_read_count") or 0, "g": []}
            m["np"], m["npn"] = note_publique(m)
            res.append(m)
            memoriser(m, leger=True)
    return res


# ---------------------------------------------------------------- les fiches (gardées pour les stats et la note prédite)
def _f_meta(cle):
    return _f("meta", cle)


def meta(cle):
    """La fiche compacte gardée sur l'appareil (ou None)."""
    d = lire_json(_f_meta(cle))
    return d.get("m") if d else None


def memoriser(m, leger=False):
    """Garde une fiche compacte venue d'une recherche, sans écraser une fiche complète."""
    f = _f_meta(m["k"])
    ancien = lire_json(f)
    if ancien and (ancien.get("complet") or leger):
        return
    ecrire_json(f, {"t": time.time(), "complet": False, "m": m})


def fiche(cle, frais=False):
    """La fiche complète d'un livre (œuvre Open Library + notes + éditions + Google Books + Hardcover si clé)."""
    f = _f_meta(cle)
    ancien = lire_json(f)
    if ancien and ancien.get("complet") and not frais and time.time() - ancien.get("t", 0) < 30 * 86400:
        return ancien["m"]
    try:
        m = _construire(cle, (ancien or {}).get("m") or {})
    except (HorsLigne, ErreurHTTP):
        if ancien:
            return ancien["m"]
        raise
    ecrire_json(f, {"t": time.time(), "complet": True, "m": m})
    return m


def _construire(cle, avant):
    ol = cle_ol(cle)
    w = _ol(f"/works/{ol}.json")
    m = dict(avant)
    m["k"] = cle
    m["t"] = w.get("title") or m.get("t") or ""
    m["st"] = w.get("subtitle") or m.get("st") or ""
    m["desc_en"] = _texte(w.get("description"))[:4000]
    sujets = list(dict.fromkeys((w.get("subjects") or []) + (m.get("sj") or [])))
    m["sj"] = sujets[:30]
    m["lieux"] = (w.get("subject_places") or [])[:8]
    m["epoques"] = (w.get("subject_times") or [])[:6]
    m["persos"] = (w.get("subject_people") or [])[:8]
    if w.get("covers"):
        m["cv"] = next((c for c in w["covers"] if c and c > 0), m.get("cv"))
    aids = [(a.get("author") or {}).get("key", "").split("/")[-1] for a in w.get("authors") or []]
    aids = [a for a in aids if a]
    if aids:
        m["aid"] = aids[:4]
        noms = []
        for a in aids[:4]:
            try:
                noms.append(auteur_court(a)["nom"])
            except (HorsLigne, ErreurHTTP, KeyError):
                pass
        if noms:
            m["au"] = noms
    a = re.search(r"\d{4}", str(w.get("first_publish_date") or ""))
    if a and not m.get("a"):
        m["a"] = int(a.group(0))
    # notes et nombre de lecteurs
    try:
        r = _ol(f"/works/{ol}/ratings.json")
        s = r.get("summary") or {}
        if s.get("count"):
            m["nm"], m["nn"] = round(float(s.get("average") or 0), 2), int(s["count"])
            m["histo"] = {str(k): v for k, v in (r.get("counts") or {}).items()}
    except (HorsLigne, ErreurHTTP, ValueError):
        pass
    try:
        b = (_ol(f"/works/{ol}/bookshelves.json").get("counts") or {})
        m["lec"], m["envie"], m["cours"] = b.get("already_read", 0), b.get("want_to_read", 0), b.get("currently_reading", 0)
    except (HorsLigne, ErreurHTTP):
        pass
    # éditions : titre français, pages, ISBN
    try:
        eds = (_ol(f"/works/{ol}/editions.json", {"limit": 60}).get("entries")) or []
    except (HorsLigne, ErreurHTTP):
        eds = []
    pages, fr, isbn = [], None, None
    for e in eds:
        if e.get("number_of_pages"):
            pages.append(int(e["number_of_pages"]))
        langs = [x.get("key", "").split("/")[-1] for x in e.get("languages") or []]
        if "fre" in langs and not fr:
            fr = e
        isbn = isbn or (e.get("isbn_13") or e.get("isbn_10") or [None])[0]
    if pages and not m.get("pg"):
        pages.sort()
        m["pg"] = pages[len(pages) // 2]
    if fr:
        m["tfr"] = fr.get("title") or ""
        if fr.get("number_of_pages"):
            m["pgfr"] = int(fr["number_of_pages"])
        m["isbnfr"] = (fr.get("isbn_13") or fr.get("isbn_10") or [None])[0]
        if fr.get("covers"):
            m["cvfr"] = next((c for c in fr["covers"] if c and c > 0), None)
        m["editeurfr"] = ", ".join(fr.get("publishers") or [])[:80]
    m["isbn"] = m.get("isbnfr") or isbn
    m["ned"] = len(eds) or m.get("ed") or 0
    # Google Books : résumé en français, catégories, note
    try:
        gb = google_books(m)
        if gb:
            m.update(gb)
    except (HorsLigne, ErreurHTTP, ValueError):
        pass
    try:
        hc = hardcover(m)
        if hc:
            m.update(hc)
    except (HorsLigne, ErreurHTTP, ValueError):
        pass
    m["g"] = genres_de(m["sj"] + (m.get("gbcat") or []))
    m["np"], m["npn"] = note_publique(m)
    m["diff"] = difficulte(m)["v"]
    m["sj"] = m["sj"][:30]
    return m


def auteur_court(aid):
    return _cache("auteur", aid, 30 * 86400, lambda: _auteur(aid))


def _auteur(aid):
    a = _ol(f"/authors/{aid}.json")
    photo = next((p for p in a.get("photos") or [] if p and p > 0), None)
    return {"id": aid, "nom": a.get("name") or a.get("personal_name") or "", "bio": _texte(a.get("bio"))[:3000],
            "naissance": a.get("birth_date") or "", "mort": a.get("death_date") or "",
            "photo": f"{config.COUVERTURES}/a/id/{photo}-M.jpg" if photo else None, "wiki": (a.get("remote_ids") or {}).get("wikidata")}


def google_books(m):
    """Le meilleur volume Google Books (édition française d'abord) : résumé, catégories, note, pages, couverture."""
    if m.get("isbnfr"):
        q = "isbn:" + m["isbnfr"]
    else:
        q = f'intitle:"{(m.get("t") or "")[:80]}"' + (f' inauthor:"{(m.get("au") or [""])[0]}"' if m.get("au") else "")
    params = {"q": q, "maxResults": 8, "printType": "books"}
    d = _cache("gb", q, 30 * 86400, lambda: requete(config.GOOGLE_BOOKS + "/volumes", params=params, delai=15))
    items = d.get("items") or []
    if not items:
        return None
    titre = sans_accents(m.get("t") or "")

    def score(it):
        v = it.get("volumeInfo") or {}
        s = 0
        if v.get("language") == "fr":
            s += 3
        if v.get("description"):
            s += 2
        if titre and (titre in sans_accents(v.get("title") or "") or sans_accents(v.get("title") or "") in titre):
            s += 1
        return s
    v = max(items, key=score).get("volumeInfo") or {}
    r = {"gbcat": v.get("categories") or []}
    if v.get("description"):
        desc = re.sub(r"<[^>]+>", "", v["description"])
        r["desc_fr" if v.get("language") == "fr" else "desc_gb"] = desc[:4000]
    if v.get("averageRating") and v.get("ratingsCount"):
        r["gbm"], r["gbn"] = float(v["averageRating"]), int(v["ratingsCount"])
    if v.get("pageCount") and not m.get("pg"):
        r["pg"] = int(v["pageCount"])
    if v.get("language") == "fr" and v.get("title") and not m.get("tfr"):
        r["tfr"] = v["title"]
    img = (v.get("imageLinks") or {}).get("thumbnail")
    if img:
        r["gbimg"] = img.replace("http://", "https://")
    if v.get("maturityRating") == "MATURE":
        r["adulte"] = True
    return r


def hardcover(m, cle=None):
    """Note et nombre de lecteurs Hardcover (facultatif : il faut ta clé, gratuite, dans les réglages)."""
    cle = cle or os.environ.get("MUADDIB_HARDCOVER_CLE") or _CLE_HC.get("v")
    if not cle:
        return None
    titre = (m.get("t") or "")[:100]
    q = """query($q: String!) { search(query: $q, query_type: "Book", per_page: 5) { results } }"""
    corps = {"query": q, "variables": {"q": titre + (" " + m["au"][0] if m.get("au") else "")}}
    d = _cache("hardcover", json.dumps(corps, sort_keys=True), 30 * 86400,
               lambda: requete(config.HARDCOVER, "POST", corps=corps, entetes={"authorization": "Bearer " + cle.replace("Bearer ", "")}, delai=15))
    hits = ((((d.get("data") or {}).get("search") or {}).get("results") or {}).get("hits")) or []
    for h in hits:
        doc = h.get("document") or {}
        if sans_accents(doc.get("title") or "")[:20] == sans_accents(titre)[:20] and doc.get("ratings_count"):
            return {"hcm": round(float(doc.get("rating") or 0), 2), "hcn": int(doc["ratings_count"]), "hclec": int(doc.get("users_read_count") or 0)}
    return None


_CLE_HC = {"v": ""}


def poser_cle_hardcover(v):
    _CLE_HC["v"] = (v or "").strip()


def resoudre(titre, auteur=""):
    """Retrouve l'œuvre Open Library d'un titre (palmarès, import) : la clé ou None."""
    q = f"{titre} {auteur}".strip()
    if not q:
        return None
    try:
        res = recherche(q, n=5)
    except (HorsLigne, ErreurHTTP):
        return None
    t = sans_accents(titre)
    for m in res:
        if t[:15] and t[:15] in sans_accents(m["t"]):
            return m["k"]
    return res[0]["k"] if res else None

"""Faux Open Library, Google Books et Wikidata, pour tester Muad'Dib hors ligne (aucune vraie requête)."""
import io
import json
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# (id, titre, titre fr, auteur id, auteur, année, pages, sujets, note /5, nb notes, lu, envie)
LIVRES = [
    (1001, "Dune", "Dune", 1, "Frank Herbert", 1965, 617, ["Science fiction", "Desert", "Ecology", "Politics"], 4.3, 1200, 9000, 21000),
    (1002, "Dune Messiah", "Le Messie de Dune", 1, "Frank Herbert", 1969, 330, ["Science fiction", "Desert"], 3.9, 300, 2100, 4000),
    (1003, "Le Petit Prince", "Le Petit Prince", 2, "Antoine de Saint-Exupéry", 1943, 96, ["Fantasy fiction", "Children", "Classics"], 4.4, 900, 12000, 5000),
    (1004, "L'Étranger", "L'Étranger", 3, "Albert Camus", 1942, 159, ["Classics", "Philosophy", "Algeria"], 4.0, 700, 8000, 6000),
    (1005, "Nineteen Eighty-Four", "1984", 4, "George Orwell", 1949, 328, ["Science fiction", "Dystopias", "Politics", "Classics"], 4.3, 1500, 15000, 9000),
    (1006, "Foundation", "Fondation", 5, "Isaac Asimov", 1951, 255, ["Science fiction", "Space opera", "Robots"], 4.1, 800, 6000, 7000),
    (1007, "The Lord of the Rings", "Le Seigneur des anneaux", 6, "J.R.R. Tolkien", 1954, 1178, ["Fantasy fiction", "Magic", "Adventure"], 4.5, 2000, 14000, 8000),
    (1008, "Germinal", "Germinal", 7, "Émile Zola", 1885, 591, ["Classics", "Mines", "Historical fiction"], 4.0, 400, 3000, 2500),
    (1009, "Neuromancer", "Neuromancien", 8, "William Gibson", 1984, 271, ["Science fiction", "Cyberpunk"], 3.9, 500, 3500, 6000),
    (1010, "La Horde du Contrevent", "La Horde du Contrevent", 9, "Alain Damasio", 2004, 701, ["Science fiction", "Fantasy", "Wind"], 4.4, 60, 300, 900),
    (1011, "L'Anomalie", "L'Anomalie", 10, "Hervé Le Tellier", 2020, 327, ["Science fiction", "Literary fiction"], 3.8, 120, 900, 1500),
    (1012, "Chanson douce", "Chanson douce", 11, "Leïla Slimani", 2016, 227, ["Thriller", "Literary fiction", "Murder"], 3.7, 150, 1200, 1300),
    (1013, "Il nome della rosa", "Le Nom de la rose", 12, "Umberto Eco", 1980, 536, ["Mystery", "Historical fiction", "Murder", "Monks"], 4.1, 600, 5000, 6500),
    (1014, "Station Eleven", "Station Eleven", 13, "Emily St. John Mandel", 2014, 333, ["Science fiction", "Dystopias", "Theater"], 4.0, 450, 4200, 5200),
    (1015, "Le Comte de Monte-Cristo", "Le Comte de Monte-Cristo", 14, "Alexandre Dumas", 1844, 1276, ["Adventure", "Classics", "Revenge", "Historical fiction"], 4.5, 1100, 7000, 9000),
    (1016, "Ubik", "Ubik", 15, "Philip K. Dick", 1969, 202, ["Science fiction", "Time"], 4.0, 380, 2600, 3900),
    (1017, "Fahrenheit 451", "Fahrenheit 451", 16, "Ray Bradbury", 1953, 158, ["Science fiction", "Dystopias", "Books and reading"], 4.0, 1300, 13000, 6000),
    (1018, "Brave New World", "Le Meilleur des mondes", 17, "Aldous Huxley", 1932, 268, ["Science fiction", "Dystopias", "Classics"], 4.0, 1000, 9500, 5500),
    (1019, "Les Fourmis", "Les Fourmis", 18, "Bernard Werber", 1991, 309, ["Science fiction", "Ants"], 3.9, 200, 2000, 1800),
    (1020, "L'Écume des jours", "L'Écume des jours", 19, "Boris Vian", 1947, 186, ["Fantasy fiction", "Love stories", "Classics"], 3.8, 300, 2500, 2000),
    (1021, "Children of Dune", "Les Enfants de Dune", 1, "Frank Herbert", 1976, 444, ["Science fiction", "Desert"], 3.9, 250, 1800, 3000),
    (1022, "Les Furtifs", "Les Furtifs", 9, "Alain Damasio", 2019, 704, ["Science fiction", "Surveillance"], 3.9, 40, 200, 700),
    (1023, "La Peste", "La Peste", 3, "Albert Camus", 1947, 308, ["Classics", "Philosophy", "Plague"], 4.1, 500, 6000, 4200),
    (1024, "Le Horla", "Le Horla", 20, "Guy de Maupassant", 1887, 64, ["Horror", "Short stories", "Classics"], 3.8, 90, 1500, 600),
]
AUTEURS = {a: n for _, _, _, a, n, *_ in LIVRES}


def doc_recherche(l):
    i, t, tfr, aid, au, an, pg, sj, nm, nn, lec, env = l
    return {"key": f"/works/OL{i}W", "title": t, "author_name": [au], "author_key": [f"OL{aid}A"], "first_publish_year": an, "cover_i": 9000 + i,
            "number_of_pages_median": pg, "ratings_average": nm, "ratings_count": nn, "already_read_count": lec, "want_to_read_count": env,
            "currently_reading_count": 10, "subject": sj, "language": ["eng", "fre"], "edition_count": 20}


def chercher(q):
    q = q.lower()
    res = []
    for l in LIVRES:
        texte = f"{l[1]} {l[2]} {l[4]}".lower()
        if all(m in texte for m in q.split()):
            res.append(l)
    return res


def couverture(i):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (180, 270), ((i * 53) % 200 + 30, (i * 97) % 160 + 40, (i * 31) % 180 + 50))
    d = ImageDraw.Draw(im)
    d.rectangle((14, 14, 166, 256), outline=(240, 230, 210), width=3)
    b = io.BytesIO()
    im.save(b, "JPEG")
    return b.getvalue()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def envoyer(self, code, corps, type_="application/json"):
        if not isinstance(corps, bytes):
            corps = json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        self.envoyer(404, {})

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        p = u.path
        if p.startswith("/couv/b/id/"):
            m = re.search(r"/(\d+)-[SML]\.jpg", p)
            i = int(m.group(1)) - 9000
            if 1001 <= i <= 1024 and i != 1024:              # « Le Horla » n'a pas de couverture
                return self.envoyer(200, couverture(i), "image/jpeg")
            return self.envoyer(404, b"", "image/jpeg")
        if p == "/ol/search.json":
            if q.get("isbn"):
                l = [x for x in LIVRES if q["isbn"].endswith(str(x[0]))]
            elif q.get("subject"):
                s = q["subject"].lower()
                l = [x for x in LIVRES if any(s in y.lower() or y.lower() in s for y in x[7])]
                if q.get("sort") == "rating":
                    l.sort(key=lambda x: -x[8])
                else:
                    l.sort(key=lambda x: -x[10])
            elif q.get("q", "").startswith("author_key:"):
                aid = int(q["q"].split(":")[1][2:-1])
                l = sorted([x for x in LIVRES if x[3] == aid], key=lambda x: -x[10])
            else:
                l = chercher(q.get("q", ""))
            return self.envoyer(200, {"docs": [doc_recherche(x) for x in l[: int(q.get("limit", 20))]], "numFound": len(l)})
        m = re.fullmatch(r"/ol/works/OL(\d+)W(\.json|/ratings\.json|/bookshelves\.json|/editions\.json)", p)
        if m:
            l = next((x for x in LIVRES if x[0] == int(m.group(1))), None)
            if not l:
                return self.envoyer(404, {})
            i, t, tfr, aid, au, an, pg, sj, nm, nn, lec, env = l
            if m.group(2) == ".json":
                return self.envoyer(200, {"title": t, "description": {"value": f"An English description of {t}."}, "subjects": sj,
                                          "subject_places": ["Arrakis"] if i == 1001 else [], "covers": [9000 + i] if i != 1024 else [],
                                          "authors": [{"author": {"key": f"/authors/OL{aid}A"}}], "first_publish_date": str(an)})
            if m.group(2) == "/ratings.json":
                return self.envoyer(200, {"summary": {"average": nm, "count": nn}, "counts": {"5": nn // 2, "4": nn // 3}})
            if m.group(2) == "/bookshelves.json":
                return self.envoyer(200, {"counts": {"want_to_read": env, "currently_reading": 10, "already_read": lec}})
            return self.envoyer(200, {"entries": [{"title": t, "number_of_pages": pg + 12, "languages": [{"key": "/languages/eng"}], "isbn_13": [f"978000{i}"]},
                                                  {"title": tfr, "number_of_pages": pg, "languages": [{"key": "/languages/fre"}], "isbn_13": [f"978222{i}"],
                                                   "publishers": ["Folio"], "covers": [9000 + i] if i != 1024 else []}]})
        m = re.fullmatch(r"/ol/authors/OL(\d+)A\.json", p)
        if m:
            a = int(m.group(1))
            return self.envoyer(200 if a in AUTEURS else 404, {"name": AUTEURS.get(a, ""), "bio": f"Biographie de {AUTEURS.get(a, '')}.", "birth_date": "1920"})
        if p == "/ol/trending/weekly.json":
            return self.envoyer(200, {"works": [doc_recherche(x) for x in LIVRES[10:16]]})
        if p == "/gb/volumes":
            qq = q.get("q", "")
            m = re.search(r"isbn:978222(\d+)", qq)
            l = next((x for x in LIVRES if m and x[0] == int(m.group(1))), None)
            if not l:
                return self.envoyer(200, {"totalItems": 0})
            return self.envoyer(200, {"items": [{"volumeInfo": {"title": l[2], "language": "fr", "description": f"Un résumé en français de <b>{l[2]}</b>.",
                                                                "pageCount": l[6], "categories": ["Fiction"], "averageRating": 4.0, "ratingsCount": 30}}]})
        if p == "/wd":
            qq = q.get("query", "")
            if '"Prix Goncourt"' in qq:
                b = [{"oeuvre": {"value": "http://www.wikidata.org/entity/Q1"}, "oeuvreLabel": {"value": "L'Anomalie"}, "auteurLabel": {"value": "Hervé Le Tellier"}, "annee": {"value": "2020"}, "ol": {"value": "OL1011W"}},
                     {"oeuvre": {"value": "http://www.wikidata.org/entity/Q2"}, "oeuvreLabel": {"value": "Chanson douce"}, "auteurLabel": {"value": "Leïla Slimani"}, "annee": {"value": "2016"}, "ol": {"value": "OL1012W"}},
                     {"oeuvre": {"value": "http://www.wikidata.org/entity/Q3"}, "oeuvreLabel": {"value": "Les Furtifs"}, "auteurLabel": {"value": "Alain Damasio"}, "annee": {"value": "1999"}}]
            elif '"Hugo Award for Best Novel"' in qq:
                b = [{"oeuvre": {"value": "http://www.wikidata.org/entity/Q4"}, "oeuvreLabel": {"value": "Dune"}, "auteurLabel": {"value": "Frank Herbert"}, "annee": {"value": "1966"}, "ol": {"value": "OL1001W"}},
                     {"oeuvre": {"value": "http://www.wikidata.org/entity/Q5"}, "oeuvreLabel": {"value": "Neuromancien"}, "auteurLabel": {"value": "William Gibson"}, "annee": {"value": "1985"}, "ol": {"value": "OL1009W"}}]
            elif 'wdt:P648 "OL1001W"' in qq:
                b = [{"prixLabel": {"value": "prix Hugo du meilleur roman"}, "annee": {"value": "1966"}}, {"prixLabel": {"value": "prix Nebula du meilleur roman"}, "annee": {"value": "1965"}}]
            else:
                b = []
            return self.envoyer(200, {"results": {"bindings": b}})
        self.envoyer(404, {})


def demarrer(port):
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s

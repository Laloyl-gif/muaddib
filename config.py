"""Muad'Dib : réglages fixes et emplacements des fichiers.

Tout ce qui t'appartient (profil, caches, réglages de cet appareil) est dans donnees/ : une mise à jour du code ne
l'efface jamais. Sur Android, l'application donne ce dossier par la variable MUADDIB_DONNEES.
"""
import os

RACINE = os.path.dirname(os.path.abspath(__file__))


def version_disque():
    """La version du code sur le disque (elle change quand on publie pendant que Muad'Dib tourne)."""
    try:
        return open(os.path.join(RACINE, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        return VERSION


VERSION = open(os.path.join(RACINE, "VERSION"), encoding="utf-8").read().strip()
APP = "muaddib"
NOM = "Muad'Dib"
WEB = os.path.join(RACINE, "web")
DONNEES = os.environ.get("MUADDIB_DONNEES") or os.path.join(RACINE, "donnees")
CACHE = os.path.join(DONNEES, "cache")
PORT = int(os.environ.get("MUADDIB_PORT") or 8742)

# Adresses des services (remplaçables pour les tests hors ligne). Aucune clé n'est nécessaire : Hardcover est en option.
OPENLIBRARY = os.environ.get("MUADDIB_OPENLIBRARY") or "https://openlibrary.org"
COUVERTURES = os.environ.get("MUADDIB_COUVERTURES") or "https://covers.openlibrary.org"
GOOGLE_BOOKS = os.environ.get("MUADDIB_GOOGLE_BOOKS") or "https://www.googleapis.com/books/v1"
HARDCOVER = os.environ.get("MUADDIB_HARDCOVER") or "https://api.hardcover.app/v1/graphql"
WIKIDATA = os.environ.get("MUADDIB_WIKIDATA") or "https://query.wikidata.org/sparql"
API_GITHUB = os.environ.get("MUADDIB_GITHUB") or "https://api.github.com"
NTFY = os.environ.get("MUADDIB_NTFY") or "https://ntfy.sh"
USER_AGENT = "MuadDib/1.0 (lecture personnelle ; github.com/Laloyl-gif/MuadDib)"

# Lecture : vitesse par défaut (pages par heure, un roman de poche courant) et mots par page
VITESSE_DEFAUT = 40
NOTE_PRIOR = (3.8, 12)              # note moyenne d'un livre (sur 5) et son poids, pour les livres peu notés

# Les grandes familles de livres, reconnues dans les sujets Open Library / Google Books (anglais et français).
# (clé, libellé, motifs)
GENRES = [
    ("sf", "Science-fiction", ("sciencefiction", "sci-fi", "space opera", "dystopi", "cyberpunk", "time travel", "voyage dans le temps", "robots")),
    ("fantasy", "Fantasy", ("fantasy", "fantasy fiction", "magic", "magie", "dragons", "wizards", "sorcier")),
    ("policier", "Policier", ("detective", "mystery", "policier", "crime", "murder", "meurtre", "enquête", "polar", "noir fiction")),
    ("thriller", "Thriller", ("thriller", "suspense", "espionage", "espionnage", "spy")),
    ("horreur", "Horreur", ("horror", "horreur", "ghost", "fantôme", "vampire", "épouvante")),
    ("romance", "Romance", ("romance", "love stories", "histoires d'amour", "sentimental")),
    ("classique", "Classique", ("classic", "classique", "classics", "literary classics")),
    ("litterature", "Littérature", ("literary fiction", "littérature", "roman", "fiction, general", "psychological fiction", "domestic fiction")),
    ("historique", "Roman historique", ("historical fiction", "roman historique", "fiction, historical")),
    ("aventure", "Aventure", ("adventure", "aventure", "sea stories", "voyages")),
    ("humour", "Humour", ("humor", "humour", "humorous", "satire", "comic")),
    ("poesie", "Poésie", ("poetry", "poésie", "poems", "poèmes")),
    ("theatre", "Théâtre", ("drama", "théâtre", "plays", "pièces")),
    ("bd", "BD et romans graphiques", ("comic books", "graphic novels", "bandes dessinées", "bande dessinée", "manga", "comics")),
    ("jeunesse", "Jeunesse", ("juvenile", "children", "jeunesse", "young adult", "ya fiction", "enfants")),
    ("philosophie", "Philosophie", ("philosophy", "philosophie", "ethics", "éthique")),
    ("histoire", "Histoire", ("history", "histoire", "world war", "guerre mondiale")),
    ("biographie", "Biographie et mémoires", ("biography", "biographie", "autobiography", "memoir", "mémoires")),
    ("essai", "Essai", ("essays", "essai", "essais", "social science", "sciences sociales", "political science", "economics", "économie")),
    ("sciences", "Sciences", ("science", "sciences", "physics", "physique", "biology", "biologie", "astronomy", "mathematics")),
    ("developpement", "Développement personnel", ("self-help", "développement personnel", "psychology", "psychologie", "happiness")),
    ("nouvelles", "Nouvelles", ("short stories", "nouvelles", "short story")),
    ("guerre", "Guerre", ("war", "guerre", "military")),
]
# difficulté de lecture : ce qui la fait monter (+) ou descendre (-) d'après les sujets
DIFFICULTE_SUJETS = {"philosophie": 1.0, "poesie": 0.6, "classique": 0.6, "essai": 0.4, "sciences": 0.5, "theatre": 0.2,
                     "jeunesse": -1.0, "bd": -1.2, "romance": -0.5, "thriller": -0.5, "policier": -0.3, "humour": -0.3,
                     "horreur": -0.3, "developpement": -0.4}
NIVEAUX_DIFFICULTE = {1: "Très accessible", 2: "Accessible", 3: "Demande de l'attention", 4: "Exigeant", 5: "Ardu"}

# Prix littéraires (Wikidata) : cérémonie puis catégorie. (code, libellé, [noms Wikidata, anglais et français])
CEREMONIES = [
    ("france", "Grands prix français", [
        ("goncourt", "Prix Goncourt", ["Prix Goncourt"]),
        ("renaudot", "Prix Renaudot", ["Prix Renaudot"]),
        ("femina", "Prix Femina", ["Prix Femina"]),
        ("medicis", "Prix Médicis", ["Prix Médicis"]),
        ("interallie", "Prix Interallié", ["Prix Interallié"]),
        ("goncourt_lyceens", "Goncourt des lycéens", ["Prix Goncourt des lycéens", "Prix Goncourt des Lycéens", "Goncourt des lycéens"]),
        ("academie", "Grand prix du roman de l'Académie française", ["Grand Prix du roman de l'Académie française", "Grand prix du roman de l'Académie française"]),
        ("libraires", "Prix des libraires", ["Prix des libraires"]),
    ]),
    ("anglo", "Monde anglophone", [
        ("booker", "Booker Prize", ["Booker Prize", "Man Booker Prize", "prix Booker"]),
        ("booker_inter", "International Booker", ["International Booker Prize", "Man Booker International Prize"]),
        ("pulitzer", "Pulitzer (fiction)", ["Pulitzer Prize for Fiction", "prix Pulitzer de la fiction"]),
        ("nba", "National Book Award (fiction)", ["National Book Award for Fiction"]),
        ("womens", "Women's Prize for Fiction", ["Women's Prize for Fiction", "Orange Prize for Fiction"]),
    ]),
    ("imaginaire", "Imaginaire", [
        ("hugo", "Hugo (roman)", ["Hugo Award for Best Novel", "prix Hugo du meilleur roman"]),
        ("nebula", "Nebula (roman)", ["Nebula Award for Best Novel", "prix Nebula du meilleur roman"]),
        ("locus_sf", "Locus (roman de SF)", ["Locus Award for Best Science Fiction Novel"]),
        ("clarke", "Arthur C. Clarke", ["Arthur C. Clarke Award", "prix Arthur-C.-Clarke"]),
        ("gpi", "Grand prix de l'Imaginaire (roman)", ["Grand Prix de l'Imaginaire", "Grand prix de l'Imaginaire"]),
    ]),
    ("polar", "Polar", [
        ("edgar", "Edgar (meilleur roman)", ["Edgar Allan Poe Award for Best Novel", "Edgar Award for Best Novel"]),
        ("gplp", "Grand prix de littérature policière", ["Grand prix de littérature policière"]),
        ("dagger", "Gold Dagger", ["Gold Dagger", "CWA Gold Dagger"]),
    ]),
]
PRIX = {}
for _c, _n, _l in CEREMONIES:
    for _k, _lib, _noms in _l:
        PRIX[_k] = (_lib, _noms, _c)

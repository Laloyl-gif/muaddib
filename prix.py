"""Les prix littéraires (Wikidata) : Goncourt, Booker, Hugo… Chaque lauréat est relié à son œuvre Open Library quand
Wikidata la connaît (identifiant P648) ; sinon on la retrouve par le titre et l'auteur au moment de l'ouvrir."""
import hashlib
import os
import time

import config
from reseau import HorsLigne, requete
from stockage import ecrire_json, lire_json

DOSSIER = os.path.join(config.CACHE, "wikidata")


def _sparql(q, ttl=30 * 86400):
    f = os.path.join(DOSSIER, hashlib.sha1(q.encode()).hexdigest() + ".json")
    c = lire_json(f)
    if c and time.time() - c["t"] < ttl:
        return c["d"]
    try:
        d = requete(config.WIKIDATA, params={"query": q, "format": "json"}, entetes={"Accept": "application/sparql-results+json",
                                                                                    "User-Agent": config.USER_AGENT}, delai=40)
    except HorsLigne:
        if c:
            return c["d"]
        raise
    lignes = [{k: v.get("value") for k, v in b.items()} for b in d.get("results", {}).get("bindings", [])]
    ecrire_json(f, {"t": time.time(), "d": lignes})
    return lignes


def ceremonies():
    return [{"code": c, "nom": n, "prix": [{"code": k, "nom": lib} for k, lib, _ in l]} for c, n, l in config.CEREMONIES]


def palmares(code):
    """{code, nom, livres: [{cle?, titre, auteurs, annee}]} : les livres primés, du plus récent au plus ancien."""
    libelle, noms, _c = config.PRIX[code]
    valeurs = " ".join(f'"{n}"@{lg}' for n in [x.replace('"', '\\"') for x in noms] for lg in ("en", "fr"))
    q = f"""SELECT DISTINCT ?oeuvre ?oeuvreLabel ?auteurLabel ?annee ?ol WHERE {{
  VALUES ?nom {{ {valeurs} }}
  ?prix rdfs:label|skos:altLabel ?nom .
  {{ ?oeuvre p:P166 ?st . ?st ps:P166 ?prix . }} UNION {{ ?qui p:P166 ?st . ?st ps:P166 ?prix ; pq:P1686 ?oeuvre . }}
  OPTIONAL {{ ?st pq:P585 ?date . BIND(YEAR(?date) AS ?annee) }}
  OPTIONAL {{ ?oeuvre wdt:P50 ?auteur }}
  OPTIONAL {{ ?oeuvre wdt:P648 ?ol }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "fr,en" . }}
}}"""
    res = {}
    for l in _sparql(q):
        qid = (l.get("oeuvre") or "").split("/")[-1]
        titre = l.get("oeuvreLabel") or ""
        if not qid or not titre or titre.startswith("Q"):
            continue
        e = res.setdefault(qid, {"qid": qid, "titre": titre, "auteurs": [], "annee": None, "cle": None})
        a = int(l["annee"]) if l.get("annee") else None
        if a and (not e["annee"] or a < e["annee"]):
            e["annee"] = a
        au = l.get("auteurLabel")
        if au and not au.startswith("Q") and au not in e["auteurs"]:
            e["auteurs"].append(au)
        ol = l.get("ol") or ""
        if ol.endswith("W") and not e["cle"]:
            e["cle"] = "b:" + ol
    livres = sorted(res.values(), key=lambda x: -(x["annee"] or 0))
    return {"code": code, "nom": libelle, "livres": livres}


def prix_oeuvre(titre_ou_cle):
    """Les prix reçus par une œuvre Open Library (par son identifiant P648)."""
    ol = titre_ou_cle.split(":", 1)[-1]
    q = f"""SELECT ?prixLabel ?annee WHERE {{
  ?o wdt:P648 "{ol}" . ?o p:P166 ?st . ?st ps:P166 ?prix .
  OPTIONAL {{ ?st pq:P585 ?d . BIND(YEAR(?d) AS ?annee) }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "fr,en" . }}
}}"""
    vus, res = set(), []
    for l in _sparql(q):
        p = l.get("prixLabel") or ""
        if p and not p.startswith("Q") and p not in vus:
            vus.add(p)
            res.append({"prix": p, "annee": int(l["annee"]) if l.get("annee") else None})
    return sorted(res, key=lambda x: x["annee"] or 0)

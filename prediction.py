"""La note prédite : ce que tu mettrais à un livre que tu n'as pas lu.

On part de la note des lecteurs (Open Library, Google Books, Hardcover), corrigée par ta façon de noter (plus sévère
ou plus généreux, plus ou moins d'accord avec le public), puis on ajoute ce que tes notes disent de tes goûts : les
auteurs, les genres, les thèmes, l'époque, la longueur, la difficulté. Chaque goût est « tiré vers zéro » tant qu'il
repose sur peu de livres (un seul livre aimé d'un auteur ne fait pas encore un auteur fétiche). Viennent ensuite tes
amis (selon leur accord avec toi), puis tes priorités et tes envies du moment, que tu règles toi-même.
Pensé pour quelques dizaines de livres : simple, lisible, et chaque ligne du calcul est expliquée sur la fiche.
"""
import math
import re
import time

import config
import livres

# (poids, nombre de livres pour une confiance de 50 %)
FAMILLES = {"auteur": (1.0, 1.5), "genre": (0.7, 4.0), "sujet": (0.45, 4.0), "decennie": (0.4, 4.0),
            "longueur": (0.35, 5.0), "difficulte": (0.35, 5.0)}
LIB = {"auteur": "l'auteur", "genre": "le genre", "sujet": "les thèmes", "decennie": "l'époque", "longueur": "la longueur",
       "difficulte": "la difficulté"}
SUJETS_VIDES = ("fiction", "accessible book", "protected daisy", "in library", "open library", "large type", "lending library",
                "nyt:", "new york times", "reviewed", "general", "english", "french", "translations", "readers", "textbooks",
                "long now manual", "staff picks", "award", "american", "british", "roman", "literature", "littérature")
AMORTI_ECART, AMORTI_PART, AMORTI_POIDS = 3.0, 0.2, 0.3
CONTRASTE = 1.15
PRIO_UNITE, PRIO_PLAFOND, ENVIE_MAX = 0.25, 1.2, 0.8
SUIVIS_K, SUIVIS_FORCE, SUIVIS_PLAFOND = 3.0, 0.45, 0.5


def sujets_utiles(m):
    res = []
    for s in m.get("sj") or []:
        x = livres.sans_accents(s).strip()
        if len(x) < 3 or len(x) > 40 or any(v in x for v in SUJETS_VIDES) or re.search(r"\d{4}", x):
            continue
        res.append(x)
    return list(dict.fromkeys(res))[:12]


def longueur(pg):
    if not pg:
        return None
    return "court" if pg < 200 else "moyen" if pg < 400 else "long" if pg < 700 else "pave"


LONGUEURS = {"court": "moins de 200 pages", "moyen": "200 à 400 pages", "long": "400 à 700 pages", "pave": "plus de 700 pages"}


def traits(m):
    """[(famille, id)] : ce qui, dans un livre, dit quelque chose de tes goûts."""
    t = [("auteur", a) for a in (m.get("aid") or [])[:3]]
    t += [("genre", g) for g in (m.get("g") or [])]
    t += [("sujet", s) for s in sujets_utiles(m)]
    if m.get("a"):
        t.append(("decennie", str(int(m["a"]) // 10 * 10) if m["a"] >= 1900 else "avant 1900"))
    lg = longueur(m.get("pg") or m.get("pgfr"))
    if lg:
        t.append(("longueur", lg))
    d = m.get("diff") or livres.difficulte(m)["v"]
    t.append(("difficulte", str(int(round(d)))))
    return t


def _ressemblance(m, e):
    g1, g2 = set(m.get("g") or []), set(e.get("g") or [])
    s1, s2 = set(sujets_utiles(m)), set(e.get("sj") or [])
    jg = len(g1 & g2) / len(g1 | g2) if g1 | g2 else 0.0
    js = min(1.0, 3.0 * len(s1 & s2) / max(1, len(s2))) if s2 else 0.0
    au = 1.0 if set(m.get("aid") or []) & set(e.get("aid") or []) else 0.0
    dec = 1.0 if m.get("a") and e.get("a") and int(m["a"]) // 10 == int(e["a"]) // 10 else 0.0
    return 0.45 * jg + 0.3 * js + 0.15 * au + 0.1 * dec


class Modele:
    def __init__(self, notes, metas, amis=None, metas_ext=None, priorites=None, envies=None, contraste=None):
        self.metas = metas
        self.metas_ext = metas_ext or {}
        self.priorites = priorites if isinstance(priorites, dict) else {}
        self.envies = [e for e in envies or [] if isinstance(e, dict)]
        self.contraste = float(contraste or CONTRASTE)
        self.livres = [(c, float(n), metas[c]) for c, n in notes.items() if n is not None and metas.get(c)]
        self.n = len(self.livres)
        self.cles = [c for c, _, _ in self.livres]
        self.y = [n for _, n, _ in self.livres]
        self.note_de = dict(zip(self.cles, self.y))
        self.mu = sum(self.y) / self.n if self.n else 7.0
        self.effets, self.pente, self.pub_moy, self.mae, self.mae_base, self.loo = {}, 0.0, 7.0, None, None, {}
        self.amis, self.suivis = {}, {}
        if self.n < 3:
            return
        pubs = [livres.note_publique(m)[0] for _, _, m in self.livres]
        avec = [i for i in range(self.n) if pubs[i] is not None]
        self.pub_moy = sum(pubs[i] for i in avec) / len(avec) if avec else self.mu
        self.pubs = pubs
        self.tr = [traits(m) for _, _, m in self.livres]
        tous = list(range(self.n))
        self.pente, self.effets = self._apprendre(tous)
        # validation : chaque livre prédit sans sa propre note
        err, err_b = [], []
        for i in (tous if self.n <= 150 else tous[::math.ceil(self.n / 150)]):
            app = [j for j in tous if j != i]
            pente, eff = self._apprendre(app)
            p = self._somme(self.livres[i][2], pente, eff, self.tr[i])[0]
            self.loo[self.cles[i]] = round(self._borner(self._etirer(p)), 1)
            err.append(abs(self.loo[self.cles[i]] - self.y[i]))
            err_b.append(abs(self._base(pubs[i], pente) - self.y[i]))
        self.mae, self.mae_base = sum(err) / len(err), sum(err_b) / len(err_b)
        self.amis = self._amis(amis or {})
        self.suivis = self._gouts_suivis()

    # ---- apprentissage
    def _base(self, pub, pente):
        return self.mu + pente * (pub - self.pub_moy) if pub is not None else self.mu

    def _apprendre(self, idx):
        # 1. ta façon de suivre le public (pente tirée vers 0,6 avec peu de livres)
        num = den = 0.0
        for i in idx:
            if self.pubs[i] is not None:
                x = self.pubs[i] - self.pub_moy
                num += x * (self.y[i] - self.mu)
                den += x * x
        pente = max(0.0, min(1.4, (num + 0.6 * 6.0) / (den + 6.0)))
        r = {i: self.y[i] - self._base(self.pubs[i], pente) for i in idx}
        # 2. les goûts, famille par famille (les auteurs d'abord, le reste sur ce qu'ils laissent)
        effets = {}
        for ordre in (("auteur",), ("genre",), ("sujet",), ("decennie", "longueur", "difficulte")):
            par = {}
            for i in idx:
                for f, v in self.tr[i]:
                    if f in ordre:
                        par.setdefault((f, v), []).append(i)
            for t, l in par.items():
                amort = self._amortis(l)
                w = [amort.get(i, 1.0) for i in l]
                K = FAMILLES[t[0]][1]
                e = sum(wi * r[i] for wi, i in zip(w, l)) / (sum(w) + K)
                if abs(e) >= 0.02:
                    effets[t] = (e, len(l), sum(self.y[i] for i in l) / len(l), len(amort))
            for i in idx:
                r[i] -= self._effet_famille(self.tr[i], effets, ordre)
        return pente, effets

    def _amortis(self, l):
        """Une note très basse isolée (3 points sous ta note du milieu pour ce trait, et au plus 1 livre sur 5) ne fait
        pas chuter tout le trait : elle compte à 30 %."""
        if len(l) < 5:
            return {}
        ys = sorted(self.y[i] for i in l)
        med = ys[len(ys) // 2]
        bas = [i for i in l if self.y[i] <= med - AMORTI_ECART]
        if not bas or len(bas) > max(1, int(AMORTI_PART * len(l))):
            return {}
        return {i: AMORTI_POIDS for i in bas}

    def _effet_famille(self, tr, effets, familles, detail=None):
        tot = 0.0
        for fam in familles:
            vals = [(v, effets[(f, v)]) for f, v in tr if f == fam and (f, v) in effets]
            if not vals:
                continue
            # plusieurs auteurs / genres / thèmes : leur moyenne (le plus marqué compte un peu plus)
            moy = sum(e[0] for _, e in vals) / len(vals)
            fort = max(vals, key=lambda x: abs(x[1][0]))[1][0]
            c = FAMILLES[fam][0] * (0.6 * moy + 0.4 * fort)
            tot += c
            if detail is not None:
                detail.append({"famille": fam, "c": round(c, 3), "traits": [{"id": v, "effet": round(e[0], 2), "n": e[1], "ta_moy": round(e[2], 1),
                                                                                "amortis": e[3]} for v, e in sorted(vals, key=lambda x: -abs(x[1][0]))[:6]]})
        return tot

    def _somme(self, m, pente, effets, tr=None, detail=False):
        tr = tr if tr is not None else traits(m)
        pub = livres.note_publique(m)[0]
        base = self._base(pub, pente)
        lignes = [] if detail else None
        gouts = self._effet_famille(tr, effets, ("auteur",), lignes) + self._effet_famille(tr, effets, ("genre", "sujet", "decennie", "longueur", "difficulte"), lignes)
        return base + gouts, base, pub, lignes

    def _etirer(self, v):
        return self.mu + self.contraste * (v - self.mu)

    @staticmethod
    def _borner(v):
        return max(1.0, min(10.0, v))

    # ---- amis et suivis
    def _amis(self, amis):
        res = {}
        for a, e in amis.items():
            nts = e.get("notes") or {}
            com = [(c, nts[c]) for c in self.cles if c in nts]
            if len(com) < 3:
                continue
            moy = sum(nts.values()) / len(nts)
            sgg = sum((f - moy) ** 2 for _, f in com)
            sgr = sum((f - moy) * (self.note_de[c] - self.mu) for c, f in com)
            res[a] = {"nom": e.get("nom") or a, "moy": moy, "k": sgr / (sgg + 6.0), "n": len(com), "notes": nts}
        return res

    def _part_amis(self, cle, detail=False):
        parts = []
        for a, e in self.amis.items():
            f = e["notes"].get(cle)
            if f is None or e["k"] <= 0:
                continue
            w = e["n"] / (e["n"] + 6.0)
            parts.append((a, f, min(1.0, e["k"]) * (f - e["moy"]) * w))
        v = max(-1.2, min(1.2, sum(p[2] for p in parts)))
        if not detail:
            return v
        return v, [{"id": a, "nom": self.amis[a]["nom"], "note": f, "c": round(c, 2)} for a, f, c in parts]

    def _gouts_suivis(self):
        """Ce que tes amis qui te ressemblent pensent d'un genre ou d'un thème, même pour des livres qu'ils n'ont pas
        notés ici : celui qui pense comme toi et adore la SF fait monter la SF."""
        acc = {}
        for a, e in self.amis.items():
            if e["k"] <= 0.05:
                continue
            k = min(1.0, e["k"]) * e["n"] / (e["n"] + 10.0)
            for c, f in e["notes"].items():
                m = self.metas.get(c) or self.metas_ext.get(c)
                if not m:
                    continue
                for t in [("genre", g) for g in m.get("g") or []] + [("sujet", s) for s in sujets_utiles(m)[:6]]:
                    x = acc.setdefault(t, [0.0, 0.0, 0])
                    x[0] += k * (f - e["moy"])
                    x[1] += k
                    x[2] += 1
        return {t: (sd / (sk + SUIVIS_K), n) for t, (sd, sk, n) in acc.items() if n >= 3}

    def _part_suivis(self, m):
        if not self.suivis:
            return 0.0, []
        parts = [(t,) + self.suivis[t] for t in [("genre", g) for g in m.get("g") or []] + [("sujet", s) for s in sujets_utiles(m)[:6]] if t in self.suivis]
        if not parts:
            return 0.0, []
        w = [n / (n + 8.0) for _, _, n in parts]
        v = sum(wi * p[1] for wi, p in zip(w, parts)) / (sum(w) + 0.5)
        return max(-SUIVIS_PLAFOND, min(SUIVIS_PLAFOND, SUIVIS_FORCE * v)), [{"famille": t[0], "id": t[1], "ecart": round(e, 2), "n": n} for t, e, n in parts[:6]]

    # ---- priorités et envies
    def _priorites(self, m, cle=None):
        P, lignes = self.priorites, []
        F = max(0.2, min(2.0, float(P.get("force") or 5) / 5.0)) * PRIO_UNITE
        pub, npub = livres.note_publique(m)
        an = m.get("a")
        pg = m.get("pg") or m.get("pgfr") or 0
        lecteurs = (m.get("lec") or 0) + (m.get("envie") or 0)
        if P.get("originalite"):
            o = 0.6 * (1.0 if lecteurs < 300 else 0.6 if lecteurs < 2000 else 0.2 if lecteurs < 10000 else 0.0)
            o += 0.4 * min(1.0, len([s for s in sujets_utiles(m) if s not in self._sujets_vus()]) / 4.0)
            if o > 0.3:
                lignes.append(("originalite", "Originalité", 2.2 * F * (o - 0.3)))
        if P.get("pepites") and pub is not None and pub >= 7.4 and lecteurs < 3000:
            lignes.append(("pepites", "Pépite peu connue", F * (1.0 + min(1.0, pub - 7.4))))
        if P.get("accessibles") and (m.get("diff") or livres.difficulte(m)["v"]) <= 2.5:
            lignes.append(("accessibles", "Facile à lire", 2 * F))
        if P.get("courts") and 0 < pg <= 250:
            lignes.append(("courts", "Court (250 pages au plus)", 2 * F))
        if P.get("classiques") and an and an < 1950:
            lignes.append(("classiques", "Classique (avant 1950)", 2 * F))
        if P.get("recents") and an and an >= time.localtime().tm_year - 3:
            lignes.append(("recents", "Récent", 2 * F))
        if an and str(int(an) // 10 * 10) in {str(x) for x in P.get("decennies") or []}:
            lignes.append(("decennies", f"Années {str(int(an) // 10 * 10)[2:]}", 2 * F))
        choix = {str(x) if str(x).startswith("g:") else "s:" + livres.sans_accents(str(x)[2:]).strip() for x in P.get("themes") or []}
        if choix:
            eux = {"g:" + g for g in m.get("g") or []} | {"s:" + s for s in sujets_utiles(m)}
            n = len(choix & eux)
            if n:
                lignes.append(("themes", "Thème choisi" if n == 1 else f"{n} thèmes choisis", 2 * F * min(1.5, 1 + 0.5 * (n - 1))))
        tot = sum(v for _, _, v in lignes)
        plafond = PRIO_PLAFOND * F / PRIO_UNITE
        if tot > plafond:
            lignes = [(k, l, v * plafond / tot) for k, l, v in lignes]
            tot = plafond
        meilleur, quoi = 0.0, None
        for e in self.envies:
            if cle and e.get("cle") == cle:
                continue
            s = _ressemblance(m, e)
            if s > meilleur:
                meilleur, quoi = s, e
        if meilleur >= 0.25:
            v = ENVIE_MAX * min(1.0, (meilleur - 0.15) / 0.6)
            lignes.append(("envie", f"Tu cherches des livres comme « {quoi.get('t') or 'celui-ci'} »", v))
            tot += v
        return tot, [{"id": k, "lib": l, "c": round(v, 3)} for k, l, v in lignes if abs(v) >= 0.005]

    def _sujets_vus(self):
        s = getattr(self, "_sv", None)
        if s is None:
            s = self._sv = {x for _, _, m in self.livres for x in sujets_utiles(m)}
        return s

    # ---- la prédiction
    def predire(self, m, cle=None, detail=False):
        cle = cle or m.get("k")
        if self.n < 3:
            pub = livres.note_publique(m)[0]
            p = self._borner((pub if pub is not None else self.mu) + self._priorites(m, cle)[0])
            return {"pred": round(p, 1), "peu": self.n, "pourquoi": []} if detail else round(p, 1)
        somme, base, pub, lignes = self._somme(m, self.pente, self.effets, detail=detail)
        p0 = self._borner(self._etirer(somme))
        am = self._part_amis(cle) if cle else 0.0
        su, su_parts = self._part_suivis(m)
        pr, pr_parts = self._priorites(m, cle)
        p = self._borner(p0 + am + su + pr)
        if not detail:
            return round(p, 1)
        pourquoi = [{"famille": "public", "c": round(base - self.mu, 3), "public": pub, "pub_moy": round(self.pub_moy, 2), "pente": round(self.pente, 2),
                     "ta_moy": round(self.mu, 2)}] + (lignes or [])
        etire = p0 - somme
        if abs(etire) >= 0.02:
            pourquoi.append({"famille": "contraste", "c": round(etire, 3), "facteur": self.contraste})
        if abs(am) >= 0.01:
            pourquoi.append({"famille": "amis", "c": round(am, 3), "amis": self._part_amis(cle, detail=True)[1]})
        if abs(su) >= 0.01:
            pourquoi.append({"famille": "suivis", "c": round(su, 3), "types": su_parts})
        if abs(pr) >= 0.01:
            pourquoi.append({"famille": "priorites", "c": round(pr, 3), "parts": pr_parts})
        return {"pred": round(p, 1), "base": round(base, 2), "ta_moy": round(self.mu, 2), "public": pub, "npublic": livres.note_publique(m)[1],
                "pourquoi": pourquoi, "fiabilite": self.fiabilite(m), "mae": round(self.mae, 2) if self.mae is not None else None}

    def fiabilite(self, m):
        """Faible / moyenne / bonne : combien de tes livres ressemblent à celui-ci, et est-il noté par assez de lecteurs."""
        tr = traits(m)
        connus = sum(1 for t in tr if t in self.effets)
        npub = livres.note_publique(m)[1]
        s = min(1.0, connus / 4.0) * 0.6 + min(1.0, npub / 50.0) * 0.4
        return "bonne" if s >= 0.6 else "moyenne" if s >= 0.3 else "faible"

    def resume(self):
        return {"n": self.n, "ta_moy": round(self.mu, 2), "pente": round(self.pente, 2), "mae": round(self.mae, 2) if self.mae is not None else None,
                "mae_base": round(self.mae_base, 2) if self.mae_base is not None else None, "amis": len(self.amis),
                "gouts": sorted([{"famille": f, "id": v, "effet": round(e[0], 2), "n": e[1]} for (f, v), e in self.effets.items() if e[1] >= 2],
                                key=lambda x: -abs(x["effet"]) * math.sqrt(x["n"]))[:30]}

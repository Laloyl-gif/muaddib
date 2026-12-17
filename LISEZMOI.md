# Muad'Dib

Ton journal de lecture : ce que tu lis, ce que tu en as pensé, et ce que tu devrais lire ensuite.
Même principe que Silencio, mais pour les livres. Python seul, sans module à installer, sur PC (Windows, Linux, Mac) et
sur Android.

## Ce que fait Muad'Dib

- **Fiche de chaque livre** :
  - titre français et titre original, auteur, année ;
  - pages et **temps de lecture**, calculé à ta vitesse ;
  - **difficulté** (de « Très accessible » à « Ardu ») ;
  - note des lecteurs (Open Library, Google Books, Hardcover si tu as une clé) et nombre de lecteurs ;
  - résumé en français quand il existe ;
  - genres et thèmes, palmarès, ce qu'en pensent tes amis, autres livres du même auteur ;
  - **ta note prédite**, avec « Pourquoi ? ».
- **Lire** :
  - « Je commence » ;
  - « J'en suis où » (page, pourcentage, date de fin estimée à ton rythme) ;
  - « J'ai fini » (dates, note, coup de cœur, format, temps passé, difficulté ressentie, avis) ;
  - « J'arrête » (abandon, la page est gardée).
- **Pile à lire (PAL)** rangée par ta note prédite : la prochaine lecture idéale est en haut.
- **Découvrir** :
  - Pour toi ;
  - Pour reprendre la lecture (courts, faciles, très aimés) ;
  - Pépites (peu connus, adorés) ;
  - Tes auteurs ;
  - Aimés par tes amis ;
  - Classiques ;
  - En ce moment ;
  - Explorer par genre ;
  - Prix littéraires (Goncourt, Renaudot, Femina, Médicis, Booker, Pulitzer, Hugo, Nebula, polars…) : la famille de prix, puis le prix.
- **Note prédite** :
  - apprise sur tes notes (auteurs, genres, thèmes, époque, longueur, difficulté) et l'avis de tes amis ;
  - une note très basse isolée est amortie ;
  - tu peux régler des **priorités** (faciles à lire, courts, pépites, originalité, classiques, récents, thèmes, époques) ;
  - « Je cherche des livres dans ce genre » sur une fiche fait monter ce qui lui ressemble.
- **Stats** :
  - livres, pages, heures de lecture, note moyenne, jours par livre, abandons ;
  - année par année ou mois par mois ;
  - **frise des années de parution** (touche une année pour voir ses livres) ;
  - genres, auteurs, notes, longueur, difficulté, formats.
- **Journal**, **listes** (classées ou non), **objectif de l'année** (livres ou pages, avec où tu devrais en être),
  **amis**, **import** Goodreads / StoryGraph / tableur, **export**.

Les données viennent d'Open Library (fiches, couvertures, notes et lecteurs), de Google Books (résumés et éditions
françaises) et de Wikidata (prix). Tout est gardé sur l'appareil, couvertures comprises : une fiche déjà vue s'ouvre hors ligne.

## Installation

### 1. Mettre Muad'Dib sur GitHub (une fois)

Sur github.com, crée un dépôt **public** nommé `MuadDib`. Sur le PC, dézippe `muaddib.zip` dans un dossier
`muaddib` (par exemple sur le Bureau), puis double-clique `outils\premiere_publication.bat` et colle l'adresse du dépôt.

### 2. Sur le PC (Windows)

Double-clique **installer.bat** dans le dossier `muaddib` : le raccourci « Muad'Dib » arrive sur le bureau. Il met
Muad'Dib à jour à chaque lancement.

**Linux (Mint, Ubuntu, Debian…)** : dans un terminal,
`git clone https://github.com/Laloyl-gif/MuadDib.git ~/MuadDib && sh ~/MuadDib/installer.sh`.

### 3. Sur le téléphone (Android)

GitHub construit l'application tout seul (onglet Actions du dépôt, quelques minutes). Ensuite, sur le téléphone, ouvre
`https://github.com/Laloyl-gif/MuadDib/releases/download/application/muaddib.apk`, installe-le, puis **Se connecter**.

### 4. Compte et amis

Réglages › Compte et amis :

1. Colle le dépôt (`Laloyl-gif/MuadDib`) et un jeton GitHub qui a le droit d'écrire dans ce dépôt (Contents : Read and write).
2. Crée ton compte : tes lectures te suivent sur tous tes appareils.
3. Amis › « Inviter quelqu'un » donne un code à envoyer.

### 5. Publier une nouvelle version

Glisse le `muaddib.zip` reçu, sans le dézipper, sur `outils\publier_version.bat`.

## Pour les curieux

- `livres.py` : Open Library, Google Books, Hardcover ; genres, difficulté, temps de lecture, note des lecteurs.
- `prix.py` : les prix littéraires (Wikidata).
- `prediction.py` : la note prédite.
- `stockage.py`, `synchro.py`, `compte.py`, `cercle.py` : ton profil, la synchronisation GitHub, le compte, les amis (repris de Silencio).
- `serveur.py` : l'API et les couvertures ; `web/` : la page.
- Tests sans Internet : `python tests/test_unitaires.py` et `python tests/test_interface.py`.

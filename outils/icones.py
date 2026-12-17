"""Fabrique toutes les icônes de Muad'Dib (web, PC, Android) à partir d'un seul dessin.

L'œil bleu de l'épice (« bleu dans le bleu », les yeux de l'Ibad) ; dans la pupille, la seconde lune, et sur la lune
l'ombre de Muad'Dib, la souris du désert. Dessin dans un carré de 100 × 100 ; pour Android (icône adaptative), le
fond déborde de 25 unités de chaque côté. Utilise rsvg-convert (librsvg) et Pillow : python outils/icones.py
"""
import io
import os
import subprocess

from PIL import Image

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SOURIS = """<ellipse cx="30" cy="30" rx="8.5" ry="9.5" transform="rotate(-25 30 30)"/>
<ellipse cx="38" cy="20.5" rx="5" ry="4.2" transform="rotate(15 38 20.5)"/>
<path d="M41 19.5 Q45.5 21 44.6 22.6 Q42.5 24 39.5 23.6 Z"/>
<ellipse cx="35.3" cy="13.8" rx="1.9" ry="4.8" transform="rotate(-18 35.3 13.8)"/>
<ellipse cx="27" cy="35" rx="6" ry="5" transform="rotate(-10 27 35)"/>
<path d="M25 38.5 L38 39.6 Q39 40.6 37.6 41.2 L24 40.6 Z"/>
<path d="M35.5 28 Q38.5 30 38 32 L36.8 32.2 Q36.5 30.6 34.5 29.6 Z"/>
<path d="M23 37 Q12 41 7 36 Q3.5 32.5 4.2 27.5 L5.2 27.6 Q5 32 8.4 35 Q12.5 38.6 22.5 35.2 Z"/>
<ellipse cx="4.6" cy="25.6" rx="1.6" ry="2.8" transform="rotate(-15 4.6 25.6)"/>"""
CONTOUR = "M5 50 Q50 8 95 50 Q50 92 5 50 Z"
DEFS = f"""<defs>
  <radialGradient id="iris" cx=".5" cy=".5" r=".5"><stop offset=".55" stop-color="#1c43b8"/><stop offset=".85" stop-color="#3f7dff"/><stop offset="1" stop-color="#9cbfff"/></radialGradient>
  <radialGradient id="blanc" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="#1f3f90"/><stop offset="1" stop-color="#0c1a42"/></radialGradient>
  <clipPath id="oeil"><path d="{CONTOUR}"/></clipPath>
</defs>"""
OEIL = f"""<path d="{CONTOUR}" fill="url(#blanc)"/>
<g clip-path="url(#oeil)">
  <circle cx="50" cy="50" r="27" fill="url(#iris)"/>
  <g stroke="#d6e4ff" stroke-opacity=".2" stroke-width=".7"><path d="M50 23v6M50 71v6M23 50h6M71 50h6M30.9 30.9l4.2 4.2M64.9 64.9l4.2 4.2M69.1 30.9l-4.2 4.2M35.1 64.9l-4.2 4.2"/></g>
  <circle cx="50" cy="50" r="16" fill="#05070d"/>
  <circle cx="50" cy="50" r="11.5" fill="#efe2c4"/>
  <g transform="translate(39.6 40.4) scale(.42)" fill="#05070d">{SOURIS}</g>
</g>
<path d="{CONTOUR}" fill="none" stroke="#f4f3ef" stroke-width="2.6" stroke-linejoin="round"/>"""


def svg(vue, contenu, fond=True, coins=None):
    x, y, w, h = vue
    f = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#121212"{f" rx={chr(34)}{coins}{chr(34)}" if coins else ""}/>' if fond else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}">{DEFS}{f}{contenu}</svg>'


def rendre(code, taille):
    png = subprocess.run(["rsvg-convert", "-w", str(taille), "-h", str(taille)], input=code.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert("RGBA")


def main():
    carre = svg((0, 0, 100, 100), OEIL, coins=2)
    with open(os.path.join(RACINE, "web", "icone.svg"), "w", encoding="utf-8") as f:
        f.write(carre)
    with open(os.path.join(RACINE, "web", "oeil.svg"), "w", encoding="utf-8") as f:       # sans fond (dans la page)
        f.write(svg((3, 20, 94, 60), OEIL, fond=False))
    for chemin, taille in [("web/icone.png", 512), ("web/icone-512.png", 512), ("web/icone-192.png", 192),
                           ("android/app/src/main/res/drawable/icone.png", 256),
                           ("android/app/src/main/res/mipmap-xhdpi/ic_lanceur.png", 96),
                           ("android/app/src/main/res/mipmap-xxhdpi/ic_lanceur.png", 144),
                           ("android/app/src/main/res/mipmap-xxxhdpi/ic_lanceur.png", 192)]:
        rendre(carre, taille).save(os.path.join(RACINE, chemin))
    rendre(carre, 256).save(os.path.join(RACINE, "web", "icone.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    vue = (-25, -25, 150, 150)
    rendre(svg(vue, ""), 432).convert("RGB").save(os.path.join(RACINE, "android/app/src/main/res/drawable-nodpi/ic_fond.png"))
    rendre(svg(vue, OEIL, fond=False), 432).save(os.path.join(RACINE, "android/app/src/main/res/drawable-nodpi/ic_premier_plan.png"))


if __name__ == "__main__":
    main()

"""Fabrique la bannière animée du profil : deux mains et un nom en 3D qui tourne, en ASCII.

    python intro.py chemin/vers/python_ASCII.py     (les mains viennent de ce fichier)

Écrit intro-clair.svg et intro-sombre.svg à côté de ce script. Demande numpy et Pillow.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

NOM = "HADI"
IMAGES = 80              # images pour un demi-tour (le nom se lit des deux côtés)
DUREE = 5.6              # durée d'un demi-tour, en secondes
POLICE = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
MONO = "/System/Library/Fonts/Menlo.ttc"

# Une unité = un point du dessin d'origine. Un caractère couvre 1,2 x 2,4 unités.
GAUCHE, DROITE, HAUT, BAS = 34, 488, 28, 103     # partie de l'image qu'on garde
PX = 5                                           # précision interne : pixels par unité
CW, CH = 6, 12                                   # un caractère, en pixels internes
COLS, ROWS = (DROITE - GAUCHE) * PX // CW, (BAS - HAUT) * PX // CH
W, H = COLS * CW, ROWS * CH
CX, CY = (262 - GAUCHE) * PX, H / 2 - 4

rgb = lambda *c: np.array(c, float) / 255
THEMES = {
    "sombre": {"peau": [rgb(74, 42, 30), rgb(146, 92, 62), rgb(212, 156, 112), rgb(250, 212, 170), rgb(255, 243, 224)],
               "face": [rgb(112, 70, 10), rgb(190, 130, 24), rgb(244, 190, 52), rgb(255, 222, 116), rgb(255, 250, 226)],
               "tranche": [rgb(70, 36, 8), rgb(130, 74, 14), rgb(188, 116, 26), rgb(228, 160, 56), rgb(255, 214, 130)]},
    "clair": {"peau": [rgb(58, 28, 18), rgb(110, 62, 40), rgb(160, 100, 68), rgb(194, 136, 98), rgb(212, 164, 128)],
              "face": [rgb(92, 56, 4), rgb(146, 94, 6), rgb(190, 130, 10), rgb(214, 156, 28), rgb(232, 184, 72)],
              "tranche": [rgb(62, 32, 4), rgb(100, 56, 6), rgb(140, 84, 10), rgb(172, 110, 22), rgb(196, 138, 50)]},
}
NIVEAUX = 11             # nuances par matière


# ---------- caractères ----------
def glyphes():
    """Chaque caractère réduit à 3 x 6 zones, pour choisir celui qui ressemble le plus au dessin."""
    police = ImageFont.truetype(MONO, 200, index=1)
    pas = police.getlength("0")
    noms, formes = [], []
    for c in (chr(i) for i in range(33, 127)):
        if c in "&<>\"'\\`":
            continue
        im = Image.new("L", (int(pas), int(pas * 2)))
        ImageDraw.Draw(im).text((0, pas * 1.5), c, font=police, fill=255, anchor="ls")
        noms.append(c)
        formes.append(np.asarray(im.resize((3, 6), Image.BOX), float).ravel() / 255)
    formes = np.array(formes)
    return np.array(noms), formes / np.percentile(formes.mean(1), 97)


NOMS, FORMES = glyphes()


def blocs(a, n, m):
    """Moyenne de l'image a par zones, rangées par caractère : (ROWS, COLS, n*m)."""
    a = a.reshape(ROWS * n, CH // n, COLS * m, CW // m).mean((1, 3))
    return a.reshape(ROWS, n, COLS, m).transpose(0, 2, 1, 3).reshape(ROWS, COLS, n * m)


def en_caracteres(alpha, lum, matiere, theme):
    """Rend {classe de couleur: [(x, y, caractère), ...]}."""
    couvert = blocs(alpha, 6, 3)
    clarte = blocs(alpha * lum, 6, 3)
    plein = couvert.mean(2)
    l = clarte.mean(2) / np.maximum(plein, 1e-6)
    if theme == "sombre":
        cible = 0.27 * couvert + 0.86 * clarte
    else:
        cible = 1.08 * couvert - 0.64 * clarte
    ou = np.argwhere(plein > 0.10)
    if not len(ou):
        return {}
    c = cible[ou[:, 0], ou[:, 1]]
    # ressemblance de forme, plus ressemblance de densité
    ecart = ((c[:, None] - FORMES[None]) ** 2).mean(2) + 2.2 * (c.mean(1)[:, None] - FORMES.mean(1)[None]) ** 2
    # entre caractères presque aussi bons, on varie selon la position : pas de grandes plages identiques
    grain = np.random.default_rng(3).random((ROWS * COLS, len(NOMS)))[ou[:, 0] * COLS + ou[:, 1]]
    choix = NOMS[(ecart * (1 + 0.55 * grain) + 0.012 * grain).argmin(1)]
    sorte = np.round(blocs(alpha * matiere, 1, 1)[..., 0] / np.maximum(plein, 1e-6)).astype(int)
    niveau = np.clip(np.round(l * (NIVEAUX - 1)), 0, NIVEAUX - 1).astype(int)
    sortie = {}
    for (j, i), ch in zip(ou, choix):
        sortie.setdefault("pft"[sorte[j, i]] + format(niveau[j, i], "x"), []).append((i * 3, j * 6 + 5, ch))
    return sortie


# ---------- les mains ----------
def flou(a, r):
    if r <= 0:
        return a
    k = np.exp(-np.arange(-3 * r, 3 * r + 1) ** 2 / (2 * r * r))
    k /= k.sum()
    for axe in (0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), axe, a)
    return a


def main(dessin, x0, y0):
    n = max(map(len, dessin))
    v = np.array([[int(c, 16) if c != " " else 0 for c in ligne.ljust(n)] for ligne in dessin], float)
    v = np.pad(v, 4)
    masque = (v > 0).astype(float)
    grand = lambda a: np.asarray(Image.fromarray(a.astype("float32")).resize((a.shape[1] * PX, a.shape[0] * PX), Image.BICUBIC), float)
    m = flou(grand(masque), 3)
    val = flou(grand(v), 2) / np.maximum(flou(grand(masque), 2), 0.08)
    alpha = np.clip((m - 0.42) * 6, 0, 1)
    l = np.clip((val - 1) / 14, 0, 1)
    l = np.clip(l + 1.1 * (l - flou(l, 9)), 0, 1)               # les plis et les phalanges ressortent
    l = np.clip(0.13 + 0.87 * l ** 1.05, 0, 1)
    A, L = np.zeros((H, W)), np.zeros((H, W))
    ox, oy = (x0 - 4 - GAUCHE) * PX, (72 + y0 - 4 - HAUT) * PX
    ys, xs = np.arange(H) - oy, np.arange(W) - ox
    oky, okx = (ys >= 0) & (ys < alpha.shape[0]), (xs >= 0) & (xs < alpha.shape[1])
    A[np.ix_(oky, okx)] = alpha[np.ix_(ys[oky], xs[okx])]
    L[np.ix_(oky, okx)] = l[np.ix_(ys[oky], xs[okx])]
    return A, L


# ---------- le nom ----------
def construire_nom(hauteur=36.0, epaisseur=7.0, rond=2.2):
    """Le nom en volume : des points avec leur position, leur normale et leur matière."""
    q = 5                                                        # points par unité
    police = ImageFont.truetype(POLICE, 400)
    g, h, d, b = police.getbbox(NOM)
    ech = hauteur * q / (b - h)
    im = Image.new("L", (d - g + 40, b - h + 40))
    ImageDraw.Draw(im).text((20 - g, 20 - h), NOM, font=police, fill=255)
    im = im.resize((round(im.width * ech), round(im.height * ech)), Image.LANCZOS)
    m = np.pad(np.asarray(im) > 127, 3)
    R = int(rond * q) + 1
    dist, vx, vy = np.full(m.shape, 99.0), np.zeros(m.shape), np.zeros(m.shape)
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            r = np.hypot(dx, dy)
            if 0 < r <= R:
                mieux = ~np.roll(m, (-dy, -dx), (0, 1)) & (r < dist)
                dist[mieux], vx[mieux], vy[mieux] = r, dx / r, dy / r
    vx, vy = flou(vx, 1), flou(vy, 1)
    y, x = np.nonzero(m)
    k = np.clip(1 - (dist[y, x] - 1) / (rond * q), 0, 1)
    X, Y = (x - m.shape[1] / 2) / q, (y - m.shape[0] / 2) / q
    nz = np.sqrt(1 - k * k)
    Z = epaisseur - rond * (1 - nz)
    faces = np.stack([X, Y, -Z, vx[y, x] * k, vy[y, x] * k, -nz, np.ones_like(X)], 1)
    dos = faces * [1, 1, -1, 1, 1, -1, 1]
    au_bord = dist[y, x] <= 1.5
    zs = np.arange(-(epaisseur - rond), epaisseur - rond, 1 / q)
    b = faces[au_bord]
    cotes = np.repeat(b, len(zs), 0)
    cotes[:, 2] = np.tile(zs, len(b))
    cotes[:, 5] = 0
    cotes[:, 6] = 2
    p = np.concatenate([faces, dos, cotes])
    p[:, 3:6] /= np.maximum(np.linalg.norm(p[:, 3:6], axis=1, keepdims=True), 1e-6)
    return p


unite = lambda *v: np.array(v) / np.linalg.norm(v)
LAMPE, CONTRE = unite(-0.45, -0.62, -0.64), unite(0.85, -0.10, 0.25)
CAMERA = 330.0


def dessiner_nom(p, angle):
    c, s = np.cos(angle), np.sin(angle)
    x, z = p[:, 0] * c + p[:, 2] * s, p[:, 2] * c - p[:, 0] * s
    n = np.stack([p[:, 3] * c + p[:, 5] * s, p[:, 4], p[:, 5] * c - p[:, 3] * s], 1)
    pres = CAMERA / (CAMERA + z)
    vue = np.stack([x, p[:, 1], z + CAMERA], 1)
    vue /= np.linalg.norm(vue, axis=1, keepdims=True)
    face = (n * vue).sum(1)
    vu = face < 0.05
    x, z, n, vue, face, pres, y, mat = x[vu], z[vu], n[vu], vue[vu], -face[vu], pres[vu], p[vu, 1], p[vu, 6]
    # métal poli : lumière diffuse, reflet d'un studio, éclat, liseré
    refl = vue + 2 * face[:, None] * n
    marche = lambda a, b, t: (lambda u: u * u * (3 - 2 * u))(np.clip((t - a) / (b - a), 0, 1))
    ciel = 0.18 + 0.52 * marche(-0.25, 0.75, -refl[:, 1]) + 0.55 * marche(0.80, 0.97, refl @ unite(-0.5, -0.25, -0.83))
    diffus = np.clip(n @ LAMPE, 0, 1)
    eclat = np.clip(refl @ LAMPE, 0, 1) ** 26
    lisere = np.clip(1 - face, 0, 1) ** 3 * np.clip(n @ CONTRE + 0.35, 0, 1)
    l = 0.10 + 0.42 * diffus + 0.40 * ciel + 0.55 * eclat + 0.35 * lisere
    l = np.clip(l * (1 - 0.0045 * z), 0, 1)
    px, py = np.round(CX + x * pres * PX).astype(int), np.round(CY + y * pres * PX).astype(int)
    prof, L, M = np.full(W * H, 1e9), np.zeros(W * H), np.zeros(W * H)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        qx, qy = px + dx, py + dy
        ok = (qx >= 0) & (qx < W) & (qy >= 0) & (qy < H)
        i, zz = qy[ok] * W + qx[ok], z[ok]
        ordre = np.argsort(-zz, kind="stable")                   # le plus proche écrit en dernier
        i, zz = i[ordre], zz[ordre]
        t = np.full(W * H, 1e9)
        t[i], v = zz, np.zeros((2, W * H))
        v[0][i], v[1][i] = l[ok][ordre], mat[ok][ordre]
        devant = t < prof
        prof[devant], L[devant], M[devant] = t[devant], v[0][devant], v[1][devant]
    return (prof < 1e9).astype(float).reshape(H, W), L.reshape(H, W), M.reshape(H, W)


# ---------- le SVG ----------
def textes(cellules):
    o = []
    for classe, pts in sorted(cellules.items()):
        if pts:
            o.append(f'<text class="{classe}" x="{" ".join(str(p[0]) for p in pts)}" '
                     f'y="{" ".join(str(p[1]) for p in pts)}">{"".join(p[2] for p in pts)}</text>')
    return "".join(o)


def couleurs(theme):
    o = []
    for lettre, matiere in zip("pft", ("peau", "face", "tranche")):
        tons = THEMES[theme][matiere]
        for i in range(NIVEAUX):
            k = i / (NIVEAUX - 1) * (len(tons) - 1)
            a = min(int(k), len(tons) - 2)
            c = tons[a] + (tons[a + 1] - tons[a]) * (k - a)
            o.append(f".{lettre}{i:x}{{fill:#{''.join(f'{round(255 * v):02x}' for v in c)}}}")
    return "".join(o)


def svg(theme, mains, images):
    l, h = COLS * 3, ROWS * 6
    n = len(images)
    bande = "".join(f'<g transform="translate(0 {i * h})">{textes(en_caracteres(*im, theme))}</g>' for i, im in enumerate(images))
    gauche, droite = (textes(en_caracteres(a, lum, np.zeros_like(a), theme)) for a, lum in mains)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {l} {h}" width="{l}" height="{h}" role="img">'
            f'<title>Deux mains se tendent vers le nom {NOM}, qui tourne en 3D</title><style>'
            "text{font:bold 5.4px ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono','Liberation Mono',monospace}"
            f"{couleurs(theme)}"
            f".n{{animation:n {DUREE}s steps({n}) infinite}}@keyframes n{{to{{transform:translateY(-{n * h}px)}}}}"
            ".g,.d{animation:g 3.5s cubic-bezier(.45,0,.55,1) infinite alternate}.d{animation-name:d}"
            "@keyframes g{to{transform:translate(-16px,2px)}}@keyframes d{to{transform:translate(16px,-2px)}}"
            "@media(prefers-reduced-motion:reduce){.n,.g,.d{animation:none}}"
            '</style><linearGradient id="f"><stop offset="0" stop-color="#000"/><stop offset=".13" stop-color="#fff"/>'
            '<stop offset=".87" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
            f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{l}" height="{h}"><path fill="url(#f)" d="M0 0h{l}v{h}H0z"/></mask>'
            f'<g mask="url(#m)"><g class="g">{gauche}</g><g class="d">{droite}</g></g><g class="n">{bande}</g></svg>\n')


def preparer(source):
    spec = importlib.util.spec_from_file_location("mains", source)
    code = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code)
    mains = [main(code.LEFT_HAND, 0, -30), main(code.RIGHT_HAND, 341, -36)]
    volume = construire_nom()
    # un demi-tour, de profil à profil : le nom ne se lit jamais à l'envers. On commence de face.
    angles = [((i / IMAGES + 0.5) % 1 - 0.5) * np.pi for i in range(IMAGES)]
    return mains, [dessiner_nom(volume, a) for a in angles]


if __name__ == "__main__":
    mains, images = preparer(sys.argv[1])
    for theme in THEMES:
        f = Path(__file__).with_name(f"intro-{theme}.svg")
        f.write_text(svg(theme, mains, images), encoding="utf-8")
        print(f.name, f.stat().st_size // 1024, "Ko")

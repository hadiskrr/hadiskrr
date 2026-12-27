"""Dessine la carte de statistiques du profil, en thème clair et en thème sombre."""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

PSEUDO = "hadiskrr"
# Dépôts à ne pas compter : "Projet" contient des commits générés automatiquement.
IGNORES = {"Projet"}

PARIS = ZoneInfo("Europe/Paris")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.",
               "août", "sept.", "oct.", "nov.", "déc."]

THEMES = {
    "clair": {"fond": "#ffffff", "bord": "#d1d9e0", "texte": "#1f2328", "doux": "#59636e",
              "autres": "#8c959f", "Python": "#257de0", "HTML": "#f47230", "JavaScript": "#00b894",
              "CSS": "#f2a600", "Java": "#ee7fac", "C": "#008a17", "C++": "#6a4ce2"},
    "sombre": {"fond": "#0d1117", "bord": "#3d444d", "texte": "#f0f6fc", "doux": "#9198a1",
               "autres": "#656c76", "Python": "#338ced", "HTML": "#e76624", "JavaScript": "#00a888",
               "CSS": "#d28e05", "Java": "#e24d8b", "C": "#0aac23", "C++": "#9887ef"},
}
LANGAGES = ["Python", "HTML", "JavaScript", "CSS", "Java", "C", "C++"]


def api(chemin):
    entetes = {"Accept": "application/vnd.github+json", "User-Agent": "stats-profil"}
    if os.environ.get("GITHUB_TOKEN"):
        entetes["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    requete = urllib.request.Request("https://api.github.com" + chemin, headers=entetes)
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return json.load(reponse)


def pages(chemin):
    page = 1
    while True:
        lot = api(f"{chemin}&per_page=100&page={page}")
        yield from lot
        if len(lot) < 100:
            return
        page += 1


def collecter(maintenant):
    depots = [d for d in pages(f"/users/{PSEUDO}/repos?type=owner")
              if not d["fork"] and d["name"] not in IGNORES]
    # Du premier jour du mois, onze mois plus tôt, jusqu'à aujourd'hui : douze barres.
    mois = [((maintenant.year * 12 + maintenant.month - 1 - i) // 12,
             (maintenant.year * 12 + maintenant.month - 1 - i) % 12 + 1) for i in range(11, -1, -1)]
    debut = datetime(*mois[0], 1, tzinfo=PARIS)
    depuis = debut.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    dates, octets = [], {}
    for depot in depots:
        if depot["size"] == 0:
            continue
        base = f"/repos/{PSEUDO}/{depot['name']}"
        for commit in pages(f"{base}/commits?author={PSEUDO}&since={depuis}"):
            quand = datetime.fromisoformat(commit["commit"]["author"]["date"].replace("Z", "+00:00"))
            quand = quand.astimezone(PARIS)
            if debut <= quand <= maintenant + timedelta(days=1):
                dates.append(quand)
        for nom, taille in api(f"{base}/languages").items():
            cle = nom if nom in LANGAGES else "Autres"
            octets[cle] = octets.get(cle, 0) + taille

    return {
        "projets": sum(d["name"] != PSEUDO for d in depots),
        "commits": len(dates),
        "nb_langages": sum(n != "Autres" for n in octets),
        "dernier": max(dates, default=None),
        "mois": [(m, sum((d.year, d.month) == (a, m) for d in dates)) for a, m in mois],
        "langages": [(n, octets[n]) for n in LANGAGES + ["Autres"] if octets.get(n)],
    }


def dessiner(s, t, maintenant):
    L, H, M = 720, 440, 28
    utile = L - 2 * M
    o = []

    def texte(x, y, contenu, taille=13, couleur="doux", gras=400, ancre="start"):
        o.append(f'<text x="{x:.1f}" y="{y}" font-size="{taille}" font-weight="{gras}" '
                 f'fill="{t[couleur]}" text-anchor="{ancre}">{escape(str(contenu))}</text>')

    dernier = f'{s["dernier"].day} {MOIS_COURTS[s["dernier"].month - 1]}' if s["dernier"] else "aucun"
    chiffres = [(s["projets"], "projets publics"), (s["commits"], "commits en 12 mois"),
                (s["nb_langages"], "langages utilisés"), (dernier, "dernier commit")]
    for i, (valeur, nom) in enumerate(chiffres):
        x = M + i * utile / 4
        texte(x, 58, valeur, 30, "texte", 600)
        texte(x, 80, nom, 14)

    texte(M, 128, "Mes commits, mois par mois", 16, "texte", 600)
    bas, haut, large = 264, 96, 24
    pas = utile / 12
    maxi = max(n for _, n in s["mois"]) or 1
    for i, (m, n) in enumerate(s["mois"]):
        centre = M + pas * (i + .5)
        if n:
            h = max(4, haut * n / maxi)
            x = centre - large / 2
            o.append(f'<path fill="{t["Python"]}" d="M{x:.1f} {bas}v{-(h - 4):.1f}q0-4 4-4h{large - 8}q4 0 4 4v{h - 4:.1f}z"/>')
            texte(centre, round(bas - h - 7, 1), n, 13, "texte", 600, "middle")
        texte(centre, bas + 20, MOIS_COURTS[m - 1], 13, ancre="middle")
    o.append(f'<path stroke="{t["bord"]}" d="M{M} {bas + .5}h{utile}"/>')

    texte(M, 330, "Les langages que j'écris le plus", 16, "texte", 600)
    total = sum(n for _, n in s["langages"]) or 1
    couleur = lambda nom: t.get(nom, t["autres"])
    dispo = utile - 2 * (len(s["langages"]) - 1)
    o.append(f'<clipPath id="b"><rect x="{M}" y="346" width="{utile}" height="10" rx="5"/></clipPath><g clip-path="url(#b)">')
    x = M
    for nom, n in s["langages"]:
        w = dispo * n / total
        o.append(f'<rect x="{x:.1f}" y="346" width="{w:.1f}" height="10" fill="{couleur(nom)}"/>')
        x += w + 2
    o.append("</g>")
    colonne = utile / max(4, len(s["langages"]))
    for i, (nom, n) in enumerate(s["langages"]):
        x = M + i * colonne
        part = round(100 * n / total)
        o.append(f'<circle cx="{x + 5:.1f}" cy="379" r="5" fill="{couleur(nom)}"/>')
        texte(x + 16, 384, f"{nom} {part} %" if part else f"{nom} < 1 %", 13)

    texte(L - M, 420, f"Mis à jour le {maintenant.day} {MOIS[maintenant.month - 1]} "
          f"à {maintenant.hour} h {maintenant.minute:02d}", 12, ancre="end")

    resume = (f'{s["projets"]} projets publics, {s["commits"]} commits en 12 mois, '
              f'{s["nb_langages"]} langages, dernier commit : {dernier}.')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {L} {H}" width="{L}" height="{H}" role="img" '
            f'font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',\'Noto Sans\',Helvetica,Arial,sans-serif">'
            f'<title>Statistiques GitHub de {PSEUDO}</title><desc>{escape(resume)}</desc>'
            f'<rect x=".5" y=".5" width="{L - 1}" height="{H - 1}" rx="12" fill="{t["fond"]}" stroke="{t["bord"]}"/>'
            + "".join(o) + "</svg>\n")


def main():
    sortie = Path(sys.argv[1])
    sortie.mkdir(parents=True, exist_ok=True)
    maintenant = datetime.now(PARIS)
    stats = collecter(maintenant)
    for nom, theme in THEMES.items():
        (sortie / f"{nom}.svg").write_text(dessiner(stats, theme, maintenant), encoding="utf-8")
    print({**stats, "dernier": str(stats["dernier"])})


if __name__ == "__main__":
    main()

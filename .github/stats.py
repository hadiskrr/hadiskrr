"""Dessine la carte de statistiques du profil, sur fond transparent."""
import json
import os
import sys
import urllib.request
from datetime import date, datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

PSEUDO = "hadiskrr"

PARIS = ZoneInfo("Europe/Paris")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.",
               "août", "sept.", "oct.", "nov.", "déc."]

# Une seule carte pour tous les thèmes : ni blanc ni noir, des couleurs lisibles sur fond clair et sombre.
COULEURS = {"fort": "#2f81f7", "texte": "#757d87", "Python": "#338ced", "HTML": "#e76624",
            "JavaScript": "#00a888", "CSS": "#d28e05", "Java": "#e24d8b", "C": "#0aac23",
            "C++": "#9887ef", "Autres": "#757d87"}
LANGAGES = ["Python", "HTML", "JavaScript", "CSS", "Java", "C", "C++"]


REQUETE = """
query($pseudo: String!) {
  user(login: $pseudo) {
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes { isFork languages(first: 20) { edges { size node { name } } } }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def interroger():
    """Les mêmes chiffres que ceux affichés sur la page du profil."""
    corps = json.dumps({"query": REQUETE, "variables": {"pseudo": PSEUDO}}).encode()
    requete = urllib.request.Request("https://api.github.com/graphql", data=corps, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "stats-profil"})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        resultat = json.load(reponse)
    if resultat.get("errors"):
        sys.exit(f"GitHub a répondu : {resultat['errors']}")
    return resultat["data"]["user"]


def resumer(profil, maintenant):
    calendrier = profil["contributionsCollection"]["contributionCalendar"]
    jours = [(date.fromisoformat(j["date"]), j["contributionCount"])
             for semaine in calendrier["weeks"] for j in semaine["contributionDays"]]
    ici = maintenant.year * 12 + maintenant.month - 1
    mois = [((ici - i) // 12, (ici - i) % 12 + 1) for i in range(11, -1, -1)]
    octets = {}
    for depot in profil["repositories"]["nodes"]:
        for l in [] if depot["isFork"] else depot["languages"]["edges"]:
            nom = l["node"]["name"] if l["node"]["name"] in LANGAGES else "Autres"
            octets[nom] = octets.get(nom, 0) + l["size"]
    return {
        "depots": profil["repositories"]["totalCount"],
        "contributions": calendrier["totalContributions"],
        "nb_langages": sum(n != "Autres" for n in octets),
        "derniere": max((d for d, n in jours if n), default=None),
        "mois": [(m, sum(n for d, n in jours if (d.year, d.month) == (a, m))) for a, m in mois],
        "langages": [(n, octets[n]) for n in LANGAGES + ["Autres"] if octets.get(n)],
    }


def dessiner(s, maintenant):
    L, H, M = 720, 412, 2
    utile = L - 2 * M
    o = []

    def texte(x, y, contenu, taille=14, couleur="texte", gras=500, ancre="start"):
        o.append(f'<text x="{x:.1f}" y="{y}" font-size="{taille}" font-weight="{gras}" '
                 f'fill="{COULEURS[couleur]}" text-anchor="{ancre}">{escape(str(contenu))}</text>')

    derniere = f'{s["derniere"].day} {MOIS_COURTS[s["derniere"].month - 1]}' if s["derniere"] else "aucune"
    chiffres = [(s["contributions"], "contributions en un an"), (s["depots"], "dépôts publics"),
                (s["nb_langages"], "langages utilisés"), (derniere, "dernière contribution")]
    for i, (valeur, nom) in enumerate(chiffres):
        x = M + i * utile / 4
        texte(x, 34, valeur, 36, "fort", 700)
        texte(x, 57, nom, 14)

    texte(M, 108, "Mes contributions, mois par mois", 17, "texte", 700)
    bas, haut, large = 246, 96, 24
    pas = utile / 12
    maxi = max(n for _, n in s["mois"]) or 1
    for i, (m, n) in enumerate(s["mois"]):
        centre = M + pas * (i + .5)
        if n:
            h = max(4, haut * n / maxi)
            x = centre - large / 2
            o.append(f'<path fill="{COULEURS["Python"]}" d="M{x:.1f} {bas}v{-(h - 4):.1f}q0-4 4-4h{large - 8}q4 0 4 4v{h - 4:.1f}z"/>')
            texte(centre, round(bas - h - 7, 1), n, 14, "fort", 700, "middle")
        texte(centre, bas + 20, MOIS_COURTS[m - 1], 14, ancre="middle")
    o.append(f'<path stroke="{COULEURS["texte"]}" stroke-opacity=".4" d="M{M} {bas + .5}h{utile}"/>')

    texte(M, 312, "Les langages que j'écris le plus", 17, "texte", 700)
    total = sum(n for _, n in s["langages"]) or 1
    dispo = utile - 2 * (len(s["langages"]) - 1)
    o.append(f'<clipPath id="b"><rect x="{M}" y="328" width="{utile}" height="10" rx="5"/></clipPath><g clip-path="url(#b)">')
    x = M
    for nom, n in s["langages"]:
        w = dispo * n / total
        o.append(f'<rect x="{x:.1f}" y="328" width="{w:.1f}" height="10" fill="{COULEURS[nom]}"/>')
        x += w + 2
    o.append("</g>")
    colonne = utile / max(4, len(s["langages"]))
    for i, (nom, n) in enumerate(s["langages"]):
        x = M + i * colonne
        part = round(100 * n / total)
        o.append(f'<circle cx="{x + 5:.1f}" cy="361" r="5" fill="{COULEURS[nom]}"/>')
        texte(x + 16, 366, f"{nom} {part} %" if part else f"{nom} < 1 %", 14)

    texte(L - M, 402, f"Mis à jour le {maintenant.day} {MOIS[maintenant.month - 1]} "
          f"à {maintenant.hour} h {maintenant.minute:02d}", 12, ancre="end")

    resume = (f'{s["contributions"]} contributions en un an, {s["depots"]} dépôts publics, '
              f'{s["nb_langages"]} langages, dernière contribution : {derniere}')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {L} {H}" width="{L}" height="{H}" role="img" '
            f'font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',\'Noto Sans\',Helvetica,Arial,sans-serif">'
            f'<title>Statistiques GitHub de {PSEUDO}</title><desc>{escape(resume)}</desc>'
            + "".join(o) + "</svg>\n")


def main():
    sortie = Path(sys.argv[1])
    sortie.mkdir(parents=True, exist_ok=True)
    maintenant = datetime.now(PARIS)
    stats = resumer(interroger(), maintenant)
    (sortie / "stats.svg").write_text(dessiner(stats, maintenant), encoding="utf-8")
    print({**stats, "derniere": str(stats["derniere"])})


if __name__ == "__main__":
    main()

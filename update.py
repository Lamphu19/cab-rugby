import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

API_KEY = os.environ.get("RUGBY_API_KEY")

BASE_URL = "https://api.rugbyapi.com/v1"
COMPETITION_ID = "cp_1KQ4HZ9"  # Pro D2


def api_get(endpoint, params=None):
    if not API_KEY:
        raise RuntimeError("Secret RUGBY_API_KEY manquant")

    url = BASE_URL + endpoint

    if params:
        url += "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Accept": "application/json"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def est_brive(nom):
    nom = nom.lower()
    return "brive" in nom


def recuperer_saison():
    reponse = api_get(
        f"/competitions/{COMPETITION_ID}/seasons"
    )

    saisons = reponse.get("data", [])

    saison = next(
        (s for s in saisons if s.get("name") == "2026-27"),
        None
    )

    if not saison:
        raise RuntimeError("Saison 2026-2027 introuvable")

    return saison


def recuperer_classement(saison_id):
    reponse = api_get(
        f"/seasons/{saison_id}/standings"
    )

    classement = []

    for equipe in reponse.get("data", []):
        nom = equipe.get("team", {}).get("name", "")

        classement.append({
            "position": equipe.get("pos"),
            "nom": nom,
            "mj": equipe.get("p", 0),
            "v": equipe.get("w", 0),
            "n": equipe.get("d", 0),
            "d": equipe.get("l", 0),
            "bp": equipe.get("bp", 0),
            "points": equipe.get("pts", 0),
            "brive": est_brive(nom)
        })

    if not classement:
        raise RuntimeError("Classement vide")

    return classement


def convertir_match(match):
    domicile = match.get("home") or {}
    exterieur = match.get("away") or {}

    nom_dom = domicile.get("name", "")
    nom_ext = exterieur.get("name", "")

    score_dom = domicile.get("score")
    score_ext = exterieur.get("score")

    score = None

    if score_dom is not None and score_ext is not None:
        score = f"{score_dom} - {score_ext}"

    return {
        "id": match.get("id"),
        "date": match.get("date"),
        "horaire_utc": match.get("kickoff_utc"),
        "domicile": nom_dom,
        "exterieur": nom_ext,
        "score": score,
        "statut": match.get("status"),
        "brive": est_brive(nom_dom) or est_brive(nom_ext)
    }


def recuperer_resultats():
    reponse = api_get(
        "/results",
        {"competition": COMPETITION_ID}
    )

    matchs = [
        convertir_match(m)
        for m in reponse.get("data", [])
    ]

    return sorted(
        matchs,
        key=lambda m: m["date"] or "",
        reverse=True
    )


def recuperer_calendrier():
    reponse = api_get(
        "/fixtures",
        {
            "competition": COMPETITION_ID,
            "days": 60
        }
    )

    matchs = [
        convertir_match(m)
        for m in reponse.get("data", [])
    ]

    return sorted(
        matchs,
        key=lambda m: m["date"] or ""
    )

def fusionner_resultats(resultats_api):
    with open("historique.json", "r", encoding="utf-8") as f:
        historique = json.load(f)["resultats"]
 
    # Conserver les résultats historiques
    matchs = list(historique)
 
    # Éviter les doublons
    cles = {
        (m["date"], m["domicile"], m["exterieur"])
        for m in matchs
    }
 
    # Ajouter uniquement les nouveaux résultats
    derniere_date = max(m["date"] for m in historique)
 
    for match in resultats_api:
        date = match.get("date")
        cle = (
            date,
            match.get("domicile"),
            match.get("exterieur")
        )
 
        if (
            date
            and date > derniere_date
            and cle not in cles
            and match.get("score")
            and match.get("domicile")
            and match.get("exterieur")
        ):
            matchs.append(match)
            cles.add(cle)
 
    return sorted(
        matchs,
        key=lambda m: m["date"],
        reverse=True
    )


def main():
    print("Récupération des données Pro D2...")

    saison = recuperer_saison()
    print("Saison :", saison["name"])

    # Classement officiel 2026-2027
    with open("classement.json", "r", encoding="utf-8") as f:
        classement_officiel = json.load(f)

    classement = classement_officiel["classement"]
    print("Classement officiel chargé :", len(classement), "équipes")

    # Résultats avec historique
    resultats = fusionner_resultats(recuperer_resultats())

    # Matchs à venir
    calendrier = recuperer_calendrier()

    # Génération des données
    donnees = {
        "competition": "Pro D2",
        "saison": classement_officiel["saison"],
        "mise_a_jour": datetime.now(timezone.utc).isoformat(),
        "classement": classement,
        "resultats": resultats,
        "calendrier": calendrier,
        "actualites": []
    }

    with open("data.json", "w", encoding="utf-8") as fichier:
        json.dump(
            donnees,
            fichier,
            ensure_ascii=False,
            indent=2
        )

    print("data.json généré")
    print("Équipes :", len(classement))
    print("Résultats :", len(resultats))
    print("Matchs à venir :", len(calendrier))


if __name__ == "__main__":
    main()

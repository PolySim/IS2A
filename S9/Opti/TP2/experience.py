"""Compare ILS-First et ILS-Best sur les petites instances de sac à dos."""

import argparse
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from random import Random
from statistics import mean, median
from time import perf_counter_ns

from sac_a_dos import Statistiques, ils_best, ils_first, objectif


DOSSIER = Path(__file__).resolve().parent


def _echelle(nombres):
    decimales = max((-nombre.as_tuple().exponent for nombre in nombres), default=0)
    return 10 ** max(0, decimales)


def lire_instance(chemin):
    """Lit « n capacité » puis n lignes « valeur poids », sans changer l'ordre.

    Multiplie les poids et les valeurs par leurs échelles respectives pour
    travailler en entiers, y compris pour les décimales de f5.
    """
    entete, *lignes = chemin.read_text(encoding="utf-8").splitlines()
    n, capacite = entete.split()
    capacite = Decimal(capacite)
    paires = [tuple(map(Decimal, ligne.split())) for ligne in lignes if ligne.strip()]
    if len(paires) != int(n):
        raise ValueError(f"{chemin.name} : nombre d'objets incorrect")
    if capacite < 0 or any(poids < 0 or valeur < 0 for valeur, poids in paires):
        raise ValueError(f"{chemin.name} : capacité, poids et valeurs doivent être positifs ou nuls")
    echelle_poids = _echelle([capacite, *(poids for _, poids in paires)])
    echelle_valeur = _echelle([valeur for valeur, _ in paires])
    objets = [(int(v * echelle_valeur), int(p * echelle_poids), 0) for v, p in paires]
    return objets, int(capacite * echelle_poids), echelle_valeur


def optimum_exact(objets, capacite):
    """DP 0/1 : conserve le meilleur score pour chaque poids exact atteignable."""
    scores = {0: 0}
    for valeur, poids, _ in objets:
        # Lire uniquement les états précédents, pour ne pas réutiliser l'objet.
        suivants = scores.copy()
        for charge, score in scores.items():
            nouveau_poids = charge + poids
            if nouveau_poids <= capacite:
                suivants[nouveau_poids] = max(suivants.get(nouveau_poids, 0), score + valeur)
        scores = suivants
    return max(scores.values())


def comparer(objets, capacite, iterations, repetitions, optimum):
    resultats = {"First": [], "Best": []}
    strategies = [("First", ils_first), ("Best", ils_best)]
    for graine in range(repetitions):
        ordre = strategies if graine % 2 == 0 else reversed(strategies)
        for nom, ils in ordre:
            stats, rng = Statistiques(), Random(graine)
            debut = perf_counter_ns()
            solution = ils(objets, capacite, iterations, rng, stats)
            duree_us = (perf_counter_ns() - debut) / 1_000
            score = objectif(solution, capacite)
            if not 0 <= score <= optimum:
                raise RuntimeError(f"ILS-{nom} : score incohérent ({score})")
            resultats[nom].append((score, stats.voisins_evalues, duree_us))
    return resultats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=100,
                        help="nombre de perturbations par essai (défaut : 100)")
    parser.add_argument("--repetitions", type=int, default=30,
                        help="nombre de graines par instance (défaut : 30)")
    args = parser.parse_args()
    if args.iterations < 0 or args.repetitions < 1:
        parser.error("il faut des itérations >= 0 et des répétitions >= 1")

    print(f"{args.repetitions} graines (0 à {args.repetitions - 1}), "
          f"{args.iterations} perturbations par essai.\n")
    print("| Instance | Optimum exact | ILS | Écart moyen (%) | Optimum atteint | "
          "Voisins médians | Temps médian (µs) |")
    print("|---|---:|---|---:|---:|---:|---:|")
    instances = sorted((DOSSIER / "instances").glob("f*_l-d_kp_*"),
                       key=lambda chemin: int(chemin.name.split("_")[0][1:]))
    if not instances:
        raise RuntimeError("Aucune instance dans TP2/instances")
    for chemin in instances:
        objets, capacite, echelle = lire_instance(chemin)
        optimum = optimum_exact(objets, capacite)
        exact = Decimal(optimum) / echelle
        publie = Decimal((DOSSIER / "optimums" / chemin.name).read_text().strip())
        if exact.quantize(publie, rounding=ROUND_HALF_UP) != publie:
            raise ValueError(f"{chemin.name} : optimum exact {exact} != référence {publie}")
        for nom, essais in comparer(objets, capacite, args.iterations, args.repetitions, optimum).items():
            scores, voisins, temps = zip(*essais)
            ecart = 100 * (optimum - mean(scores)) / optimum if optimum else 0
            succes = scores.count(optimum)
            print(f"| {chemin.name.split('_')[0]} | {exact} | {nom} | {ecart:.3f} | "
                  f"{succes}/{len(scores)} | {median(voisins):g} | {median(temps):.1f} |")


if __name__ == "__main__":
    main()

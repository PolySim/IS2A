"""Sac à dos 0/1 : recherche locale et recherche locale itérée."""


class Statistiques:
    def __init__(self):
        self.voisins_evalues = 0


def _totaux(x):
    valeur_totale = poids_total = 0
    for valeur, poids, bit in x:
        valeur_totale += valeur * bit
        poids_total += poids * bit
    return valeur_totale, poids_total


def objectif(x, capacite):
    """Renvoie la valeur de x, ou -inf si x dépasse la capacité."""
    valeur, poids = _totaux(x)
    return valeur if poids <= capacite else float("-inf")


def bit_flip(x, i):
    """Inverse sur place le bit d'indice i."""
    if not 0 <= i < len(x):
        raise IndexError("L'indice du bit doit être compris entre 0 et N-1")
    valeur, poids, bit = x[i]
    x[i] = (valeur, poids, 1 - bit)


def solution_initiale(objets):
    """Renvoie les objets dans leur ordre d'origine, tous désélectionnés."""
    return [(valeur, poids, 0) for valeur, poids, _ in objets]


def _voisin_ameliorant(x, capacite, stats, *, premier):
    valeur_totale, poids_total = _totaux(x)
    meilleur_score = valeur_totale if poids_total <= capacite else float("-inf")
    meilleur_indice = None
    for i, (valeur, poids, bit) in enumerate(x):
        if stats is not None:
            stats.voisins_evalues += 1
        sens = 1 - 2 * bit  # +1 pour un ajout, -1 pour un retrait
        if poids_total + sens * poids > capacite:
            continue
        score = valeur_totale + sens * valeur
        if score > meilleur_score:
            meilleur_score = score
            meilleur_indice = i
            if premier:
                break

    if meilleur_indice is None:
        return x
    voisin = x.copy()
    bit_flip(voisin, meilleur_indice)
    return voisin


def premier_voisin(x, capacite, stats=None):
    """Renvoie le premier voisin strictement meilleur, dans l'ordre de x."""
    return _voisin_ameliorant(x, capacite, stats, premier=True)


def meilleur_voisin(x, capacite, stats=None):
    """Renvoie le meilleur voisin strictement meilleur (premier en cas d'égalité)."""
    return _voisin_ameliorant(x, capacite, stats, premier=False)


def hill_climbing(x, capacite, explorer, stats=None):
    """Part de la solution admissible x et s'arrête à un optimum local."""
    while True:
        suivant = explorer(x, capacite, stats)
        if suivant == x:
            return x
        x = suivant


def _perturber(x, capacite, rng):
    perturbe = x.copy()
    for i in rng.sample(range(len(x)), min(2, len(x))):
        bit_flip(perturbe, i)

    poids_total = sum(poids * bit for _, poids, bit in perturbe)
    if poids_total > capacite:
        selectionnes = [i for i, (_, _, bit) in enumerate(perturbe) if bit]
        while poids_total > capacite:
            i = rng.choice(selectionnes)
            selectionnes.remove(i)
            poids_total -= perturbe[i][1]
            bit_flip(perturbe, i)
    return perturbe


def _ils(objets, capacite, iterations, rng, explorer, stats):
    courant = hill_climbing(solution_initiale(objets), capacite, explorer, stats)
    score_courant = objectif(courant, capacite)
    for _ in range(iterations):
        depart = _perturber(courant, capacite, rng)
        candidat = hill_climbing(depart, capacite, explorer, stats)
        score = objectif(candidat, capacite)
        if score > score_courant:
            courant, score_courant = candidat, score
    return courant


def ils_first(objets, capacite, iterations, rng, stats=None):
    """ILS à départ vide, avec First et une capacité non négative."""
    return _ils(objets, capacite, iterations, rng, premier_voisin, stats)


def ils_best(objets, capacite, iterations, rng, stats=None):
    """ILS à départ vide, avec Best et une capacité non négative."""
    return _ils(objets, capacite, iterations, rng, meilleur_voisin, stats)

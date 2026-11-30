def objectif(x, capacite):
    """X : (valeur, poids, résultat)"""
    poids_total = sum(poids * resultat for _, poids, resultat in x)
    if poids_total > capacite:
        return float("-inf")
    return sum(valeur * resultat for valeur, _, resultat in x)


def bit_flip(x, i):
    """Inverse sur place le bit d'indice i."""
    if not 0 <= i < len(x):
        raise IndexError("L'indice du bit doit être compris entre 0 et N-1")
    valeur, poids, resultat = x[i]
    x[i] = (valeur, poids, 1 - resultat)


def meilleur_voisin(x, capacite):
    """Renvoie le meilleur voisin améliorant, ou x, sans changer x au retour."""
    meilleur_indice = None
    meilleur_score = objectif(x, capacite)
    for i in range(len(x)):
        original = x[i]
        bit_flip(x, i)
        try:
            score = objectif(x, capacite)
        finally:
            x[i] = original
        if score > meilleur_score:
            meilleur_indice = i
            meilleur_score = score

    if meilleur_indice is None:
        return x
    voisin = x.copy()
    bit_flip(voisin, meilleur_indice)
    return voisin


def meilleur_voisin_opti(x, capacite):
    """Évalue chaque voisin en O(1) après le calcul des totaux de x."""
    poids_total = sum(poids * resultat for _, poids, resultat in x)
    valeur_totale = sum(valeur * resultat for valeur, _, resultat in x)
    meilleur_score = valeur_totale if poids_total <= capacite else float("-inf")
    meilleur_indice = None

    for i, (valeur, poids, resultat) in enumerate(x):
        sens = 1 - 2 * resultat  # +1 si on ajoute l'objet, -1 si on le retire
        if poids_total + sens * poids <= capacite:
            score = valeur_totale + sens * valeur
            if score > meilleur_score:
                meilleur_score = score
                meilleur_indice = i

    if meilleur_indice is None:
        return x
    voisin = x.copy()
    bit_flip(voisin, meilleur_indice)
    return voisin


def solution_initiale(objets):
    """Renvoie une copie des objets avec tous les bits à zéro."""
    return [(valeur, poids, 0) for valeur, poids, _ in objets]


def hill_climbing(objets, capacite):
    """Renvoie un optimum local du voisinage bit-flip."""
    x = solution_initiale(objets)
    while True:
        suivant = meilleur_voisin(x, capacite)
        if suivant == x:
            return x
        x = suivant


if __name__ == "__main__":
    objets = [(3, 2, 0), (4, 3, 0), (5, 4, 0), (8, 5, 0)]
    capacite = 7
    x = hill_climbing(objets, capacite)
    print("Solution (valeur, poids, résultat) :", x)
    print("Poids    :", sum(poids * resultat for _, poids, resultat in x), "/", capacite)
    print("Valeur   :", objectif(x, capacite))

    objects = [(4, 12, 0), (2, 1, 0), (10, 4, 0), (1, 1, 0), (2, 2, 0)]
    capacite = 15
    x = hill_climbing(objets, capacite)
    print("Solution (valeur, poids, résultat) :", x)
    print("Poids    :", sum(poids * resultat for _, poids, resultat in x), "/", capacite)
    print("Valeur   :", objectif(x, capacite))

"""Questions 3a et 5 du sujet : objectif du sac à dos et voisin bit-flip.

Hypothèses : vecteur binaire, poids et valeurs non négatifs, capacité >= 0.
"""


def objectif(x, poids, valeurs, capacite):
    """Valeur du sac, ou -infini si sa capacité est dépassée."""
    if len(x) != len(poids) or len(x) != len(valeurs):
        raise ValueError("x, poids et valeurs doivent avoir la même taille")

    poids_total = sum(poids[i] * x[i] for i in range(len(x)))
    if poids_total > capacite:
        return float("-inf")
    return sum(valeurs[i] * x[i] for i in range(len(x)))


def bit_flip(x, i):
    """Renvoie une copie de x avec le bit i inversé (0 <= i < len(x))."""
    if not 0 <= i < len(x):
        raise IndexError("L'indice du bit doit être compris entre 0 et N-1")
    voisin = x.copy()
    voisin[i] = 1 - voisin[i]
    return voisin


if __name__ == "__main__":
    poids = [2, 3, 4, 5]
    valeurs = [3, 4, 5, 8]
    capacite = 7
    x = [1, 0, 1, 0]
    voisin = bit_flip(x, 1)
    print("Solution :", x, "— score :", objectif(x, poids, valeurs, capacite))
    print("Voisin   :", voisin, "— score :", objectif(voisin, poids, valeurs, capacite))

# TP d’optimisation — Sac à dos et hill-climbing Best

## 1. Représentation et taille de l’espace de recherche

Une solution candidate se décrit par `N` bits de sélection. Le bit de l’objet `i` vaut 1 si cet objet est dans le sac, 0 sinon. Les `N` choix binaires donnent **2ᴺ candidats** dans `{0, 1}ᴺ`. Les candidats admissibles sont ceux dont le poids total ne dépasse pas la capacité.

## 2. Structure de données

On utilise une seule liste `x` de longueur `N`, dont chaque élément est un triplet `(valeur, poids, résultat)`. Le troisième champ `x[i][2]` contient le bit de sélection de l’objet `i`.

## 3a. Fonction objectif

Pour une sélection `x`, le poids total est `P(x) = Σ x[i][1] * x[i][2]` et la valeur totale est `V(x) = Σ x[i][0] × x[i][2]`. On cherche à maximiser `V(x)` sous la contrainte `P(x) ≤ C`. Pour pouvoir comparer aussi les voisins non admissibles, on utilise le score suivant :

- `f(x) = V(x)` si `P(x) ≤ C` ;
- `f(x) = −∞` sinon.

La fonction `objectif` implémente ce calcul en `O(N)`.

## 3b. Voisinage bit-flip

Un bit-flip inverse exactement un bit : `0` devient `1`, ou `1` devient `0`. Les autres bits ne changent pas. Chaque indice donne un voisin distinct : il y a donc **N voisins** dans l’espace binaire, dont certains peuvent dépasser la capacité.

## 4–5. Générer un voisin

**Entrées :** une liste de triplets `x` et un indice `i` tel que `0 ≤ i < N`. **Résultat :** `x` devient le voisin sur place ; la fonction ne renvoie rien.

```text
BIT_FLIP(x, i)
    (valeur, poids, résultat) ← x[i]
    x[i] ← (valeur, poids, 1 − résultat)
```

L’indice est fourni pour que la stratégie Best puisse parcourir systématiquement tous les voisins. La fonction `bit_flip` coûte `O(1)` en temps et en mémoire supplémentaire.

## 6–7. Explorer le voisinage avec la stratégie Best

**Entrées :** la solution courante `x` et la capacité `C`. **Sortie :** son meilleur voisin strictement améliorant, ou `x` si aucun voisin ne l’améliore.

```text
MEILLEUR_VOISIN(x, C)
    meilleur_indice ← aucun
    score_max ← OBJECTIF(x, C)
    pour i de 0 à N − 1
        original ← x[i]
        BIT_FLIP(x, i)
        score ← OBJECTIF(x, C)
        x[i] ← original
        si score > score_max
            meilleur_indice ← i
            score_max ← score
    si meilleur_indice = aucun
        retourner x
    y ← copie de x
    BIT_FLIP(y, meilleur_indice)
    retourner y
```

On rétablit le triplet après chaque évaluation pour que tous les voisins soient générés à partir de la même solution. Le test strict `>` refuse les déplacements à score égal et conserve le premier voisin rencontré en cas d’égalité entre voisins améliorants. L’exploration utilise `O(1)` de mémoire supplémentaire, hors copie du voisin retenu : on ne copie `x` qu’une seule fois, et seulement si une amélioration existe. Le temps reste en `O(N²)` car chaque évaluation de `objectif` coûte `O(N)`. On peut passer en `O(N)` en ne recalculant pas à chaque fois la fonction objectif mais en ajoutant / soustrayant la valeur à chaque bit, au lieu de recalculer à chaque fois la valeur du sac on la met seulement à jour.

## 8–9. Construire une solution initiale

**Entrée :** la liste de triplets `objets`. **Sortie :** une nouvelle liste avec les mêmes valeurs et poids, mais tous les bits de sélection à zéro.

```text
SOLUTION_INITIALE(objets)
    retourner [(valeur, poids, 0) pour chaque (valeur, poids, résultat) dans objets]
```

La fonction `solution_initiale` représente ainsi le sac vide, admissible pour toute capacité `C ≥ 0`. Une variante gloutonne consisterait à essayer les objets par rapport valeur/poids décroissant et à n’ajouter que ceux qui tiennent dans la capacité restante, en traitant d’abord les objets de poids nul et de valeur positive.

## 10–11. Hill-climbing Best

**Entrées :** la liste de triplets `objets` et la capacité `C`. **Sortie :** une liste de triplets représentant une solution admissible localement optimale pour le bit-flip.

```text
HILL_CLIMBING(objets, C)
    x ← SOLUTION_INITIALE(objets)
    répéter
        y ← MEILLEUR_VOISIN(x, C)
        si y = x
            retourner x
        x ← y
```

La fonction `hill_climbing` part d’une solution admissible et son score augmente strictement à chaque déplacement. Comme l’espace de recherche est fini, l’algorithme termine. À l’arrêt, aucun bit-flip n’améliore la solution, mais cela ne garantit pas l’optimum global. Par exemple, avec `[(5, 3, 0), (4, 2, 0), (4, 2, 0)]` et une capacité de `4`, l’algorithme choisit d’abord le premier objet seul (valeur `5`) et s’y arrête. Prendre les deux autres objets vaut pourtant `8` : elle n’est pas accessible par un seul bit-flip.

## Exécution

L’implémentation est dans [`sac_a_dos.py`](sac_a_dos.py). La commande `python3 sac_a_dos.py` utilise la liste `[(3, 2, 0), (4, 3, 0), (5, 4, 0), (8, 5, 0)]` et une capacité de `7`. En ne notant que les bits de sélection, le parcours est `[0, 0, 0, 0] → [0, 0, 0, 1] → [1, 0, 0, 1]` ; le sac final pèse `7` et vaut `11`.

**Notes de cours :** [`opti5A-cours1.pdf`](opti5A-cours1.pdf), p. 30–31 (sac à dos et représentation binaire) ; [`opti5A-cours2.pdf`](opti5A-cours2.pdf), diapositives 43 et 46–48 (optimum local et stratégie Best Improvement).

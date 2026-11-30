# TP2 — Hill-climbing First et recherche locale itérée

On reprend la représentation du TP1 : une solution `x` est une liste de triplets `(valeur, poids, bit)`. Son voisinage contient les `n` solutions obtenues en inversant chacune un seul bit. On maximise la valeur totale, avec un score de `−∞` si la capacité est dépassée.

## 1. Stratégie First

À chaque étape, **First** visite les voisins dans l’ordre des objets du fichier, de l’indice `0` à `n − 1`. Il s’arrête dès qu’il trouve un voisin admissible dont la valeur est **strictement** supérieure à celle de la solution courante. Après un déplacement, l’exploration reprend à l’indice `0`. Sans amélioration, le hill-climbing s’arrête à un optimum local.

**Best**, lui, examine tous les voisins et choisit celui qui donne le meilleur score, en conservant le premier en cas d’égalité. First peut donc examiner moins de voisins par étape, mais pas forcément par montée complète : il peut réaliser davantage de déplacements. L’ordre des objets peut changer le chemin suivi et l’optimum local obtenu. Par exemple, pour une capacité de `3` et deux objets `(valeur, poids)` de `(4, 3)` et `(6, 3)`, First prend le premier et s’arrête à `4`. Si on inverse l’ordre, il atteint `6`, comme Best dans les deux cas.

## 2–3. Exploration du voisinage

**Entrées :** une solution `x`, une capacité `C`. **Sortie :** une copie représentant le premier voisin strictement améliorant, ou `x` elle-même si aucun n’existe. `x` n’est pas modifiée.

```text
PREMIER_VOISIN(x, C)
    V, P ← valeur totale et poids total de x
    référence ← V si P ≤ C, sinon −∞
    pour i de 0 à n − 1
        (v, p, b) ← x[i]
        sens ← 1 − 2 × b
        si P + sens × p ≤ C et V + sens × v > référence
            y ← copie de x
            inverser le bit d’indice i dans y
            retourner y
    retourner x
```

Voir [`sac_a_dos.py`](sac_a_dos.py) : `premier_voisin` et `meilleur_voisin` partagent le calcul différentiel en `O(1)` par voisin. Recalculer les totaux et copier la solution choisie coûtent chacun `O(n)` ; le pire cas d’une exploration reste `O(n)` pour les deux stratégies. `hill_climbing` applique l’explorateur tant qu’il améliore la solution. Les améliorations strictes dans un espace fini garantissent l’arrêt.

## 4–5. Recherche locale itérée (ILS)

Une ILS enchaîne des recherches locales pour tenter de quitter un optimum local. On part du sac vide, puis on applique une première montée. À chaque itération :

1. **Perturbation :** copier l’optimum courant et inverser `min(2, n)` bits distincts tirés uniformément. Si le sac dépasse la capacité, retirer au hasard des objets présents jusqu’à le rendre admissible. La perturbation peut dégrader le score ou retomber sur la solution de départ.
2. **Montée :** relancer le hill-climbing depuis la solution perturbée et réparée, pas depuis le sac vide.
3. **Acceptation :** remplacer l’optimum courant uniquement si le nouvel optimum local a une valeur strictement supérieure. Sinon, conserver le courant. Ainsi, la solution courante est aussi la meilleure visitée.

`ils_first` et `ils_best` utilisent exactement le même schéma ; seul l’explorateur change.

## 6. Protocole et comparaison

- **Données :** les dix instances `f1` à `f10` du jeu *low-dimensional* cité dans le [sujet](http://artemisa.unicauca.edu.co/~johnyortega/instances_01_KP/), avec `4` à `23` objets. Les fichiers et références sont inclus depuis un [miroir GitHub épinglé](https://github.com/FelipeGuimaraes42/knapsack-problem/tree/224f8d876d8768ee784e9ce743c915fec457fafd/src/test-cases). Le format est `n capacité`, puis `valeur poids`, sans réordonner les lignes. Pour `f5`, on met les décimaux à l’échelle en entiers, sans perte de précision.
- **Conditions :** `30` essais par instance et stratégie, graines `0` à `29`, sac vide et `100` perturbations par essai. Chaque stratégie reçoit son propre générateur, initialisé avec la même graine pour une paire d’essais. Les trajectoires et le nombre de tirages peuvent ensuite diverger. L’ordre de passage First/Best alterne pour limiter le biais de chronométrage.
- **Référence :** programmation dynamique exacte, hors chronométrage. Pour chaque poids admissible atteignable, on conserve la meilleure valeur après traitement de chaque objet. Les dix résultats sont vérifiés contre les références du miroir ; pour `f5`, `481.069368` correspond à la référence arrondie `481.0694`.
- **Mesures par instance :** écart relatif moyen `100 × (optimum − score) / optimum`, nombre d’essais atteignant exactement l’optimum, médiane du nombre de voisins évalués (y compris les voisins infaisables et la montée initiale) et médiane du temps total de l’ILS. Le budget fixe le nombre de perturbations, **pas** le nombre d’évaluations ni le temps. Pour savoir quelle stratégie est la meilleure à coût égal, refaire la comparaison à budget d’évaluations ou de temps commun ; pour mesurer la sensibilité à l’ordre, comparer aussi des permutations identiques pour les deux stratégies.

### Exemple mesuré

| Instance | Optimum atteint First | Optimum atteint Best | Voisins médians First | Voisins médians Best |
| --- | ---: | ---: | ---: | ---: |
| f1 | 29/30 | 30/30 | 1420 | 2215 |
| f2 | 28/30 | 30/30 | 3650,5 | 5620 |
| f3 | 30/30 | 30/30 | 646,5 | 844 |
| f4 | 30/30 | 30/30 | 477,5 | 622 |
| f5 | 8/30 | 30/30 | 2454,5 | 3510 |
| f6 | 30/30 | 30/30 | 2112,5 | 2555 |
| f7 | 30/30 | 30/30 | 1490 | 1778 |
| f8 | 15/30 | 22/30 | 3043 | 4266,5 |
| f9 | 30/30 | 30/30 | 855 | 1177,5 |
| f10 | 20/30 | 30/30 | 3509 | 5610 |

Sur ces essais, **Best atteint l’optimum plus souvent** (`292/300` contre `250/300`), notamment sur `f5`. **First examine moins de voisins** en médiane sur chacune des dix instances. Ce compromis dépend du budget, de l’ordre des données et de la perturbation choisie ; il ne démontre pas que Best est préférable à temps égal.

### Reproduire

```sh
python3 -B TP2/experience.py
python3 -B -m unittest discover -s TP2 -v
```

`--iterations 0` mesure les deux hill-climbing seuls. `--iterations` et `--repetitions` permettent de modifier le protocole sans éditer le code.

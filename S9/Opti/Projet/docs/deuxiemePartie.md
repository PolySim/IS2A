# Deuxième partie — Implémentation de l’algorithme génétique

## Q3 — Croisement uniforme

Un individu est le tuple de six hyperparamètres. Pour chaque enfant, on applique le croisement avec une probabilité de 0,8. Si le croisement a lieu, on choisit le gène du premier ou du second parent avec la même probabilité. Sinon, on copie le premier parent avant la mutation.

Par exemple, dans le petit espace, les parents `(50, 5, 3, 2, 1, gini)` et `(100, 20, 12, 10, 4, entropy)` peuvent produire l’enfant `(50, 20, 3, 10, 1, entropy)` avant mutation.

Le croisement uniforme traite de la même façon les entiers et la catégorie `criterion`, sans interpolation ni arrondi. Chaque valeur est héritée à la même position que chez son parent, donc l’enfant appartient toujours à l’espace de recherche. Le croisement ne dépend pas non plus de l’ordre arbitraire des gènes, contrairement à un croisement à un point. En contrepartie, il peut séparer des gènes dont les valeurs donnaient de bons résultats ensemble, comme la profondeur maximale et la taille minimale d’une feuille. La mutation permet, elle, d’introduire des valeurs absentes des deux parents.

## Q4 — Sélection par roulette et par tournoi

**Roulette.** Pour un tirage de parent, la probabilité de sélectionner l’individu \(i\) est \(f_i / \sum_j f_j\), où \(f_i\) est son F1 macro moyen en validation croisée. Si tous les scores sont nuls, le tirage est uniforme. Les meilleurs individus ont plus de chances de se reproduire, mais les autres gardent une chance tant que leur score est positif. Cette méthode dépend des écarts entre les scores : s’ils sont très proches, comme c’est souvent le cas pour des variantes d’un même modèle, le tirage est presque uniforme. À l’inverse, un score très dominant peut concentrer les tirages.

**Tournoi.** On tire trois individus distincts uniformément dans la population et celui qui a le meilleur score gagne. En cas d’égalité, le premier à avoir été tiré l’emporte. Le choix dépend du classement plutôt que de l’amplitude des écarts. Un tournoi plus grand favorise davantage les meilleurs individus, mais peut réduire la diversité et accélérer une convergence prématurée. Avec quatre individus et des scores tous différents, les deux derniers ne peuvent gagner aucun tournoi de trois, puisque chaque groupe de trois contient au moins un individu mieux classé.

Dans les deux variantes, les deux parents sont tirés indépendamment : un même individu peut donc occuper les deux rôles, même si les participants à un tournoi donné sont distincts.

## Q5 — Algorithme proposé

1. **Initialiser.** Tirer quatre configurations distinctes au hasard, avec la même probabilité pour toutes. Les deux variantes démarrent avec la même population pour une graine donnée, afin que l’écart observé ne vienne pas du point de départ.
2. **Évaluer.** Pour chaque configuration, entraîner une forêt sur quatre des cinq plis et calculer le F1 macro sur le pli restant. Répéter pour chacun des cinq plis et faire la moyenne des scores. Le jeu de test n’intervient pas.
3. **Sélectionner et croiser.** Tirer deux parents dans la population courante selon la méthode de la variante, puis appliquer le croisement uniforme de Q3.
4. **Muter.** Chacun des six réglages de l’enfant a, indépendamment des autres, une chance sur six de changer. S’il change, on tire au hasard une autre valeur parmi celles autorisées pour ce réglage. Par exemple, dans le petit espace, `max_depth = 10` peut devenir `5` ou `20`. Si les six réglages correspondent exactement à ceux d’une configuration déjà évaluée pendant cette exécution, on ne recalcule pas son score : on essaie de produire un autre enfant. Après 16 tentatives infructueuses pour un enfant, on tire directement au hasard une configuration jamais évaluée. On produit ainsi quatre nouveaux enfants par génération.
5. **Remplacer.** Conserver les quatre meilleurs individus parmi les quatre enfants et le meilleur de la population précédente (l’élite). En cas d’égalité, l’élite passe en premier, puis les enfants sont départagés par leur ordre d’évaluation. Cet élitisme garantit que le meilleur score trouvé ne baisse pas, sans empêcher les quatre enfants de remplacer l’élite s’ils sont tous meilleurs.
6. **Arrêter.** Effectuer **30 générations** après l’initialisation, pour un total de **124 configurations distinctes** (4 + 30 × 4), soit **620 entraînements** en validation croisée par exécution. Une population de six avec six nouveaux enfants par génération exigerait 186 configurations distinctes, alors que le petit espace n’en contient que 144. Le budget fixe permet de comparer les variantes à nombre d’évaluations égal. La meilleure configuration est choisie sur la validation croisée seulement, puis réentraînée sur tout l’apprentissage pour être évaluée sur le test.

Les 30 générations donnent davantage de temps à la recherche, mais ne garantissent pas la convergence. Les générations d’une même exécution dépendent les unes des autres ; elles ne remplacent pas des répétitions avec différentes graines pour estimer la variabilité de l’algorithme.

## Q6 — Comparaison expérimentale

Le moteur commun est dans [`src/genetic_search.py`](../src/genetic_search.py), et le protocole d’évaluation dans [`src/experiment.py`](../src/experiment.py). Les deux variantes diffèrent uniquement par la sélection : roulette proportionnelle au F1 macro, ou tournoi de taille trois. Ce choix permet de comparer une sélection sensible aux écarts de score à une sélection qui repose sur le classement, sans modifier les autres opérateurs.

### Protocole

- Deux espaces : 144 et 20 520 000 configurations, tels que définis en Q2.
- Trois graines d’algorithme génétique appariées (`0`, `1`, `2`) par espace et par variante, soit 12 exécutions. À graine et espace identiques, les populations initiales sont les mêmes.
- Séparation stratifiée 80 % apprentissage (3 539 étudiants) / 20 % test (885 étudiants) et cinq plis de validation stratifiés sur l’apprentissage. La séparation, les plis et la forêt utilisent chacun la graine `42` et restent fixes sur toutes les exécutions.
- Pour chaque exécution, on relève le meilleur F1 macro CV, le F1 macro de cette configuration réentraînée et évaluée sur le test, et le temps de recherche sans l’entraînement final. Aucun score n’est réutilisé entre exécutions. Le test ne sert pas à choisir la meilleure graine ni à modifier les variantes.

Pour reproduire l’expérience :

```sh
uv run --locked python -m src.experiment --parallel-runs 12 > docs/resultatsPartie2.json
```

L’option `--parallel-runs 12` exécute les recherches en parallèle. Le [rapport JSON](resultatsPartie2.json) contient les paramètres et le score de chaque configuration évaluée, ainsi que l’évolution du meilleur score de chaque exécution.

### Résultats

| Espace | Graine | CV roulette | CV tournoi | Écart CV (tournoi − roulette) | Test roulette | Test tournoi |
| ------ | -----: | ----------: | ---------: | ----------------------------: | ------------: | -----------: |
| Petit  |      0 |     0,69301 |    0,69301 |                       0,00000 |       0,70213 |      0,70213 |
| Petit  |      1 |     0,69301 |    0,69301 |                       0,00000 |       0,70213 |      0,70213 |
| Petit  |      2 |     0,69301 |    0,69301 |                       0,00000 |       0,70213 |      0,70213 |
| Grand  |      0 |     0,69937 |    0,70117 |                      +0,00180 |       0,68260 |      0,70059 |
| Grand  |      1 |     0,70026 |    0,69731 |                      −0,00295 |       0,68814 |      0,69278 |
| Grand  |      2 |     0,69935 |    0,69332 |                      −0,00603 |       0,68777 |      0,69405 |

Les écarts sont calculés avant arrondi. Moyennes sur les trois graines par espace :

| Espace | Sélection | Meilleur F1 macro CV moyen | F1 macro test moyen | Temps de recherche moyen |
| ------ | --------- | -------------------------: | ------------------: | -----------------------: |
| Petit  | Roulette  |                    0,69301 |             0,70213 |                  92,84 s |
| Petit  | Tournoi   |                    0,69301 |             0,70213 |                  93,05 s |
| Grand  | Roulette  |                    0,69966 |             0,68617 |               1 004,71 s |
| Grand  | Tournoi   |                    0,69727 |             0,69581 |                 813,92 s |

### Interprétation

Dans le **petit espace**, les six exécutions trouvent la même configuration et obtiennent donc le même F1 macro en CV et en test. Cela ne prouve pas qu’il s’agit de l’optimum : chaque exécution couvre 124 configurations sur 144. En revanche, la manière d’atteindre ce résultat diffère : sur 360 enfants produits par variante, le tirage de secours a été utilisé 15 fois avec la roulette et 74 fois avec le tournoi. Le tournoi a donc plus souvent recréé des configurations déjà vues, au point de déclencher le repli. Aucun repli n’a été nécessaire dans le grand espace.

Dans le **grand espace**, la roulette gagne deux paires sur trois en validation croisée et obtient une moyenne CV supérieure de 0,00239. Sur le jeu de test fixé, le tournoi obtient un meilleur score pour les trois graines, avec un avantage moyen de 0,00964. Pour la graine `0`, le meilleur score CV du tournoi est atteint pour la première fois à la **30e génération**. Une limite plus courte aurait donc manqué cette configuration au cours de cette recherche.

# Première partie — Modélisation du problème d'optimisation

## Q1 — Pourquoi s'agit-il d'un problème d'optimisation combinatoire ?

Une solution est une configuration de la forêt aléatoire. On la représente par le tuple suivant, qui peut aussi servir de chromosome pour l'algorithme génétique :

`(n_estimators, max_depth, max_features, min_samples_split, min_samples_leaf, criterion)`.

| Variable de décision | Rôle                                                             | Type de domaine retenu                                                                      |
| -------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `n_estimators`       | Nombre d'arbres dans la forêt                                    | Ensemble fini d'entiers strictement positifs                                                |
| `max_depth`          | Profondeur maximale d'un arbre                                   | Ensemble fini d'entiers strictement positifs                                                |
| `max_features`       | Nombre de variables candidates examinées à chaque division       | Ensemble fini d'entiers entre 1 et 36, le jeu de données comptant 36 variables explicatives |
| `min_samples_split`  | Nombre minimal d'observations pour qu'un nœud puisse être divisé | Ensemble fini d'entiers à partir de 2                                                       |
| `min_samples_leaf`   | Nombre minimal d'observations dans chaque feuille                | Ensemble fini d'entiers à partir de 1                                                       |
| `criterion`          | Mesure utilisée pour évaluer la qualité d'une division           | Ensemble fini de catégories : `gini` et `entropy`                                           |

Les autres hyperparamètres sont fixés et restent identiques pour toutes les méthodes. L'espace de recherche est le produit cartésien de ces six domaines : choisir une configuration revient à choisir une valeur dans chacun d'eux. Le problème est combinatoire parce que le nombre de configurations croît comme le produit des tailles des domaines et que l'effet d'un hyperparamètre dépend des autres. Par exemple, augmenter la profondeur maximale peut ne rien changer si `min_samples_leaf` empêche déjà les divisions supplémentaires. Le score d'une configuration se mesure en entraînant et en évaluant le modèle.

### Fonction objectif et protocole d'évaluation

On cherche à **maximiser le F1 macro moyen** en validation croisée. On commence par séparer les données en un ensemble d'apprentissage et un ensemble de test, en stratifiant la séparation sur la classe cible. Pour chaque configuration \(x\), on réalise une validation croisée stratifiée à cinq plis sur l'ensemble d'apprentissage : on entraîne la forêt sur quatre plis et on calcule son F1 macro sur le pli restant, à tour de rôle. La fonction objectif est :

$$
f(x) = \frac{1}{5}\sum_{k=1}^{5} F_{1,\mathrm{macro}}^{(k)}(x).
$$

Le F1 d'une classe est la moyenne harmonique de sa précision et de son rappel, soit \(2PR/(P+R)\), avec un score de 0 lorsque le dénominateur est nul. Le F1 macro est la moyenne non pondérée des F1 des trois classes. Dans `data/data.csv`, les 4 424 étudiants se répartissent entre obtention du diplôme (2 209), abandon (1 421) et poursuite des études (794). L'accuracy donnerait davantage de poids à la classe majoritaire : un modèle prédisant toujours « obtention du diplôme » classerait correctement près d'un étudiant sur deux, sans jamais détecter les abandons ni les poursuites d'études. Le F1 macro donne le même poids aux trois classes et tient compte à la fois des faux positifs et des faux négatifs pour chacune.

Toutes les méthodes utilisent le même découpage et les mêmes plis, avec des graines aléatoires fixées pour rendre les évaluations reproductibles. Après la recherche, la meilleure configuration de chaque méthode est réentraînée sur l'ensemble d'apprentissage complet, puis évaluée sur l'ensemble de test. Le score de test sert à la comparaison finale, jamais à guider la recherche.

## Q2 — Deux espaces de recherche

| Hyperparamètre      | Espace raisonnable  | Taille | Espace important                | Taille |
| ------------------- | ------------------- | -----: | ------------------------------- | -----: |
| `n_estimators`      | {50, 100}           |      2 | {10, 20, …, 500}, par pas de 10 |     50 |
| `max_depth`         | {5, 10, 20}         |      3 | Tous les entiers de 1 à 30      |     30 |
| `max_features`      | {3, 6, 12}          |      3 | Tous les entiers de 1 à 36      |     36 |
| `min_samples_split` | {2, 10}             |      2 | Tous les entiers de 2 à 20      |     19 |
| `min_samples_leaf`  | {1, 4}              |      2 | Tous les entiers de 1 à 10      |     10 |
| `criterion`         | {`gini`, `entropy`} |      2 | {`gini`, `entropy`}             |      2 |

Chaque configuration du petit espace appartient aussi au grand. Les domaines sont combinés sans contrainte supplémentaire, donc les cardinalités s'obtiennent en multipliant leurs tailles :

- **Espace raisonnable** : 2 × 3 × 3 × 2 × 2 × 2 = **144 configurations**.
- **Espace important** : 50 × 30 × 36 × 19 × 10 × 2 = **20 520 000 configurations**.

Ces chiffres comptent les tuples de paramètres, pas les modèles distincts : certains choix sont redondants. Par exemple, avec `min_samples_leaf = 4`, une division demande de toute façon au moins huit observations, même si `min_samples_split` vaut 2.

Dans l'espace raisonnable, la recherche exhaustive représente 720 entraînements en validation croisée. Elle fournit le meilleur score atteignable sur cette grille avec le protocole fixé et permet de mesurer à quel point l'algorithme génétique s'en approche sans tout évaluer. Dans l'espace important, l'exhaustivité demanderait 102 600 000 entraînements. L'intérêt est alors de comparer l'algorithme génétique à des méthodes non exhaustives, comme la recherche aléatoire, sous un même budget d'évaluations. On peut comparer le meilleur F1 macro obtenu et le temps de calcul, qui peut différer même à budget égal puisque toutes les forêts n'ont pas le même coût d'entraînement.

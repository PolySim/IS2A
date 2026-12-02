# Troisième partie — Protocole expérimental et comparaisons

## Q7 — Comparaison avec la forêt par défaut

On conserve la séparation stratifiée de la [partie 2](deuxiemePartie.md) : 3 539 étudiants pour l’apprentissage, 885 pour le test. Chaque configuration est évaluée sur les mêmes cinq plis stratifiés de l’ensemble d’apprentissage. L’objectif est le F1 macro moyen sur ces plis. À la fin d’une recherche, la configuration retenue est celle qui maximise ce score, en cas d’égalité, on prend la première évaluée. On réentraîne cette forêt sur tout l’apprentissage pour calculer son F1 macro sur le test. Le test ne sert pas à sélectionner la configuration.

La référence est `RandomForestClassifier(random_state=42, n_jobs=1)`. La graine rend les entraînements reproductibles et `n_jobs=1` fixe le parallélisme interne ; tous les hyperparamètres du modèle gardent leurs valeurs par défaut. En particulier, `max_depth=None` et `max_features="sqrt"` : le défaut est évalué tel quel, même s’il n’appartient pas aux espaces de Q2. Les recherches génétiques et aléatoires sont répétées pour les graines **0, 1 et 2** ; ces graines font varier la recherche, pas les plis, le test ou l’aléa de la forêt. Le défaut et chaque grille sont déterministes dans ce protocole : une seule mesure, sans écart-type inter-graines.

Pour chaque espace et variante génétique, on calcule, à 124 évaluations, la différence de F1 macro **sur le test** entre le meilleur individu retenu en CV et la forêt par défaut. On rapporte les moyennes et écarts-types échantillonnaux des scores, puis on applique un **test exact des signes bilatéral** sur les différences par graine : parmi les différences non nulles, il teste si un gain est aussi probable qu’une perte. Le test ne suppose pas de normalité et ne traite pas les cinq plis comme cinq expériences indépendantes. Les quatre comparaisons sont corrigées par la méthode de **Holm** (seuil de 5 %). Avec trois graines, la plus petite valeur brute possible est 0,25 : ces tests ne peuvent pas établir de différence significative et ne permettent pas non plus de conclure à l’équivalence. Les conclusions sont conditionnelles à ce jeu de données et à cette séparation.

La forêt par défaut obtient **0,68746 en CV et 0,69618 en test**. Les scores moyens et leurs écarts-types sont détaillés en Q9. Voici les écarts de test à 124 évaluations, calculés comme « AG moins défaut » :

| Espace | Variante | Écart test moyen | Gains / égalités / pertes | _p_ brute | _p_ Holm |
| ------ | -------- | ---------------: | ------------------------: | --------: | -------: |
| Petit  | Roulette |         +0,00594 |                 3 / 0 / 0 |      0,25 |     1,00 |
| Petit  | Tournoi  |         +0,00594 |                 3 / 0 / 0 |      0,25 |     1,00 |
| Grand  | Roulette |         −0,01001 |                 0 / 0 / 3 |      0,25 |     1,00 |
| Grand  | Tournoi  |         −0,00038 |                 1 / 0 / 2 |      1,00 |     1,00 |

Dans le petit espace, les deux variantes dépassent le défaut sur les trois graines. Dans le grand, elles l’améliorent en CV à 124 évaluations, mais pas en moyenne sur le test. Aucune des quatre comparaisons n’est significative.

## Q8 — Comparaison avec Grid Search et Random Search

| Méthode                                   | Petit espace (144 tuples)                | Grand espace (20 520 000 tuples)          |
| ----------------------------------------- | ---------------------------------------- | ----------------------------------------- |
| Algorithme génétique, roulette ou tournoi | 124 configurations distinctes par graine | 124 configurations distinctes par graine  |
| Random Search                             | 124 configurations distinctes par graine | 124 configurations distinctes par graine  |
| Grid Search                               | Grille exhaustive de 144 configurations  | Sous-grille de 96 configurations          |
| Forêt par défaut                          | Un réglage de référence, sans recherche  | Même réglage de référence, sans recherche |

**Random Search.** Pour chaque graine, on tire uniformément et sans remise dans l’espace complet. Elle peut donc explorer des régions différentes à chaque répétition, sans adapter ses tirages aux scores déjà obtenus. C’est une référence pour mesurer l’intérêt du guidage par l’algorithme génétique à budget égal.

**Grid Search.** Dans le petit espace, on énumère le produit cartésien complet de Q2 : les 144 scores fournissent l’optimum **en CV sur cette grille**, pas un optimum sur le jeu de test. L’exhaustivité coûterait 102 600 000 entraînements à cinq plis dans le grand espace. On fixe donc avant l’évaluation une sous-grille de **3 × 2 × 2 × 2 × 2 × 2 = 96** configurations :

| Hyperparamètre      | Valeurs dans la grande sous-grille |
| ------------------- | ---------------------------------- |
| `n_estimators`      | 100, 250, 450                      |
| `max_depth`         | 8, 24                              |
| `max_features`      | 6, 24                              |
| `min_samples_split` | 2, 12                              |
| `min_samples_leaf`  | 1, 6                               |
| `criterion`         | `gini`, `entropy`                  |

Les grilles sont parcourues dans l’ordre du tableau, avec `criterion` qui varie le plus vite. On compare **toutes les recherches à 96 évaluations**, puis les recherches aléatoires et génétiques à 124 ; le petit espace fournit aussi le préfixe de la grille à 124 et l’optimum exhaustif à 144. Un préfixe de grille dépend de l’ordre d’énumération : ce n’est ni un échantillon uniforme, ni une méthode adaptative. À chaque seuil, les scores de test proviennent du meilleur individu **du préfixe concerné**, jamais d’une configuration évaluée après le seuil.

On réutilise les scores CV de la partie 2 après vérification de la compatibilité des traces avec le CSV et le protocole. Les scores de test des douze gagnants génétiques sont reproduits par réentraînement. Une même configuration a le même score CV sous ce protocole ; on le met donc en cache, sans réduire le budget compté pour une méthode qui la demande. On compare le **nombre de configurations évaluées**, pas les durées, qui ne seraient pas comparables avec cette réutilisation.

## Q9 — Résultats et analyse

### Résultats à budget commun : 96 évaluations

Les valeurs sont des F1 macro, rapportés sous la forme **moyenne ± écart-type échantillonnal** sur trois graines. Les grilles n’ont qu’une mesure ; leur écart-type n’est pas défini.

| Espace | Méthode       |       F1 macro CV |     F1 macro test |
| ------ | ------------- | ----------------: | ----------------: |
| Petit  | AG roulette   | 0,69301 ± 0,00000 | 0,70213 ± 0,00000 |
| Petit  | AG tournoi    | 0,69301 ± 0,00000 | 0,70213 ± 0,00000 |
| Petit  | Random Search | 0,69301 ± 0,00000 | 0,70213 ± 0,00000 |
| Petit  | Grid Search   |           0,69241 |           0,69454 |
| Grand  | AG roulette   | 0,69892 ± 0,00161 | 0,68728 ± 0,00431 |
| Grand  | AG tournoi    | 0,69559 ± 0,00398 | 0,68999 ± 0,00480 |
| Grand  | Random Search | 0,69493 ± 0,00092 | 0,69439 ± 0,00478 |
| Grand  | Grid Search   |           0,69891 |           0,68590 |

### Résultats à 124 évaluations et référence exhaustive

| Espace | Méthode                | Budget |       F1 macro CV |     F1 macro test |
| ------ | ---------------------- | -----: | ----------------: | ----------------: |
| Petit  | AG roulette            |    124 | 0,69301 ± 0,00000 | 0,70213 ± 0,00000 |
| Petit  | AG tournoi             |    124 | 0,69301 ± 0,00000 | 0,70213 ± 0,00000 |
| Petit  | Random Search          |    124 | 0,69301 ± 0,00000 | 0,70213 ± 0,00000 |
| Petit  | Grid Search            |    124 |           0,69241 |           0,69454 |
| Petit  | Grid Search exhaustive |    144 |           0,69301 |           0,70213 |
| Grand  | AG roulette            |    124 | 0,69966 ± 0,00052 | 0,68617 ± 0,00310 |
| Grand  | AG tournoi             |    124 | 0,69727 ± 0,00393 | 0,69581 ± 0,00419 |
| Grand  | Random Search          |    124 | 0,69493 ± 0,00092 | 0,69439 ± 0,00478 |

### Évolution du meilleur score CV

Chaque colonne donne le meilleur score **déjà atteint** au seuil indiqué, moyenné sur les trois graines lorsque la méthode est répétée.

| Espace | Méthode       | 24 évaluations | 48 évaluations | 96 évaluations |
| ------ | ------------- | -------------: | -------------: | -------------: |
| Petit  | AG roulette   |        0,69244 |        0,69301 |        0,69301 |
| Petit  | AG tournoi    |        0,69014 |        0,69265 |        0,69301 |
| Petit  | Random Search |        0,69261 |        0,69281 |        0,69301 |
| Petit  | Grid Search   |        0,65749 |        0,68457 |        0,69241 |
| Grand  | AG roulette   |        0,69444 |        0,69660 |        0,69892 |
| Grand  | AG tournoi    |        0,69308 |        0,69559 |        0,69559 |
| Grand  | Random Search |        0,69019 |        0,69367 |        0,69493 |
| Grand  | Grid Search   |        0,68827 |        0,69576 |        0,69891 |

**Petit espace.** La grille exhaustive confirme l’optimum CV : `0,69301`. La roulette, le tournoi et la recherche aléatoire l’atteignent à chacune des trois graines, en au plus 66 évaluations. La grille le trouve à la 138e évaluation dans l’ordre choisi : son préfixe n’a pas encore essayé cette configuration à 124. Une grille complète reste utile ici pour certifier l’optimum ; rien ne montre qu’un AG soit nécessaire pour le retrouver.

**Grand espace.** À 96 évaluations, la roulette et la sous-grille sont presque à égalité en CV, mais les deux sont derrière Random Search sur le test parmi les méthodes de recherche. À 124, la roulette obtient le meilleur CV moyen ; le tournoi obtient le meilleur test moyen parmi les recherches, sans dépasser la forêt par défaut. Random Search ne trouve pas de meilleur candidat après la 96e évaluation dans ces trois exécutions. La sous-grille, elle, explore systématiquement les combinaisons prévues, mais ne peut pas découvrir une valeur qui n’en fait pas partie.

**Conclusion.** Dans le petit espace, chercher les hyperparamètres donne un léger gain sur ce test, mais la recherche aléatoire suffit à retrouver le meilleur réglage de la grille. Dans le grand espace, les AG améliorent davantage le score qui guide la recherche, sans gain de test moyen par rapport au défaut. Les deux classements ne doivent donc pas être confondus. D’autres graines et des séparations externes répétées permettraient de vérifier si ces écarts se reproduisent.

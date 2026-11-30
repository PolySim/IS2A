# TP2 — Synthèse POS et chunking

**Protocole.** Profil `td`, graine **42**, quatre époques par essai. L’apprentissage utilise **45 000 tokens** (261 blocs) et la validation **11 999 tokens** (164 blocs). Les deux configurations ont été choisies sur la validation avant l’évaluation sur le test.

## Validation et choix des modèles

| Tâche | Largeur | Table d’embeddings | Score de validation |
| --- | ---: | --- | ---: |
| POS | 3 | Aléatoire ajustable | 73,28 % |
| POS | 5 | Aléatoire ajustable | 74,31 % |
| POS | 7 | Aléatoire ajustable | 74,47 % |
| POS | 7 | Préentraînée gelée | 74,89 % |
| **POS** | **7** | **Préentraînée ajustable** | **82,40 %** |
| POS | — | Référence lexicale | 84,97 % |
| Chunking | 7 | Aléatoire ajustable | 0,5028 |
| **Chunking** | **7** | **Préentraînée ajustable** | **0,5440** |
| Chunking | — | Référence tout `O` | 0,0000 |

En POS, la largeur **7** devance de peu la largeur 5 avec la table aléatoire. À largeur 7, la table préentraînée ajustable donne la meilleure **accuracy** parmi les modèles testés. La référence lexicale reste meilleure globalement, mais le modèle retenu la dépasse sur les **1 731 centres non vus** (74,47 % contre 53,96 %). En chunking, la même configuration donne le meilleur **micro-F1 sur les segments** (6 915 segments de référence en validation).

## Résultats sur le test

Chaque tâche est évaluée sur **267 334 tokens** répartis en **727 blocs**.

| POS | Accuracy globale | Macro-F1 | Accuracy sur les centres non vus (44 528 tokens) |
| --- | ---: | ---: | ---: |
| Référence lexicale | 84,84 % | 0,6201 | 55,14 % |
| Modèle retenu | 82,82 % | 0,3377 | **77,18 %** |

Sur les centres non vus, le modèle atteint **77,79 %** avec un vecteur (40 822 tokens) et **70,45 %** sans vecteur (3 706 tokens), contre respectivement 54,68 % et 60,17 % pour la référence.

| Chunking | Accuracy token | Précision segment | Rappel segment | Micro-F1 | Segments prédits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Référence tout `O` | 12,39 % | 0,0000 | 0,0000 | 0,0000 | 0 |
| Modèle retenu | 72,81 % | 0,5412 | 0,5471 | **0,5442** | 155 958 |

Le test contient **154 277 segments de référence**. La référence tout `O` reconnaît les tokens hors segment, mais ne prédit aucun segment : son F1 est donc nul.

## Analyse d’erreurs

- **POS :** la confusion la plus fréquente est `ADJ → NC` (**6 483 occurrences**). La confusion inverse apparaît **2 034 fois** : dans cette paire, le modèle prédit plus souvent un nom commun à la place d’un adjectif que l’inverse.
- **Chunking :** le groupe prépositionnel `aux " frontières` (`PP`, `[11, 14[`) est découpé en deux groupes `PP`, `[11, 13[` et `[13, 14[`. Le type est correct, mais aucun des deux segments prédits n’a les deux bonnes bornes : cela donne **un segment manqué et deux segments en trop**.

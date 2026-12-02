# Projet optimisation pour l'IA

## Explication du problème

On considère le problème Predict Students' Dropout and Academic Success, qui consiste à prédire la situation d'un étudiant à l'issue de son parcours : abandon, poursuite des études ou obtention du diplôme, à partir de caractéristiques démographiques, socio-économiques et académiques.
On se propose de résoudre ce problème à l'aide d'une forêt d'arbres décisionnels (Random Forest), en utilisant l'implémentation RandomForestClassifier de la bibliothèque Python scikit-learn.
On séparera les données en un ensemble d'apprentissage et un ensemble de test.
L'objectif de ce projet est d'optimiser les hyperparamètres du modèle à l'aide d'algorithmes génétiques (AG), puis de comparer les performances obtenues avec celles de différentes méthodes classiques de recherche d'hyperparamètres.

## Première Partie : Modélisation du problème d'optimisation

### Q1

Expliquer en quoi la recherche des meilleurs hyperparamètres d'une Random Forest constitue un problème d'optimisation combinatoire. On précisera notamment les variables de décision et leurs domaines, la représentation d'une solution, ainsi que la fonction objectif associée au problème et la manière dont elle est évaluée. On justifiera en particulier le choix de la métrique utilisée pour évaluer les performances du modèle de classification.

### Q2

Définir deux espaces de recherche pour ce problème : un espace de recherche de taille raisonnable et un espace de recherche de taille importante.
On précisera les domaines associés aux différents hyperparamètres et on calculera la cardinalité de chacun des deux espaces de recherche.
Justifier l'intérêt d'étudier le problème dans ces deux configurations.

# Sujet

## Data

Les données proviennes du jeu `./data.txt` qui représente la demande d'électricité en MWh par demi-heure en Angleterre et au Pays de Galles, du lundi 5 juin 2000 au dimanche 27 août 2000.

## Partie 1 : Analyse graphique

1. Tracez la série temporelle. Que pouvez-vous observer concernant son comportement général ? La série semble-t-elle mieux adaptée à un modèle additif ou multiplicatif ?

2. Estimez la stationnarité de la série en observant :

- L'évolution de la moyenne mobile au cours du temps.
- L'évolution de la variance mobile au cours du temps. Que pourriez-vous en conclure sur la nature stationnaire ou non de la série ? Si non, identifiez visuellement les tendances et saisons possibles.

3. Avec la méthode de votre choix, décomposez la série en ses composantes (tendance, saisonnalité, résidu). Quelles observations faites-vous sur ces composantes ?

## Partie 2 : Modélisation

1. Calculez et représentez les fonctions d'autocorrélation simple (ACF) et partielle (PACF). Quels indices fournissent ces graphiques pour le choix des paramètres pret q du modèle ARMA ?
2. Testez plusieurs modèles ARMA avec des valeurs de p et q différentes. Utilisez les critères AIC et BIC pour sélectionner le meilleur modèle.
3. Calculez les erreurs de prédiction (RMSE, MAE). Quel modèle semble le plus adapté ?

## Partie 3 : Diagnostic du modèle

1. Représentez les résidus du modèle choisi. Semblent-ils centrés autour de zéro ? Analysez leur variance : est-elle constante dans le temps ?
2. Effectuez des tests pour vérifier la blancheur des résidus. Que concluez-vous sur la validité du modèle basé sur ces tests ?
3. Analysez l'ACF des résidus. Les coefficients sont-ils proches de zéro ? Y a-t-il encore des motifs non capturés par le modèle ?

## Partie 4 : Prévision de la série

1. Utilisez le modèle ajusté pour prévoir les 2 prochains jours. Représentez graphiquement les prévisions avec les observations existantes.
2. Ajoutez les intervalles de confiance à vos prévisions. Que pouvez-vous conclure sur la précision et la fiabilité des prévisions ?
3. Les prévisions répondent-elles aux attentes basées sur l'analyse préliminaire ? terme ?

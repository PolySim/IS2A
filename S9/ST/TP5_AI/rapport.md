# TP de séries temporelles — Demande d'électricité

## Données et préparation

Le fichier `electricity.txt` contient 4 032 mesures de la demande d'électricité en Angleterre et au Pays de Galles, du 5 juin au 27 août 2000. Les valeurs sont exprimées en MWh par demi-heure.

Il y a donc **48 observations par jour**, **336 par semaine** et **96 pour deux jours**.

Le code complet se trouve dans `analyse_electricity.py`. Les extraits ci-dessous présentent les principales étapes.

**Fonctions utilisées :** `np.loadtxt()` pour lire le fichier, `pd.date_range()` pour créer les dates et `pd.Series()` pour construire la série.

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox

valeurs = np.loadtxt("electricity.txt")
dates = pd.date_range("2000-06-05", periods=len(valeurs), freq="30min")
serie = pd.Series(valeurs, index=dates)
```

## Partie 1 — Analyse graphique

### Fonctions utilisées

| Fonction | Utilité |
|---|---|
| `serie.plot()` | Tracer la série temporelle. |
| `plt.subplots()` | Placer plusieurs graphiques dans une figure. |
| `serie.rolling()` | Construire une fenêtre mobile. |
| `.mean()` et `.var()` | Calculer la moyenne et la variance. |
| `seasonal_decompose()` | Séparer tendance, saisonnalité et résidu. |
| `decomposition.plot()` | Afficher les composantes de la décomposition. |

### 1. Tracé et comportement général

```python
serie.plot(figsize=(10, 4), title="Demande d'électricité")
plt.ylabel("MWh")
```

![Série complète et première semaine.](figures/1_serie.png)

La série présente des variations régulières au cours de chaque journée : la consommation baisse la nuit et augmente le jour. On observe aussi une consommation plus faible le week-end.

Le niveau diminue vers la fin juillet, puis remonte en août. Il n'y a pas de hausse ou de baisse continue sur toute la période.

Les jours où la consommation est élevée présentent généralement une amplitude plus importante. **Un modèle multiplicatif semble donc adapté**, car les variations dépendent du niveau de la série.

### 2. Moyenne et variance mobiles

On choisit une fenêtre de 336 observations, soit une semaine.

```python
moyenne_mobile = serie.rolling(336).mean()
variance_mobile = serie.rolling(336).var()
```

![Moyenne et variance mobiles sur une semaine.](figures/2_moyenne_variance.png)

La moyenne mobile baisse en juillet avant de remonter. La variance mobile varie aussi au cours du temps.

**La série brute ne semble donc pas stationnaire.** On identifie une variation lente du niveau et des saisonnalités quotidienne et hebdomadaire. La moyenne mobile sur une semaine atténue ces cycles et permet de mieux voir l'évolution du niveau.

### 3. Décomposition

On utilise une décomposition classique multiplicative avec une période d'une semaine. Un cycle de 336 points contient les sept profils quotidiens.

```python
decomposition = seasonal_decompose(
    serie, model="multiplicative", period=336,
    extrapolate_trend=336
)
decomposition.plot()
```

Le paramètre `extrapolate_trend` permet de compléter la tendance aux extrémités de la série.

![Décomposition classique multiplicative.](figures/3_decomposition.png)

- **Tendance :** elle montre la baisse du niveau en juillet et la reprise en août.
- **Saisonnalité :** elle retrouve les variations quotidiennes et la baisse du week-end.
- **Résidu :** il contient les variations qui ne sont pas expliquées par les deux autres composantes.

Dans une décomposition multiplicative, les facteurs saisonniers et les résidus sont proches de **1**, et non de zéro.

## Partie 2 — Modélisation

### Fonctions utilisées

| Fonction ou attribut | Utilité |
|---|---|
| `plot_acf()` | Afficher l'autocorrélation simple. |
| `plot_pacf()` | Afficher l'autocorrélation partielle. |
| `ARIMA(..., order=(p, 0, q))` | Construire un modèle ARMA(p,q). |
| `.fit()` | Ajuster le modèle aux données. |
| `.aic` et `.bic` | Lire les critères de comparaison des modèles. |
| `.forecast()` | Calculer les prévisions. |
| `np.mean()`, `np.sqrt()` et `np.abs()` | Calculer le RMSE et la MAE. |

### Préparation pour les modèles

On garde les deux derniers jours, les 26 et 27 août, pour évaluer les prévisions. On apprend les modèles sur les données précédentes.

La décomposition utilisée pour cette évaluation est recalculée sur l'apprentissage uniquement. Pour ajuster les ARMA, on utilise son résidu, centré autour de zéro et exprimé en pourcentage.

```python
train, test = serie.iloc[:-96], serie.iloc[-96:]
decomposition_train = seasonal_decompose(
    train, model="multiplicative", period=336,
    extrapolate_trend=336
)
residus_train = 100 * (decomposition_train.resid - 1)
```

### 1. ACF et PACF

```python
plot_acf(residus_train, lags=96)
plot_pacf(residus_train, lags=48, method="ywm")
```

![ACF et PACF de la série brute et du résidu de décomposition.](figures/4_acf_pacf.png)

L'ACF de la série brute présente des motifs réguliers, notamment au retard 48, correspondant à une journée. Après décomposition, la dépendance entre observations voisines reste importante.

La PACF présente surtout des coefficients importants aux premiers retards. Cela incite à essayer de petits ordres, comme 1 ou 2. Les graphiques ne permettent pas de choisir un couple p et q avec certitude : on compare plusieurs modèles.

### 2. Comparaison avec AIC et BIC

```python
ordres = [(1, 0), (0, 1), (1, 1), (2, 1), (2, 2)]
for p, q in ordres:
    modele = ARIMA(residus_train, order=(p, 0, q)).fit(
        method_kwargs={"maxiter": 200}
    )
    print(p, q, modele.aic, modele.bic)
```

Le paramètre central de `order` vaut zéro : on utilise bien un **ARMA**, sans différenciation. Plus l'AIC et le BIC sont faibles, meilleur est le compromis entre ajustement et nombre de paramètres.

| Modèle | AIC | BIC | RMSE du test (MWh) | MAE du test (MWh) |
|---|---:|---:|---:|---:|
| ARMA(1,0) | 8 204,45 | 8 223,28 | 775,68 | 621,20 |
| ARMA(0,1) | 10 449,28 | 10 468,12 | 782,06 | 634,39 |
| ARMA(1,1) | 7 392,64 | 7 417,75 | 779,35 | 626,94 |
| ARMA(2,1) | 7 326,34 | 7 357,73 | 780,68 | 629,78 |
| ARMA(2,2) | **7 309,00** | **7 346,67** | 780,59 | 629,82 |

**On retient ARMA(2,2)**, qui possède le plus petit AIC et le plus petit BIC. Ces critères comparent les modèles ajustés au même résidu de décomposition.

### 3. Erreurs de prévision

Pour revenir aux MWh, on combine la tendance, la saisonnalité et le résidu prévu. Pour les deux jours à venir, on garde la dernière tendance et on répète le profil saisonnier hebdomadaire.

```python
base_test = decomposition_train.trend.iloc[-1] * np.resize(
    decomposition_train.seasonal.iloc[-336:].to_numpy(), 96
)
prediction = base_test * (1 + modele_choisi.forecast(96).to_numpy() / 100)
erreurs = test.to_numpy() - prediction
rmse = np.sqrt(np.mean(erreurs**2))
mae = np.mean(np.abs(erreurs))
```

Le **RMSE** est la racine de la moyenne des erreurs au carré : il pénalise davantage les grandes erreurs. La **MAE** est la moyenne des erreurs absolues.

![Prévisions et observations des deux jours réservés.](figures/6_test.png)

ARMA(1,0) obtient les plus petites erreurs de prévision sur ces deux jours. Toutefois, les différences entre modèles sont faibles. On conserve ARMA(2,2), choisi par les critères AIC et BIC, pour la suite du TP. Son RMSE est de **780,59 MWh** et sa MAE de **629,82 MWh**.

## Partie 3 — Diagnostic du modèle

### Fonctions utilisées

| Fonction ou attribut | Utilité |
|---|---|
| `modele_choisi.resid` | Récupérer les résidus du modèle ARMA. |
| `.plot()` et `ax.axhline()` | Tracer les résidus et une ligne à zéro. |
| `.mean()` | Vérifier le centrage des résidus. |
| `.rolling().var()` | Observer l'évolution de leur variance. |
| `acorr_ljungbox()` | Tester l'absence d'autocorrélation. |
| `plot_acf()` | Repérer les dépendances restantes. |

### 1. Centrage et variance

```python
residus = modele_choisi.resid
print(residus.mean())
residus.rolling(336).var().plot()
```

![Résidus du modèle, variance mobile et ACF.](figures/5_residus.png)

La moyenne des résidus vaut environ **0,0001 point de pourcentage** : ils sont donc bien centrés autour de zéro.

Leur variance mobile n'est cependant pas constante et certains pics sont visibles. Le modèle ne représente pas parfaitement toutes les variations de la série.

### 2. Test de blancheur

```python
tests = acorr_ljungbox(
    residus, lags=[12, 48, 336], model_df=p + q
)
```

Le test de Ljung–Box vérifie si les résidus sont non autocorrélés jusqu'au retard choisi. On utilise un seuil de 5 %. Le paramètre `model_df=p+q` tient compte des ordres du modèle.

| Retard | Durée | p-value | Conclusion à 5 % |
|---|---|---:|---|
| 12 | 6 heures | 0,000000054 | Autocorrélation détectée |
| 48 | 1 jour | < 0,001 | Autocorrélation détectée |
| 336 | 1 semaine | < 0,001 | Autocorrélation détectée |

Les p-values sont inférieures à 0,05 : **on rejette l'hypothèse d'absence d'autocorrélation**. Les résidus ne se comportent donc pas comme un bruit blanc. Le modèle retenu n'est pas entièrement satisfaisant.

### 3. ACF des résidus

L'ACF présente encore des coefficients qui dépassent les bandes de confiance, avec des motifs aux retards saisonniers. Il reste donc des dépendances que le modèle n'a pas capturées.

## Partie 4 — Prévision de la série

### Fonctions utilisées

| Fonction | Utilité |
|---|---|
| `ARIMA().fit()` | Réajuster le modèle sur toutes les observations. |
| `.get_forecast()` | Obtenir les prévisions et leur incertitude. |
| `.conf_int()` | Récupérer les bornes à 95 %. |
| `np.resize()` | Répéter le profil saisonnier. |
| `pd.date_range()` | Créer les dates futures. |
| `plt.plot()` et `plt.fill_between()` | Tracer les prévisions et les intervalles. |

### 1. Prévoir les deux prochains jours

On réajuste ARMA(2,2) sur le résidu de la décomposition de la série complète. On prévoit **96 demi-heures**, soit les **28 et 29 août 2000**.

```python
residus_complets = 100 * (decomposition.resid - 1)
modele_final = ARIMA(residus_complets, order=(2, 0, 2)).fit(
    method_kwargs={"maxiter": 200}
)
futur = modele_final.get_forecast(steps=96)
base_future = decomposition.trend.iloc[-1] * np.resize(
    decomposition.seasonal.iloc[-336:].to_numpy(), 96
)
prediction = base_future * (1 + futur.predicted_mean.to_numpy() / 100)
```

![Historique récent et prévisions des 28 et 29 août.](figures/7_previsions.png)

| Jour | Moyenne des 48 valeurs prévues |
|---|---:|
| Lundi 28 août | 31 263,0 MWh |
| Mardi 29 août | 31 832,5 MWh |

### 2. Intervalles et fiabilité

```python
intervalles = futur.conf_int(alpha=0.05).to_numpy()
borne_basse = base_future * (1 + intervalles[:, 0] / 100)
borne_haute = base_future * (1 + intervalles[:, 1] / 100)
plt.fill_between(dates_futures, borne_basse, borne_haute, alpha=0.25)
```

La zone colorée représente les intervalles de prévision à 95 %. Elle indique l'incertitude autour des valeurs prévues.

Ces intervalles considèrent la tendance et la saisonnalité prolongées comme connues. Ils ne tiennent donc pas compte de toute l'incertitude. Comme les résidus restent autocorrélés, **il faut rester prudent sur la fiabilité des prévisions**.

### 3. Cohérence avec l'analyse initiale

Les prévisions retrouvent les baisses nocturnes et les hausses en journée. Elles montrent aussi une reprise de la demande en début de semaine après le week-end. Elles sont donc cohérentes avec les motifs observés au départ.

Cependant, elles reposent sur la répétition du profil habituel et une tendance maintenue constante. Elles ne permettent pas d'anticiper un événement inhabituel.

## Exécution et rendu

Dans l'environnement virtuel existant, depuis ce dossier :

```bash
../venv/bin/python analyse_electricity.py
```

Le script crée les sept figures et les tableaux de résultats. Le fichier `resultats/previsions_2_jours.csv` contient les 96 prévisions et leurs bornes.

Pour convertir ce rapport en PDF depuis un éditeur Markdown, garder le dossier `figures/` à côté de `rapport.md`.

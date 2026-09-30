# Analyse de la demande d'électricité

## Exécution et réutilisation

Le script [analyse.py](analyse.py) réalise les quatre parties et enregistre les cinq graphiques dans `graphiques/`.

```bash
python analyse.py
```

Il utilise NumPy, pandas, Matplotlib et statsmodels, disponibles dans l'environnement existant. Pour un nouveau jeu de données, modifier les constantes en tête du script : `FICHIER`, `DEBUT`, `FREQUENCE` et `PERIODE_JOUR`. Le fichier doit contenir une valeur numérique par ligne, avec des observations régulièrement espacées, sans valeurs manquantes. `PERIODE_SEMAINE` et `HORIZON` sont calculés à partir de `PERIODE_JOUR`.

Le fichier fourni contient **4 032 valeurs**, du **5 juin au 27 août 2000**, soit 84 jours à 48 observations par jour. La première observation est placée à 00 h 00, car le fichier ne contient pas d'horodatage. Les unités sont celles indiquées dans le sujet : MWh par demi-heure.

### Code commun : imports, paramètres et enregistrement des graphiques

```python
"""Analyse de la demande électrique. Exécution : python analyse.py."""

from pathlib import Path
import os

# Cache local pour fonctionner aussi lorsque le dossier personnel est protégé.
os.environ.setdefault("MPLCONFIGDIR", "/tmp/tp5-matplotlib")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import seasonal_decompose

# À adapter pour un nouveau fichier contenant une valeur par ligne.
DOSSIER = Path(__file__).resolve().parent
FICHIER = DOSSIER / "data.txt"
DEBUT = "2000-06-05"
FREQUENCE = "30min"
PERIODE_JOUR = 48
PERIODE_SEMAINE = 7 * PERIODE_JOUR
HORIZON = 2 * PERIODE_JOUR
ORDRES = [(1, 0), (2, 0), (0, 1), (0, 2), (1, 1), (2, 1), (1, 2), (2, 2)]
GRAPHIQUES = DOSSIER / "graphiques"
GRAPHIQUES.mkdir(exist_ok=True)

plt.rcParams.update({"figure.figsize": (12, 5), "axes.grid": True})


def enregistrer(fig, nom):
    fig.tight_layout()
    fig.savefig(GRAPHIQUES / nom, dpi=140)
    plt.close(fig)
```

## Partie 1 — Analyse graphique

### 1. Comportement général et choix additif/multiplicatif

![Série temporelle, moyenne et variance mobiles](graphiques/01_serie_mobiles.png)

La demande varie entre **18 640 et 38 777 MWh**. On observe un cycle journalier marqué, avec des creux nocturnes, ainsi qu'un cycle hebdomadaire : la demande est généralement plus faible le week-end. Le niveau baisse à la fin de juillet et au début d'août, puis remonte.

Un **modèle additif** paraît raisonnable : l'amplitude des oscillations reste globalement comparable en valeur absolue lorsque le niveau varie. Le graphique ne montre pas une amplitude clairement proportionnelle au niveau, qui justifierait plutôt un modèle multiplicatif.

### 2. Stationnarité visuelle

La fenêtre mobile est d'une semaine, soit **336 observations**, pour atténuer les cycles journaliers et hebdomadaires.

La moyenne mobile varie d'environ **28 153 à 30 194 MWh**. La variance mobile varie d'environ **26,8 à 33,8 millions de MWh²**, avec une diminution autour du début d'août. Ces évolutions et les cycles réguliers suggèrent que **la série brute n'est pas stationnaire**. Il s'agit d'un constat visuel, et non d'une preuve statistique.

Les périodes possibles sont **48 demi-heures** pour le cycle quotidien et **336 demi-heures** pour le cycle hebdomadaire. La tendance est une baisse temporaire suivie d'une remontée ; elle n'est pas monotone. La durée observée ne permet pas de conclure sur une saisonnalité annuelle.

### 3. Décomposition

![Décomposition additive hebdomadaire](graphiques/02_decomposition.png)

On utilise une décomposition additive de période 336 :

\[
y_t = T_t + S_t + R_t.
\]

La **tendance** retrouve la baisse de fin juillet/début août puis la remontée. La **saisonnalité** représente une semaine type, contenant aussi les variations journalières et la baisse du week-end. Le **résidu** est nettement plus faible que les variations de la série brute, mais présente encore des écarts ponctuels et des variations de dispersion. La décomposition ne garantit donc pas un bruit blanc. Les composantes tendance et résidu ne sont pas estimées aux extrémités, car la moyenne mobile utilisée est centrée.

### Code Python de la partie 1

```python
# PARTIE 1 : analyse graphique
valeurs = np.loadtxt(FICHIER)
dates = pd.date_range(DEBUT, periods=len(valeurs), freq=FREQUENCE)
serie = pd.Series(valeurs, index=dates, name="Demande (MWh)")

fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
serie.plot(ax=axes[0], linewidth=0.6, title="Demande électrique par demi-heure")
serie.rolling(PERIODE_SEMAINE).mean().plot(
    ax=axes[1], title="Moyenne mobile sur une semaine", color="tab:orange"
)
serie.rolling(PERIODE_SEMAINE).var().plot(
    ax=axes[2], title="Variance mobile sur une semaine", color="tab:green"
)
axes[0].set_ylabel("MWh")
axes[1].set_ylabel("MWh")
axes[2].set_ylabel("MWh²")
enregistrer(fig, "01_serie_mobiles.png")

# Une période hebdomadaire contient aussi les variations intrajournalières.
decomposition = seasonal_decompose(serie, model="additive", period=PERIODE_SEMAINE)
fig = decomposition.plot()
fig.set_size_inches(12, 9)
enregistrer(fig, "02_decomposition.png")
```

## Partie 2 — Modélisation

### 1. ACF et PACF

![ACF et PACF sur les données d'apprentissage](graphiques/03_acf_pacf.png)

L'ACF montre une forte dépendance entre observations proches : environ **0,985 au retard 1**. Elle oscille et présente des pics aux retards **48 (0,831)** et **336 (0,908)**, confirmant les cycles quotidien et hebdomadaire.

La PACF présente deux premiers coefficients très marqués, puis des coefficients plus faibles, dont plusieurs restent significatifs. Cela suggère de commencer par **p = 1 ou 2**. Comme l'ACF ne s'annule pas nettement après un petit nombre de retards, un modèle MA pur de faible ordre paraît peu adapté ; on compare aussi des modèles mixtes avec **q = 1 ou 2**.

Ces graphiques ne donnent pas un ordre ARMA certain : les règles usuelles de lecture supposent une série stationnaire, alors que la série brute présente des cycles et un niveau variable. Les ARMA simples sont ajustés ici comme demandé, puis leur adéquation est vérifiée dans la partie 3. La décomposition de la partie 1 sert uniquement à l'analyse descriptive.

### 2. Comparaison par AIC et BIC

On réserve les **96 dernières observations**, soit les **26 et 27 août**, pour le test. Les modèles sont ajustés sur les **3 936 observations précédentes**, puis prévoient ces deux jours sans utiliser leurs valeurs réelles. Les AIC et BIC sont calculés sur ce même ensemble d'apprentissage : **plus ils sont faibles, mieux c'est**. Le BIC pénalise davantage le nombre de paramètres.

Un ARMA(p,q) est ajusté avec `ARIMA(order=(p, 0, q))`, sans différenciation, avec une moyenne constante. Les données sont divisées par 1 000 pendant l'ajustement pour faciliter l'optimisation. Les erreurs et prévisions sont ensuite reconverties en MWh. Les AIC/BIC ci-dessous correspondent à cette échelle commune.

| Modèle    |          AIC |          BIC |   RMSE (MWh) |    MAE (MWh) |
| --------- | -----------: | -----------: | -----------: | -----------: |
| ARMA(1,0) |    10 723,04 |    10 741,87 |     3 881,82 |     3 132,96 |
| ARMA(2,0) |     4 783,36 |     4 808,47 |     4 193,71 | **3 005,62** |
| ARMA(0,1) |    19 560,02 |    19 578,85 |     4 937,43 |     3 848,00 |
| ARMA(0,2) |    14 995,52 |    15 020,63 |     4 932,82 |     3 843,54 |
| ARMA(1,1) |     7 583,87 |     7 608,98 | **3 880,27** |     3 128,19 |
| ARMA(2,1) |     4 510,04 |     4 541,43 |     4 223,28 |     3 061,73 |
| ARMA(1,2) |     5 391,08 |     5 422,47 |     3 999,69 |     3 193,54 |
| ARMA(2,2) | **4 121,45** | **4 159,12** |     4 300,98 |     3 168,51 |

Les huit ajustements convergent. **ARMA(2,2)** minimise à la fois l'AIC et le BIC. On le retient selon ces critères pour le diagnostic et la prévision finale.

### 3. Erreurs de prédiction et modèle le plus adapté

Pour les 96 observations de test, avec \(e_t=y_t-\widehat y_t\) :

\[
\mathrm{RMSE}=\sqrt{\frac{1}{96}\sum_{t=1}^{96}e_t^2},
\qquad
\mathrm{MAE}=\frac{1}{96}\sum_{t=1}^{96}|e_t|.
\]

**ARMA(1,1) est le meilleur selon la RMSE**, avec 3 880,27 MWh. **ARMA(2,0) est le meilleur selon la MAE**, avec 3 005,62 MWh. ARMA(2,2), choisi par AIC/BIC, n'est donc pas le meilleur pour prévoir ces deux jours. Un bon ajustement sur l'apprentissage ne garantit pas les meilleures prévisions.

Si l'objectif prioritaire est de limiter les grandes erreurs de prévision sur ce test, ARMA(1,1) semble le plus adapté. Ce résultat porte toutefois sur un seul week-end et ne suffit pas à établir sa supériorité pour toutes les périodes.

### Code Python de la partie 2

```python
# PARTIE 2 : modélisation
# Les deux derniers jours sont réservés à une prévision hors échantillon.
train, test = serie.iloc[:-HORIZON], serie.iloc[-HORIZON:]
fig, axes = plt.subplots(2, 1, figsize=(12, 8))
plot_acf(train, lags=2 * PERIODE_SEMAINE, ax=axes[0], zero=False)
plot_pacf(train, lags=2 * PERIODE_JOUR, method="ywm", ax=axes[1], zero=False)
axes[0].set_title("ACF — données d'apprentissage")
axes[1].set_title("PACF — données d'apprentissage")
enregistrer(fig, "03_acf_pacf.png")

resultats = []
for p, q in ORDRES:
    # ARMA(p,q) = ARIMA(p,0,q). La division par 1000 facilite l'optimisation.
    modele = ARIMA(train / 1000, order=(p, 0, q), trend="c").fit()
    prediction = modele.forecast(HORIZON) * 1000
    erreurs = test - prediction
    resultats.append({
        "p": p, "q": q, "AIC": modele.aic, "BIC": modele.bic,
        "RMSE": np.sqrt(np.mean(erreurs ** 2)),
        "MAE": np.mean(np.abs(erreurs)),
        "convergence": bool(modele.mle_retvals["converged"]),
    })

comparaison = pd.DataFrame(resultats)
valides = comparaison[comparaison["convergence"]]
if valides.empty:
    raise RuntimeError("Aucun modèle n'a convergé.")
meilleur = valides.loc[valides["BIC"].idxmin()]
p, q = int(meilleur["p"]), int(meilleur["q"])
print("\nComparaison sur l'apprentissage (erreurs sur les deux derniers jours) :")
print(comparaison.round(2).to_string(index=False))
print(f"\nModèle retenu au BIC : ARMA({p},{q})")
print("Meilleur AIC :", valides.loc[valides["AIC"].idxmin(), ["p", "q"]].tolist())
print("Meilleur RMSE :", valides.loc[valides["RMSE"].idxmin(), ["p", "q"]].tolist())
```

## Partie 3 — Diagnostic du modèle

### 1. Centrage et variance des résidus

Pour exploiter toutes les données disponibles avant la prévision finale, ARMA(2,2) est réajusté sur la série complète. Le diagnostic porte sur ce réajustement, qui converge. On retire les deux premiers résidus, plus sensibles à l'initialisation.

![Résidus, variance mobile et ACF des résidus](graphiques/04_residus.png)

Les résidus sont **centrés autour de zéro** : leur moyenne est d'environ **0,12 MWh**. Leur variance mobile sur une semaine varie entre environ **121 137 et 221 837 MWh²**. Elle est plus élevée en juin et plus faible au début d'août : l'hypothèse de variance constante paraît donc discutable visuellement.

### 2. Tests de blancheur

Le test de **Ljung-Box** teste l'absence d'autocorrélation jusqu'au retard considéré. Les degrés de liberté sont corrigés du nombre de paramètres AR et MA, soit \(p+q=4\). Au seuil de 5 %, on rejette cette hypothèse si la p-valeur est inférieure à 0,05.

| Retard | Statistique de Ljung-Box |      p-valeur |
| ------ | -----------------------: | ------------: |
| 24     |                   536,49 | 6,51 × 10⁻¹⁰¹ |
| 48     |                 3 106,35 |      < 10⁻³⁰⁰ |
| 96     |                 5 910,53 |      < 10⁻³⁰⁰ |
| 336    |                19 798,77 |      < 10⁻³⁰⁰ |

Les trois dernières p-valeurs sont affichées comme zéro par le calcul numérique, car elles sont extrêmement petites. **On rejette l'absence d'autocorrélation à tous les retards testés. Les résidus ne sont pas un bruit blanc**, et ARMA(2,2) ne décrit pas suffisamment la dépendance temporelle. Ljung-Box vérifie l'autocorrélation ; il ne prouve pas à lui seul la constance de la variance.

### 3. ACF des résidus

Plusieurs coefficients dépassent largement les bandes de référence autour de zéro. Des pics importants persistent aux multiples de **48**, ainsi qu'au retard **336**. Les motifs journaliers et hebdomadaires ne sont donc pas correctement capturés par le modèle, ce qui confirme le résultat du test.

### Code Python de la partie 3

```python
# PARTIE 3 : diagnostic du modèle
# Réajustement sur toutes les observations pour le diagnostic et la prévision finale.
modele_final = ARIMA(serie / 1000, order=(p, 0, q), trend="c").fit()
if not modele_final.mle_retvals["converged"]:
    raise RuntimeError("Le réajustement final n'a pas convergé.")
# On retire le début, plus sensible à l'initialisation des erreurs.
residus = (modele_final.resid * 1000).iloc[max(p, q):]
fig, axes = plt.subplots(3, 1, figsize=(12, 10))
residus.plot(ax=axes[0], linewidth=0.6, title="Résidus du modèle retenu")
axes[0].axhline(0, color="black", linewidth=0.8)
axes[0].set_ylabel("MWh")
residus.rolling(PERIODE_SEMAINE).var().plot(
    ax=axes[1], title="Variance mobile des résidus sur une semaine"
)
axes[1].set_ylabel("MWh²")
plot_acf(residus, lags=2 * PERIODE_SEMAINE, ax=axes[2], zero=False)
axes[2].set_title("ACF des résidus")
enregistrer(fig, "04_residus.png")

blancheur = acorr_ljungbox(
    residus, lags=[24, PERIODE_JOUR, HORIZON, PERIODE_SEMAINE],
    model_df=p + q, return_df=True,
)
print("\nTest de Ljung-Box (H0 : absence d'autocorrélation jusqu'au retard testé) :")
print(blancheur.to_string())
print(f"Moyenne des résidus : {residus.mean():.2f} MWh")
variance_mobile = residus.rolling(PERIODE_SEMAINE).var().dropna()
print(f"Variance mobile des résidus : {variance_mobile.min():.0f} à {variance_mobile.max():.0f} MWh²")
```

## Partie 4 — Prévision de la série

### 1. Prévision des deux prochains jours

![Prévision à deux jours et intervalle à 95 %](graphiques/05_previsions.png)

Le modèle ARMA(2,2) réajusté prévoit **96 demi-heures**, du **28 août 2000 à 00 h 00 au 29 août à 23 h 30**. Pour rendre le graphique lisible, seules les observations de la dernière semaine sont affichées avec les prévisions.

| Date             | Prévision (MWh) | Borne basse à 95 % | Borne haute à 95 % |
| ---------------- | --------------: | -----------------: | -----------------: |
| 28 août, 00 h 00 |       21 994,20 |          21 200,04 |          22 788,36 |
| 29 août, 23 h 30 |       29 609,34 |          18 685,92 |          40 532,76 |

### 2. Intervalles et fiabilité

On affiche les **intervalles de prévision à 95 %** pour les observations futures. Leur largeur passe d'environ **1 588 MWh** au premier pas à **21 847 MWh** à la fin des deux jours. L'incertitude augmente fortement avec l'horizon : la prévision devient peu précise.

Ces intervalles reposent sur les hypothèses du modèle, notamment des innovations non autocorrélées et de variance constante. Le diagnostic remet ces hypothèses en question : la couverture réelle de 95 % n'est donc pas garantie. Les observations des 28 et 29 août ne sont pas disponibles pour vérifier ces prévisions finales.

### 3. Cohérence avec l'analyse préliminaire

Les prévisions rejoignent rapidement un niveau proche de **29 600 MWh**, mais ne reproduisent pas les cycles journaliers ni le retour à une demande de semaine observés dans l'historique. Elles ne répondent donc que partiellement aux attentes : le niveau général est plausible, mais les variations attendues manquent. Le modèle fournit une prévision à court terme, mais son diagnostic et ses intervalles larges limitent sa fiabilité sur deux jours.

### Code Python de la partie 4

```python
# PARTIE 4 : prévision de la série
prevision = modele_final.get_forecast(steps=HORIZON)
moyenne = prevision.predicted_mean * 1000
intervalle = prevision.conf_int(alpha=0.05) * 1000
fig, ax = plt.subplots()
serie.iloc[-PERIODE_SEMAINE:].plot(ax=ax, label="Observations", linewidth=1)
moyenne.plot(ax=ax, label=f"Prévision ARMA({p},{q})", color="tab:orange")
ax.fill_between(
    moyenne.index, intervalle.iloc[:, 0], intervalle.iloc[:, 1],
    color="tab:orange", alpha=0.2, label="Intervalle de prévision à 95 %",
)
ax.set_title("Prévision de la demande électrique pour les deux prochains jours")
ax.set_ylabel("MWh")
ax.legend()
enregistrer(fig, "05_previsions.png")
print("\nPrévisions au début et à la fin de l'horizon :")
print(pd.DataFrame({"prevision": moyenne, "borne_basse": intervalle.iloc[:, 0],
                    "borne_haute": intervalle.iloc[:, 1]}).iloc[[0, -1]].round(2))
```

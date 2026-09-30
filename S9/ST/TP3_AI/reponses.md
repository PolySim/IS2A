# Analyse de la série des passagers aériens

Les 144 observations de `data.txt` correspondent aux mois de janvier 1949 à décembre 1960. Les valeurs sont exprimées en **milliers de passagers**.

Le sujet demande les « 2 prochains jours », mais les données sont mensuelles : on prévoit donc **janvier et février 1961**.

## Exécution et réutilisation

Dans l'environnement Python existant, depuis ce dossier :

```bash
python analyse.py
```

Le script utilise NumPy, pandas, Matplotlib et statsmodels, déjà présents dans l'environnement. Il affiche les résultats numériques et crée les sept images du dossier `graphiques/`.

Pour un nouveau jeu de données, modifier `FICHIER`, `DEBUT`, `FREQUENCE`, `PERIODE`, `TAILLE_TEST` et `HORIZON` au début du script. Le fichier doit contenir une valeur positive par ligne, avec des observations régulièrement espacées et sans mois manquant. La transformation multiplicative suppose des valeurs strictement positives ; le choix de la saison doit être adapté aux nouvelles données. Relancer le script, puis actualiser les réponses et les tableaux de ce compte rendu selon les résultats obtenus.

Les blocs Python ci-dessous sont les sections successives de [analyse.py](analyse.py), à exécuter dans cet ordre.

### Préparation commune

```python
"""Analyse de data.txt : exécuter `python analyse.py` dans le venv existant.

Pour réutiliser le script, modifier les paramètres ci-dessous.
Le fichier doit contenir une valeur strictement positive par ligne.
"""

from pathlib import Path
import os
import tempfile

# Cache temporaire pour fonctionner aussi dans un environnement restreint.
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tp3-matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "tp3-cache"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import seasonal_decompose

# Paramètres à adapter au nouveau jeu de données.
DOSSIER = Path(__file__).resolve().parent
FICHIER = DOSSIER / "data.txt"
DEBUT = "1949-01-01"
FREQUENCE = "MS"                  # Début de mois.
PERIODE = 12                      # Saison annuelle pour des données mensuelles.
TAILLE_TEST = 12                  # Dernière année réservée à l'évaluation.
HORIZON = 2                       # Deux mois, car les observations sont mensuelles.
ORDRES = [(p, q) for p in range(3) for q in range(3)]
GRAPHIQUES = DOSSIER / "graphiques"
GRAPHIQUES.mkdir(exist_ok=True)


def sauver(nom):
    """Enregistrer le graphique courant puis libérer la figure."""
    plt.tight_layout()
    plt.savefig(GRAPHIQUES / nom, dpi=150)
    plt.close()


valeurs = np.loadtxt(FICHIER)
if valeurs.ndim != 1 or not np.isfinite(valeurs).all() or (valeurs <= 0).any():
    raise ValueError("Le fichier doit contenir une colonne de nombres positifs finis.")
if len(valeurs) - TAILLE_TEST < 3 * PERIODE:
    raise ValueError("Prévoir au moins trois saisons d'apprentissage et une période de test.")
serie = pd.Series(valeurs, index=pd.date_range(DEBUT, periods=len(valeurs), freq=FREQUENCE))
serie.name = "Passagers (milliers)"
```

## Partie 1 — Analyse graphique

### 1. Comportement général et choix du modèle

La série présente une **tendance croissante** et un motif qui se répète chaque année. Les pics se situent en été, principalement en juillet et août, et les creux autour de novembre. L'amplitude des variations saisonnières augmente avec le niveau de la série.

Un **modèle multiplicatif** est donc plus adapté : les variations saisonnières représentent une proportion du niveau de la série, plutôt qu'une quantité constante.

### 2. Moyenne mobile, variance mobile et stationnarité

On utilise une fenêtre de **12 mois**, correspondant à une saison complète. La moyenne mobile augmente nettement et la variance mobile augmente globalement elle aussi. Elles ne sont donc pas constantes au cours du temps : la série brute **ne semble pas stationnaire**.

On identifie visuellement une tendance à la hausse et une saisonnalité de période 12. Cette conclusion est graphique, comme demandé dans le sujet.

![Série, moyenne mobile et variance mobile](graphiques/01_serie_moments.png)

### 3. Décomposition

On effectue une décomposition multiplicative par moyennes mobiles :

\[
y_t = T_t \times S_t \times R_t.
\]

La tendance (T_t) augmente sur la période. Le facteur saisonnier (S_t) répète un cycle annuel, avec des valeurs supérieures à 1 en été et inférieures à 1 pendant les mois creux. Le résidu multiplicatif (R_t) fluctue autour de **1**, avec quelques écarts : la tendance et la saison expliquent une grande partie de la variation, sans tout expliquer.

La tendance et le résidu ne sont pas estimés aux extrémités, car la moyenne mobile centrée nécessite des observations de part et d'autre. Le cycle saisonnier identique chaque année est une hypothèse de cette décomposition.

![Décomposition multiplicative](graphiques/02_decomposition.png)

### Code de la partie 1

```python
# --- Partie 1 : analyse graphique ---
moyenne_mobile = serie.rolling(PERIODE).mean()
variance_mobile = serie.rolling(PERIODE).var()
fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
serie.plot(ax=axes[0], title="Nombre mensuel de passagers", ylabel="Milliers")
moyenne_mobile.plot(ax=axes[1], title=f"Moyenne mobile sur {PERIODE} mois", ylabel="Milliers")
variance_mobile.plot(ax=axes[2], title=f"Variance mobile sur {PERIODE} mois", ylabel="Milliers²")
sauver("01_serie_moments.png")

decomposition = seasonal_decompose(serie, model="multiplicative", period=PERIODE)
fig = decomposition.plot()
fig.set_size_inches(10, 8)
sauver("02_decomposition.png")
```

## Partie 2 — Modélisation

### 1. Transformation, ACF et PACF

Un ARMA suppose une série stationnaire. On prend le logarithme pour atténuer l'augmentation de l'amplitude, puis une différence saisonnière et une différence ordinaire pour retirer la saison annuelle et la tendance :

\[
z_t = (\log y_t - \log y_{t-12})
      - (\log y_{t-1} - \log y_{t-13}).
\]

L'ACF et la PACF sont calculées sur cette série transformée, **uniquement avec les données d'apprentissage**. Dans les cas simples, une coupure de l'ACF après le retard (q) suggère un MA((q)), et une coupure de la PACF après le retard (p) suggère un AR((p)). Lorsque les deux décroissent sans coupure nette, un ARMA est envisageable.

Ici, l'ACF présente une corrélation négative marquée au retard 1 ; cela suggère notamment d'essayer (q=1). La PACF présente également plusieurs coefficients aux premiers retards : on compare de petits ordres (p) et (q), de 0 à 2. Les graphiques ne donnent pas un ordre unique. Un pic négatif au retard **12** apparaît encore dans les deux fonctions : une dépendance saisonnière subsiste après transformation.

![ACF et PACF de la série transformée](graphiques/03_acf_pacf.png)

### 2. Comparaison par AIC et BIC

Les modèles sont ajustés sur **janvier 1949 à décembre 1959** ; les douze mois de **1960** sont réservés au test. Les neuf modèles ont convergé. Un AIC ou un BIC plus faible est préférable, même lorsque ces critères sont négatifs.

On ajuste un ARMA((p,q)) sur (z_t). Pour gérer les différenciations et revenir à l'échelle de départ sans inversion manuelle, le code emploie `ARIMA(log(y), order=(p,1,q), seasonal_order=(0,1,0,12))`. Il s'agit de la même représentation intégrée, sans terme AR ou MA saisonnier ajouté. L'interface et les paramètres sont décrits dans la [documentation officielle de statsmodels 0.15.0](https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMA.html).

| Modèle sur la série transformée | AIC | BIC | RMSE | MAE |
|---|---:|---:|---:|---:|
| ARMA(2,1) | **-411,140** | -400,023 | **23,663** | **18,330** |
| ARMA(0,1) | -409,853 | **-404,295** | 36,016 | 31,712 |
| ARMA(1,0) | -409,622 | -404,064 | 39,044 | 34,983 |
| ARMA(0,2) | -407,892 | -399,555 | 35,478 | 31,136 |
| ARMA(1,1) | -407,797 | -399,459 | 40,556 | 36,640 |
| ARMA(2,0) | -407,628 | -399,291 | 39,191 | 35,143 |
| ARMA(2,2) | -407,221 | -393,326 | 30,993 | 26,535 |
| ARMA(1,2) | -406,973 | -395,857 | 38,167 | 34,066 |
| ARMA(0,0) | -399,051 | -396,272 | 42,383 | 38,596 |

L'AIC sélectionne **ARMA(2,1)**. Le BIC, qui pénalise davantage le nombre de paramètres, sélectionne **ARMA(0,1)**. On retient ARMA(2,1), selon la règle de sélection par AIC fixée dans le code ; les erreurs de test confortent ce choix.

### 3. Erreurs de prédiction

Pour chaque modèle, on prévoit les douze mois de test depuis décembre 1959, sans réajustement ni utilisation des observations de 1960. Avec (e_t=y_t-\hat y_t) :

\[
\operatorname{RMSE}=\sqrt{\frac{1}{n}\sum_t e_t^2},
\qquad
\operatorname{MAE}=\frac{1}{n}\sum_t |e_t|.
\]

Les erreurs sont calculées après retour à l'échelle des passagers. L'ARMA(2,1) obtient les plus faibles RMSE et MAE parmi les modèles comparés : **23,663** et **18,330 milliers de passagers**, respectivement. Il semble donc le plus adapté dans cette comparaison, sans garantie pour d'autres périodes.

La prévision ponctuelle est `exp(prévision logarithmique)` : sous l'hypothèse gaussienne du modèle, elle représente une **médiane**, utilisée de la même façon pour tous les modèles.

![Prévisions sur l'année de test](graphiques/04_evaluation.png)

### Code de la partie 2

```python
# --- Partie 2 : modélisation ---
apprentissage, test = serie.iloc[:-TAILLE_TEST], serie.iloc[-TAILLE_TEST:]
log_apprentissage = np.log(apprentissage)
# z_t = (1 - B)(1 - B^12) log(y_t), avec B l'opérateur de retard.
stationnaire = log_apprentissage.diff(PERIODE).diff().dropna()
retards = min(36, len(stationnaire) // 2 - 1)
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
plot_acf(stationnaire, lags=retards, ax=axes[0], zero=False)
plot_pacf(stationnaire, lags=retards, ax=axes[1], zero=False, method="ywm")
axes[0].set_title("ACF après logarithme et différenciations")
axes[1].set_title("PACF après logarithme et différenciations")
sauver("03_acf_pacf.png")


def ajuster(donnees, p, q):
    # ARMA(p, q) sur la série transformée. L'API ARIMA réalise les
    # différenciations et leur inversion pour prévoir l'échelle logarithmique.
    return ARIMA(np.log(donnees), order=(p, 1, q),
                 seasonal_order=(0, 1, 0, PERIODE), trend="n").fit(method_kwargs={"maxiter": 500})


modeles = {}
resultats = []
for p, q in ORDRES:
    modele = ajuster(apprentissage, p, q)
    if not modele.mle_retvals["converged"]:
        print(f"ARMA({p}, {q}) ignoré : optimisation non convergée.")
        continue
    modeles[(p, q)] = modele
    # exp(prévision log) est la médiane sur l'échelle des passagers.
    prediction = np.exp(modele.get_forecast(TAILLE_TEST).predicted_mean)
    erreurs = test - prediction
    resultats.append({"p": p, "q": q, "AIC": modele.aic, "BIC": modele.bic,
                      "RMSE": np.sqrt(np.mean(erreurs ** 2)),
                      "MAE": np.mean(np.abs(erreurs))})

comparaison = pd.DataFrame(resultats).sort_values("AIC").reset_index(drop=True)
if comparaison.empty:
    raise RuntimeError("Aucun modèle n'a convergé.")
meilleur = comparaison.iloc[0]  # Règle fixée : minimum de l'AIC sur l'apprentissage.
p, q = int(meilleur["p"]), int(meilleur["q"])
prediction_test = np.exp(modeles[(p, q)].get_forecast(TAILLE_TEST).predicted_mean)
fig, ax = plt.subplots(figsize=(10, 4))
serie.iloc[-3 * PERIODE:].plot(ax=ax, label="Observations", ylabel="Milliers")
prediction_test.plot(ax=ax, label=f"Prévision ARMA({p}, {q})", linestyle="--")
ax.axvline(test.index[0], color="grey", linestyle=":", label="Début du test")
ax.set_title("Évaluation sur les derniers mois, sans réajustement")
ax.legend()
sauver("04_evaluation.png")
```

## Partie 3 — Diagnostic du modèle

Le modèle d'ordre retenu est réajusté sur les **144 observations** pour le diagnostic et la prévision finale. On exclut les treize premières erreurs, correspondant à l'initialisation des différenciations. Les résidus analysés sont les erreurs de prévision à un pas sur l'échelle logarithmique.

### 1. Centrage et variance

La moyenne des résidus vaut environ **0,000668** : ils sont bien centrés autour de zéro. Leur dispersion n'est cependant pas constante. La variance mobile est plus élevée au début, plus faible vers 1956–1958, puis remonte en fin de série.

La variance vaut environ **0,002632** sur la première moitié des résidus et **0,000901** sur la seconde. La stabilité de la variance est donc discutable ; le logarithme ne l'a pas complètement assurée.

![Résidus et variance mobile des résidus](graphiques/05_residus.png)

### 2. Tests de blancheur

On effectue le test de **Ljung–Box** aux retards 12 et 24, en corrigeant les degrés de liberté par (p+q=3). L'hypothèse nulle est l'absence d'autocorrélation jusqu'au retard testé. Au seuil de 5 %, on la rejette si la p-valeur est inférieure à 0,05.

| Retard | Statistique de Ljung–Box | p-valeur | Décision à 5 % |
|---|---:|---:|---|
| 12 | 33,260 | 0,000120 | Rejet |
| 24 | 48,280 | 0,000630 | Rejet |

On rejette l'absence d'autocorrélation dans les deux cas. **Les résidus ne peuvent donc pas être considérés comme un bruit blanc.** Le modèle donne les meilleurs résultats de la comparaison précédente, mais son diagnostic révèle une structure encore mal capturée.

### 3. ACF des résidus

La plupart des coefficients sont proches de zéro, mais un pic négatif important demeure au retard **12**, et quelques autres coefficients sortent des bandes à 95 %. Une dépendance annuelle reste donc présente, en accord avec Ljung–Box. Le modèle n'a pas capturé toute la dynamique saisonnière.

![ACF des résidus](graphiques/06_acf_residus.png)

### Code de la partie 3

```python
# --- Partie 3 : diagnostic du modèle ---
# Réajustement de l'ordre sélectionné sur toutes les données disponibles.
modele_final = ajuster(serie, p, q)
if not modele_final.mle_retvals["converged"]:
    raise RuntimeError("Le modèle final n'a pas convergé.")
# Exclure les erreurs d'initialisation des différenciations.
debut_residus = max(PERIODE + 1, modele_final.loglikelihood_burn)
residus = modele_final.resid.iloc[debut_residus:]
fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
residus.plot(ax=axes[0], title="Résidus sur l'échelle logarithmique", ylabel="Résidu")
axes[0].axhline(0, color="black", linewidth=1)
residus.rolling(PERIODE).var().plot(ax=axes[1], title="Variance mobile des résidus", ylabel="Variance")
sauver("05_residus.png")

ljung_box = acorr_ljungbox(residus, lags=[PERIODE, 2 * PERIODE], model_df=p + q, return_df=True)
fig, ax = plt.subplots(figsize=(10, 4))
plot_acf(residus, lags=min(36, len(residus) - 1), ax=ax, zero=False)
ax.set_title("ACF des résidus")
sauver("06_acf_residus.png")
```

## Partie 4 — Prévision de la série

### 1. Prévisions des deux prochains mois

On utilise le modèle réajusté sur l'ensemble des données. Les prévisions et leurs bornes, en milliers de passagers, sont :

| Mois | Prévision (médiane) | Borne basse à 95 % | Borne haute à 95 % |
|---|---:|---:|---:|
| Janvier 1961 | 449,993 | 414,790 | 488,185 |
| Février 1961 | 423,667 | 385,705 | 465,366 |

![Observations et prévisions avec intervalles à 95 %](graphiques/07_previsions.png)

### 2. Précision et fiabilité

Le code calcule les intervalles sur l'échelle logarithmique, puis applique l'exponentielle à chaque borne. Ils sont donc asymétriques sur l'échelle des passagers. `get_forecast` fournit des prévisions hors échantillon et leurs intervalles, selon la [documentation officielle de statsmodels 0.15.0](https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMAResults.get_forecast.html).

Il s'agit d'**intervalles de prévision** pour les futures observations. Leur largeur passe d'environ **73,4** à **79,7 milliers de passagers** entre les deux horizons : l'incertitude augmente. Ces intervalles reposent sur les hypothèses du modèle et ne prennent pas entièrement en compte l'incertitude sur les paramètres estimés. L'autocorrélation restante et la variance instable des résidus limitent leur fiabilité : leur couverture réelle à 95 % n'est pas garantie.

### 3. Cohérence avec l'analyse initiale

Les prévisions restent à un niveau élevé, en accord avec la tendance croissante. Elles diminuent entre janvier et février, ce qui est compatible avec le profil saisonnier observé : les premiers mois de l'année sont moins fréquentés que l'été. Elles sont également supérieures aux observations de janvier et février 1960, qui valaient respectivement **417** et **391** milliers de passagers.

Elles sont donc cohérentes à court terme avec l'analyse préliminaire, mais le diagnostic invite à rester prudent. Deux mois de prévision ne permettent pas de conclure sur le comportement à long terme.

### Code de la partie 4

```python
# --- Partie 4 : prévision ---
prevision_log = modele_final.get_forecast(HORIZON)
prevision = np.exp(prevision_log.predicted_mean)
# L'exponentielle, monotone, transforme aussi les bornes de l'intervalle à 95 %.
intervalles = np.exp(prevision_log.conf_int(alpha=0.05))
table_previsions = pd.DataFrame({"Prévision": prevision,
                                "Borne basse 95 %": intervalles.iloc[:, 0],
                                "Borne haute 95 %": intervalles.iloc[:, 1]})
fig, ax = plt.subplots(figsize=(10, 4))
serie.plot(ax=ax, label="Observations", ylabel="Milliers")
prevision.plot(ax=ax, label="Prévision (médiane)", marker="o", color="tab:orange")
ax.fill_between(prevision.index, intervalles.iloc[:, 0], intervalles.iloc[:, 1],
                color="tab:orange", alpha=0.25, label="Intervalle de prévision à 95 %")
ax.set_title(f"Prévision des {HORIZON} prochains mois")
ax.legend()
sauver("07_previsions.png")
```

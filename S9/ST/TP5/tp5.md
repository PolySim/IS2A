# TP5

## Partie 1 : Analyse graphique

### Question 1

```python
import matplotlib.pyplot as plt
import numpy as np

def load_data(filename="data.txt"):
    with open(filename, "r") as f:
        data = f.readlines()
        res = np.array([float(line.strip()) for line in data])
        f.close()
        return res


def create_range_date(start, end):
    return np.arange(np.datetime64(start), np.datetime64(end), np.timedelta64(30, "m"))


def show_data(data, dates):
    plt.plot(dates, data, label="Demande d'électricité")
    plt.show()
```

![Série temporelle](figure/ST_basique.png)

La série présente un comportement fortement saisonnier, avec des motifs qui se répètent régulièrement. Aucune tendance générale nette n'est visible sur la période étudiée. L'amplitude des variations saisonnières semble relativement constante au cours du temps et ne dépend pas fortement du niveau de la série. Un modèle additif semble donc plus approprié qu'un modèle multiplicatif.

### Question 2

```python
def display_stationarity(dates, data):
    serie = pd.Series(data, index=dates)

    # 48 valeurs = 24 h si une mesure toutes les 30 min
    moyenne_mobile = serie.rolling(window=48).mean()
    variance_mobile = serie.rolling(window=48).var()

    plt.figure(figsize=(15, 5))
    plt.plot(dates, data, label="Série originale", alpha=0.5)
    plt.plot(dates, moyenne_mobile, label="Moyenne mobile")
    plt.xlabel("Date")
    plt.ylabel("Valeur")
    plt.title("Évolution de la moyenne mobile")
    plt.legend()
    plt.show()

    plt.figure(figsize=(15, 5))
    plt.plot(dates, variance_mobile, label="Variance mobile")
    plt.xlabel("Date")
    plt.ylabel("Variance")
    plt.title("Évolution de la variance mobile")
    plt.legend()
    plt.show()
```

![Moyenne mobile](figure/mean_mobile.png)
![Variance mobile](figure/var_mobile.png)

L'observation de la moyenne et de la variance mobiles montre que la série n'est pas stationnaire. La moyenne mobile présente des oscillations régulières et n'est donc pas constante au cours du temps. La variance mobile varie également de manière importante et périodique.  
Aucune tendance croissante ou décroissante nette n'est observée sur l'ensemble de la période. En revanche, la série présente une forte composante saisonnière. Une saisonnalité journalière de période 48 est visible dans la série originale, ainsi qu'une probable saisonnalité hebdomadaire de période 336, mise en évidence par les variations régulières de la moyenne mobile.

### Question 3

```python
from statsmodels.tsa.seasonal import seasonal_decompose

def display_saisonial_trend(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    result = seasonal_decompose(serie, model="additive", period=48)
    fig = result.plot()
    fig.set_size_inches(15, 10)
    plt.show()

    return result
```

![Décompose](figure/decompose.png)

La décomposition additive avec une période de 48 observations met clairement en évidence une forte saisonnalité journalière. La composante saisonnière présente un motif très régulier et d'amplitude relativement constante tout au long de la période.
La composante de tendance ne présente cependant pas une évolution lente et monotone : elle contient des oscillations régulières importantes. Celles-ci semblent avoir une période d'environ une semaine, ce qui suggère la présence d'une seconde saisonnalité hebdomadaire de période \(48 \times 7 = 336\).
Les résidus sont globalement centrés autour de zéro mais présentent encore des motifs et des valeurs extrêmes périodiques. Ils ne peuvent donc pas être assimilés totalement à un bruit blanc. La décomposition avec une seule saisonnalité journalière ne suffit pas à expliquer complètement la série.

```python
from statsmodels.tsa.seasonal import MSTL

def display_multi_saisonial(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    result = MSTL(serie, periods=(48, 336)).fit()

    result.plot()
    plt.show()
```

![Décompose multi saisonnal](figure/multi_saisonal.png)

La décomposition MSTL permet de distinguer une tendance ainsi que deux composantes saisonnières. La tendance évolue lentement au cours du temps, avec notamment une diminution entre mi-juillet et début août suivie d'une remontée.
Une première saisonnalité de période 48 est très marquée et régulière. Elle correspond à une saisonnalité journalière, les observations étant espacées de 30 minutes.
Une seconde saisonnalité de période 336, soit \(48 \times 7\), apparaît également clairement. Elle met en évidence un comportement hebdomadaire, avec une baisse importante et récurrente à certains moments de chaque semaine.
Enfin, les résidus sont globalement centrés autour de zéro et leur amplitude est nettement plus faible que celle de la série originale. La décomposition explique donc correctement une grande partie de la dynamique de la série. Néanmoins, quelques structures semblent encore présentes dans les résidus et pourraient être étudiées à l'aide de leur fonction d'autocorrélation.

## Partie 2 : Modélisation

### Auto-corrélation

```python
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf

def get_results(dates, data):
    serie = pd.Series(data, index=pd.to_datetime(dates))
    return MSTL(serie, periods=(48, 336)).fit()

result = get_results(dates, data)
residus = result.resid.dropna()

def display_acf_pacf(residus):
    _fig, axes = plt.subplots(2, 1, figsize=(15, 8))
    plot_acf(residus, lags=100, ax=axes[0])
    axes[0].set_title("ACF des résidus")

    plot_pacf(residus, lags=100, ax=axes[1], method="ywm")
    axes[1].set_title("PACF des résidus")

    plt.tight_layout()
    plt.show()
```

![ACF et PACF](figure/acf.png)

L’ACF décroît progressivement sur un grand nombre de retards, tandis que la PACF présente principalement un pic très important au retard 1 puis des valeurs proches de zéro. Ce comportement est caractéristique d’un processus autorégressif d’ordre 1. On peut donc proposer comme première approximation un modèle ARMA(1,0), soit \(p=1\) et \(q=0\).
On observe cependant quelques pics significatifs de la PACF autour des retards 48 et 96, qui correspondent à la périodicité journalière de la série. Cela indique qu’une dépendance saisonnière subsiste et qu’un modèle saisonnier de type SARMA/SARIMA pourrait être plus approprié qu’un simple ARMA.

### Choix des paramètres

```python
from statsmodels.tsa.arima.model import ARIMA

def fit_ARMA(residus, p, q):
    model = ARIMA(residus, order=(p, 0, q))
    return model.fit()

def test_ARMA(train, test, p, q):
    model = fit_ARMA(train, p, q)

    predictions = model.forecast(steps=len(test))

    mae = mean_absolute_error(test, predictions)
    rmse = np.sqrt(mean_squared_error(test, predictions))

    return model.aic, mae, rmse, model.bic


def compare_models(residus):
    split_index = int(len(residus) * 0.8)

    train = residus.iloc[:split_index]
    test = residus.iloc[split_index:]

    results = []

    for p, q in [(x, y) for x in range(3) for y in range(3)]:
        aic, mae, rmse, bic = test_ARMA(train, test, p, q)
        results.append(
            {
                "p": p,
                "q": q,
                "AIC": aic,
                "BIC": bic,
                "MAE": mae,
                "RMSE": rmse,
            }
        )

    return pd.DataFrame(results).sort_values("BIC")
```

La comparaison porte sur les neuf combinaisons \(p,q \in \{0,1,2\}\). Les critères AIC et BIC sont calculés sur les 80 % premiers résidus ; MAE et RMSE portent sur la prévision des 20 % restants. Quelques résultats représentatifs (en MWh pour les erreurs) :

| Modèle | AIC | BIC | MAE | RMSE |
|:---|---:|---:|---:|---:|
| ARMA(0,0) | 45 579,90 | 45 592,05 | 237,21 | 305,05 |
| ARMA(1,0) | 38 234,27 | **38 252,51** | 233,88 | 301,78 |
| ARMA(1,2) | **38 228,06** | 38 258,46 | 234,30 | 302,23 |
| ARMA(2,1) | 38 236,10 | 38 266,49 | **232,60** | **300,52** |

L'AIC retient ARMA(1,2), tandis que le BIC retient ARMA(1,0). ARMA(2,1) a la plus faible erreur sur cette séparation, mais son gain de RMSE face à ARMA(1,0) n'est que de 1,26 MWh (environ 0,42 %). Nous retenons donc ARMA(1,0), cohérent avec la PACF et plus parcimonieux. Ces erreurs concernent uniquement les résidus de la décomposition, pas directement la demande d'électricité ; la décomposition a été calculée avant cette séparation. Le contrôle rétrospectif de la partie 4 réajuste, lui, la décomposition sur les seules données d'entraînement.

## Partie 3 : Diagnostic du modèle

### Question 1 — Résidus et variance

On ajuste ARMA(1,0) aux résidus de MSTL, puis on représente les résidus du modèle et leur variance mobile sur 48 observations :

```python
model = fit_ARMA(residus, 1, 0)
residus_arma = model.resid
save_diagnostic_plots(residus_arma, Path("figure"))
```

![Résidus du modèle et variance mobile](figure/diagnostic_residus.png)

Les résidus sont globalement centrés sur zéro (moyenne observée : −0,21 MWh), sans dérive visible, mais avec quelques valeurs extrêmes. Leur variance mobile fluctue nettement, d'environ 3 000 à plus de 20 000 MWh² : l'hypothèse d'une dispersion constante paraît peu plausible. Ce constat visuel ne remplace pas un test formel d'hétéroscédasticité.

### Question 2 — Blancheur des résidus

Le test de Ljung–Box examine l'hypothèse nulle d'absence d'autocorrélation jusqu'à chaque retard. Avec un degré de liberté retiré pour le paramètre autorégressif, on obtient :

| Retard | Statistique | Valeur p |
|---:|---:|---:|
| 10 | 45,01 | 9,17 × 10⁻⁷ |
| 20 | 66,36 | 3,67 × 10⁻⁷ |
| 48 | 224,27 | 6,12 × 10⁻²⁵ |
| 96 | 594,88 | 2,16 × 10⁻⁷³ |
| 336 | 1 199,59 | 1,34 × 10⁻⁹⁷ |

Toutes les valeurs p sont inférieures à 5 %. L'hypothèse de résidus blancs est donc rejetée, y compris aux horizons journalier et hebdomadaire. ARMA(1,0) ne capture pas toute la dépendance de la série ; il ne peut pas être considéré comme un modèle pleinement validé.

### Question 3 — ACF des résidus

![ACF des résidus ARMA](figure/acf_residus.png)

La plupart des autocorrélations sont proches de zéro, mais plusieurs pics dépassent les bandes de confiance. Les coefficients aux retards 48, 96 et 336 valent respectivement environ −0,156, −0,266 et −0,183. Le modèle laisse donc des motifs liés aux périodes journalière et hebdomadaire. Les tests de Ljung–Box confirment que ces écarts ne sont pas de simples fluctuations isolées.

## Partie 4 : Prévision de la série

### Question 1 — Deux prochains jours

La prévision porte sur 96 demi-heures, du lundi 28 août 2000 à 00 h au mardi 29 août 2000 à 23 h 30. On prolonge la tendance MSTL par la moyenne de ses 48 dernières valeurs, puis on répète les derniers cycles saisonniers de 48 et 336 points. La prévision ARMA(1,0) des résidus est ajoutée à ces trois composantes. Le programme complet est dans [`tp5.py`](tp5.py) et se lance avec `python tp5.py` dans l'environnement du TP.

![Prévision de deux jours et intervalles](figure/prevision_2_jours.png)

Les prévisions reproduisent les creux nocturnes et les pics diurnes attendus pour un lundi et un mardi. Par exemple, la demande prévue est de 21 986 MWh le 28 août à 00 h et de 27 165 MWh le 29 août à 23 h 30.

### Question 2 — Intervalles et fiabilité

Les bornes à 95 % proviennent de [`ARIMAResults.get_forecast`](https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMAResults.get_forecast.html) appliqué aux résidus, puis de l'ajout de la tendance et des saisons prévues. Elles sont **conditionnelles** : elles supposent ces composantes connues, une tendance stable sur deux jours et un modèle ARMA adéquat. Leur largeur augmente avec l'horizon : environ 350 MWh au premier point prévu et 1 140 MWh au dernier.

Un contrôle rétrospectif a été fait sur les deux derniers jours connus : MSTL et ARMA sont réajustés sur les observations antérieures, puis les 96 points suivants sont prévus. On obtient une MAE de 726,7 MWh, une RMSE de 938,3 MWh et seulement 50 % des observations dans les intervalles annoncés à 95 %. Ce seul bloc de validation ne suffit pas à estimer une couverture générale, mais il montre que les intervalles calculés ici sont trop optimistes pour cet exemple. L'autocorrélation résiduelle renforce cette réserve.

### Question 3 — Cohérence avec l'analyse initiale

Les oscillations journalières et le niveau élevé prévu pour les jours ouvrés sont cohérents avec la différence semaine/week-end observée initialement. La tendance étant prolongée à niveau constant, la prévision ne renseigne pas sur une éventuelle évolution à plus long terme. Compte tenu de la non-blancheur des résidus et du contrôle rétrospectif, le modèle donne surtout une forme saisonnière plausible ; ses valeurs ponctuelles et ses intervalles demandent de la prudence.

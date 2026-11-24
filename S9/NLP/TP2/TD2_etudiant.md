---
jupyter:
  jupytext:
    text_representation:
      extension: .md
      format_name: markdown
      format_version: '1.3'
      jupytext_version: 1.19.6
  kernelspec:
    display_name: Python 3
    language: python
    name: python3
---

# TD 2 · Étiquetage grammatical et shallow parsing

**Notebook étudiant · Séance 2 · PyTorch sur CPU · Environ 3 heures**

Prédire le tag grammatical du mot central, comparer des tables d’embeddings,
puis réutiliser l’architecture pour repérer des groupes syntaxiques.


## Préparation

Suivez [la section « Préparation de l’environnement » de l’énoncé](Enonce_TD2_POS_Chunking.pdf), puis exécutez les cellules dans l’ordre.
Complétez chaque fonction **À coder** avant de lancer la cellule de vérification.
Gardez le profil `td` et la graine fixes pendant les comparaisons.
Le profil `complet` utilise tous les blocs de développement et prend plus de temps.

```python
from collections import Counter
from itertools import islice

import numpy as np
import torch
from torch import nn

from telecharger_donnees import ensure_data
from td2_data import (
    BOS, EOS, UNK, Block, POS_TAGS, CHUNK_TAGS, read_blocks, development_split,
    with_token_budget, load_vectors, word_id, training_vocabulary, centre_groups,
    lexical_baseline, accuracy, pos_metrics, repair_iob2, normalize_chunks, chunk_metrics,
)
from td2_models import initial_table, predict_ids, fit_model

PROFILE = "td"        # "td" ou "complet"
SEED = 42
BATCH_SIZE = 1024
MAX_EPOCHS = 4
PATIENCE = 2

if PROFILE not in {"td", "complet"}:
    raise ValueError("Choisir le profil 'td' ou 'complet'.")

torch.set_num_threads(2)
DATA = ensure_data()
_, word_to_id, vectors = load_vectors(DATA)
print(f"PyTorch {torch.__version__} · CPU · profil {PROFILE} · graine {SEED}")
print(f"Table E : {vectors.shape[0]:,} lignes × {vectors.shape[1]} coordonnées")
```

## E1 · Du corpus à une fenêtre d’identifiants

**Fourni.** Les lignes vides délimitent les blocs de contexte. La validation
est tirée par blocs après dédoublonnage. Le test sert à l’évaluation finale (E5).
Observez l’extrait annoté et le tag POS le plus fréquent.

```python
def load_development(filename):
    train, val, audit = development_split(read_blocks(DATA / filename), seed=SEED)
    if PROFILE == "td":
        train = with_token_budget(train, 45_000)
        val = with_token_budget(val, 12_000)
    return train, val, audit

def volume(blocks):
    return f"{len(blocks):,} blocs, {sum(len(block.words) for block in blocks):,} tokens"

pos_train, pos_val, audit = load_development("train.txt")
pos_to_id = {tag: i for i, tag in enumerate(POS_TAGS)}
print("Audit :", audit)
print("Apprentissage :", volume(pos_train))
print("Validation :", volume(pos_val))
print("Extrait :", list(islice(zip(pos_train[0].words, pos_train[0].tags), 8)))
print("Tags fréquents :", Counter(tag for block in pos_train for tag in block.tags).most_common(5))
```

**À coder.** Complétez `make_windows` pour une largeur impaire positive `L`.

1. Pour chaque bloc, encodez `block.words` avec `word_id(word, word_to_id)`
   et ajoutez `L // 2` indices de `BOS` à gauche et de `EOS` à droite.
2. Pour le token d’indice `i`, prenez `padded[i:i + L]` et la cible
   `tag_to_id[block.tags[i]]`. Gardez l’ordre des blocs et des tokens.
3. Renvoyez deux tableaux `np.int64`, `X` de forme `(N, L)` et `y` de forme `(N,)`.

Avec `L = 3`, la première fenêtre de « une voiture roule » représente
`[<s>, une, voiture]` et sa cible est l’indice de `DET`.

```python
def make_windows(blocks, width, word_to_id, tag_to_id):
       if width < 1 or width % 2 == 0:
           raise ValueError("La largeur doit être positive et impaire.")
       half = width // 2
       X, y = [], []
       for block in blocks:
           ids = [word_id(word, word_to_id) for word in block.words]
           padded = [word_to_id[BOS]] * half + ids + [word_to_id[EOS]] * half
           for i in range(len(ids)):
               X.append(padded[i:i + width])
               y.append(tag_to_id[block.tags[i]])
       return (
           np.asarray(X, dtype=np.int64).reshape(len(X), width),
           np.asarray(y, dtype=np.int64),
       )
```

```python
toy_ids = {BOS: 0, EOS: 1, UNK: 2, "une": 3, "voiture": 4, "roule": 5}
toy = [Block(("une", "voiture", "roule"), ("DET", "NC", "V")),
       Block(("mot-inconnu",), ("NC",))]
x_toy, y_toy = make_windows(toy, 3, toy_ids, pos_to_id)
assert np.issubdtype(x_toy.dtype, np.integer) and np.issubdtype(y_toy.dtype, np.integer)
assert x_toy.tolist() == [[0, 3, 4], [3, 4, 5], [4, 5, 1], [0, 2, 1]]
assert y_toy.tolist() == [pos_to_id[t] for t in ("DET", "NC", "V", "NC")]
assert make_windows(toy[1:], 5, toy_ids, pos_to_id)[0].tolist() == [[0, 0, 2, 1, 1]]
x, y = make_windows(pos_train, 5, word_to_id, pos_to_id)
print(f"X {x.shape} · y {y.shape} · test des frontières réussi.")
```

**Votre réponse E1.** Décrivez une ligne de `X`, une valeur de `y`
et le rôle des identifiants de bord.

Une ligne de X contient les identifiants des mots d’une fenêtre centrée sur le mot à étiqueter. Par
exemple, avec une largeur de 3, [0, 3, 4] représente [BOS, une, voiture].
La valeur de y correspondante est l’identifiant de l’étiquette grammaticale du mot central : ici,
pos_to_id["DET"] pour « une ».
BOS et EOS remplacent les voisins manquants au début et à la fin de chaque bloc. Ils gardent les
fenêtres à la même largeur sans prendre de mots dans un bloc voisin.


## E2 · Classifieur POS à fenêtre fixe

**À coder.** Complétez `build_tagger` avec un `nn.Sequential`. `B` désigne
la taille du lot, `L = width` et `d = table.shape[1]`.

| Couche | Indice PyTorch | Forme en sortie |
| --- | --- | --- |
| Embedding | `nn.Embedding.from_pretrained(torch.tensor(table), freeze=not trainable)` | `(B, L, d)` |
| Concaténation | `nn.Flatten(start_dim=1)` | `(B, L * d)` |
| Couche cachée | `nn.Linear`, `nn.ReLU()`, `nn.Dropout(0.2)` | `(B, 64)` |
| Sortie | `nn.Linear` de 64 vers `n_classes` | `(B, n_classes)` |

`torch.tensor` copie la matrice pour que chaque modèle ait ses propres poids.
La dernière couche renvoie directement les logits.

[Documentation de l’embedding](https://docs.pytorch.org/docs/2.15/generated/torch.nn.Embedding.html#torch.nn.Embedding.from_pretrained) · [Exemple de modèle séquentiel](https://docs.pytorch.org/tutorials/beginner/basics/buildmodel_tutorial.html)

```python
  def build_tagger(table, width, n_classes, trainable):
       dim = table.shape[1]
       return nn.Sequential(
           nn.Embedding.from_pretrained(torch.tensor(table), freeze=not trainable),
           nn.Flatten(start_dim=1),
           nn.Linear(width * dim, 64),
           nn.ReLU(),
           nn.Dropout(0.2),
           nn.Linear(64, n_classes),
       )
```

```python
probe = torch.tensor(x_toy[:2], dtype=torch.long)
for trainable in (False, True):
    model_check = build_tagger(vectors[:len(toy_ids)], 3, len(POS_TAGS), trainable)
    with torch.inference_mode():
        logits = model_check.eval()(probe)
    assert logits.shape == (2, len(POS_TAGS)), "Il faut un logit par exemple et par classe."
    embedding = next(layer for layer in model_check.modules() if isinstance(layer, nn.Embedding))
    assert embedding.weight.requires_grad == trainable, "Vérifiez l'option freeze."
    torch.testing.assert_close(embedding.weight.detach(), torch.tensor(vectors[:len(toy_ids)]))
del model_check, logits, embedding
print("Forme des logits, initialisation et gel vérifiés.")
```

**Fourni.** `fit_model` convertit les lots en tenseurs, entraîne avec Adam et
`nn.CrossEntropyLoss` sur des cibles entières, puis restaure les meilleurs
poids selon le score de validation. Il lance au plus quatre époques par essai.

```python
def run_experiment(train, val, tags, width, mode, score):
    tag_to_id = {tag: i for i, tag in enumerate(tags)}
    train_set = make_windows(train, width, word_to_id, tag_to_id)
    val_set = make_windows(val, width, word_to_id, tag_to_id)
    table = initial_table(vectors, mode, SEED)
    print(f"Largeur {width} · {mode}")
    model, report = fit_model(
        lambda: build_tagger(table, width, len(tags), mode != "preentraine_gele"),
        train_set, val_set, score, seed=SEED, max_epochs=MAX_EPOCHS,
        batch_size=BATCH_SIZE, patience=PATIENCE,
    )
    return {"width": width, "mode": mode, "model": model, **report}

def best_candidate(candidates):
    return max(candidates, key=lambda row: (row["score"], -row["secondes"]))

def show_candidates(candidates):
    print(f"{'Largeur':>7}  {'Table':<20}  {'Validation':>11}  {'Époque':>6}  {'Temps (s)':>9}")
    for row in candidates:
        print(
            f"{row['width']:>7}  {row['mode']:<20}  {row['score']:>11.4f}"
            f"  {row['epoque']:>6}  {row['secondes']:>9.1f}"
        )
```

**Votre réponse E2.** Calculez le nombre de paramètres ajustables pour
`L = 5`, `d = 50` et 29 classes, avec une table ajustable puis gelée.
Expliquez ce que `Flatten` fait de l’ordre des mots et le rôle de `Dropout`.

- Table gelée : 17 949 paramètres ajustables. La couche cachée a 250 × 64 + 64 = 16 064 paramètres et la couche de sortie 64 × 29 + 29 = 1 885, biais compris.
- Table ajustable : 5 018 099 paramètres ajustables. On ajoute les 100 003 × 50 = 5 000 150 coefficients de la table d’embeddings du TP.
Flatten concatène les cinq embeddings dans l’ordre des mots : chaque position garde sa place dans le vecteur de 250 valeurs. Dropout(0.2) met aléatoirement à zéro 20 % des activations cachées en moyenne pendant l’entraînement pour limiter le surapprentissage. Il est désactivé en évaluation


## E3 · Fenêtre, initialisation et centres non vus

1. Formulez une hypothèse sur la largeur, puis lancez les essais **3, 5 et 7**
   avec la table aléatoire ajustable.

Je m’attends à ce que la largeur 5 soit un bon compromis : elle donne plus de contexte que 3 sans inclure autant de mots éloignés que 7.

2. À la largeur gagnante, comparez la table aléatoire aux vecteurs fournis
   gelés puis ajustables. Gardez les données, la graine et le budget fixes.
3. Retenez le modèle qui maximise l’accuracy de validation, puis départagez
   les ex æquo par le temps d’entraînement.

La référence lexicale prédit le tag majoritaire du mot central, ou le tag
global majoritaire si le mot est absent de l’apprentissage.

```python
_, pos_y_val = make_windows(pos_val, 5, word_to_id, pos_to_id)
pos_baseline_val = lexical_baseline(pos_train, pos_val, pos_to_id)
print(f"Accuracy de validation de la référence lexicale : {accuracy(pos_y_val, pos_baseline_val):.4f}")

widths = [3, 5, 7]
width_candidates = [
    run_experiment(pos_train, pos_val, POS_TAGS, width, "aleatoire", accuracy)
    for width in widths
]
show_candidates(width_candidates)
pos_width_winner = best_candidate(width_candidates)
```

```python
pos_width = pos_width_winner["width"]
pos_candidates = [pos_width_winner] + [
    run_experiment(pos_train, pos_val, POS_TAGS, pos_width, mode, accuracy)
    for mode in ("preentraine_gele", "preentraine_ajuste")
]
show_candidates(pos_candidates)
pos_selected = best_candidate(pos_candidates)
```

Un **centre non vu** est une forme en minuscules absente de l’apprentissage
supervisé. Le tableau distingue les formes couvertes par le vocabulaire
fourni de celles encodées avec l’identifiant inconnu `UNK`.
Le macro-F1 fait la moyenne des F1 des tags présents dans la référence.

```python
def compare_pos_groups(blocks, train, reference, predictions):
    groups = centre_groups(blocks, training_vocabulary(train), word_to_id)
    for name, y_pred in predictions.items():
        metrics, macro_f1 = pos_metrics(reference, y_pred, groups, len(POS_TAGS))
        print(f"{name} · macro-F1 {macro_f1:.4f}")
        for group, row in metrics.items():
            value = f"{row['accuracy']:.4f}" if row["n"] else "—"
            print(f"  {group:<24} {value:>6}  (n={row['n']:,})")

pos_x_val, pos_y_val = make_windows(pos_val, pos_width, word_to_id, pos_to_id)
pos_val_predictions = {"Référence lexicale": pos_baseline_val}
pos_val_predictions.update({
    row["mode"]: predict_ids(row["model"], pos_x_val, batch_size=BATCH_SIZE)
    for row in pos_candidates
})
compare_pos_groups(pos_val, pos_train, pos_y_val, pos_val_predictions)
```

**Votre réponse E3.** Justifiez la largeur et la table retenues.
Comparez-les à la référence lexicale avec l’accuracy globale, le macro-F1
et l’accuracy des centres non vus. Appuyez-vous sur les effectifs affichés.

Je retiens la fenêtre de 7 mots : parmi les largeurs 3, 5 et 7 testées avec la table aléatoire, c’est celle qui donne la meilleure accuracy de validation. À cette largeur, la table préentraînée ajustable arrive en tête avec 82,40 %, contre 74,89 % pour la table gelée et 74,47 % pour la table aléatoire.

Sur les 11 999 tokens de validation, la référence lexicale reste meilleure que le modèle retenu, en accuracy (84,97 % contre 82,40 %) comme en macro-F1 (0,7340 contre 0,4239).

En revanche, sur les 1 731 tokens dont le mot central n’a pas été vu à l’entraînement, le modèle at eint 74,47 %, contre 53,96 % pour la référence. Sur les 1 581 qui disposent d’un vecteur préentraîné, il atteint 75,14 % contre 53,51 %. Le modèle peut donc mieux étiqueter un mot non vu en utilisant son vecteur et son contexte, là où la référence prédit toujours le tag global le plus fréquent.

## E4 · Shallow parsing et qualité des segments

Un nouveau modèle prédit 15 étiquettes BIO avec la même architecture.
Pour « La petite voiture roule . », `B-NP I-NP I-NP B-VN O` indique le début
d’un groupe nominal, sa continuation, le début d’un groupe verbal, puis
un token hors groupe.

**Fourni.** La normalisation IOB2 transforme un `I-X` en `B-X` si le tag
précédent est absent, vaut `O` ou désigne un autre type. La règle s’applique
aux références et aux prédictions, bloc par bloc.

```python
chunk_train_raw, chunk_val_raw, _ = load_development("train_chunk.txt")
assert [block.words for block in pos_train] == [block.words for block in chunk_train_raw]
assert [block.words for block in pos_val] == [block.words for block in chunk_val_raw]
chunk_train, changed_train = normalize_chunks(chunk_train_raw)
chunk_val, changed_val = normalize_chunks(chunk_val_raw)
chunk_to_id = {tag: i for i, tag in enumerate(CHUNK_TAGS)}
print(f"Normalisation des références : {changed_train:,} tags d'entraînement et {changed_val:,} de validation modifiés.")
```

**À coder.** `bio_spans(tags)` reçoit les tags normalisés d’un bloc et renvoie
un ensemble de triplets `(début, fin_exclue, type)` indexés à partir de 0.
Parcourez les tags avec `enumerate`. Fermez le groupe ouvert sur `O`,
sur tout nouveau `B-X` ou en fin de bloc. `B-X` ouvre ensuite un groupe
de type `X` et `I-X` le prolonge.

Pour `[B-NP, I-NP, O]`, la sortie attendue est `{(0, 2, "NP")}`.

```python
def bio_spans(tags):
       spans = set()
       start = None
       kind = None
       for i, tag in enumerate(tags):
           if tag == "O" or tag.startswith("B-"):
               if start is not None:
                   spans.add((start, i, kind))
                   start = None
               if tag.startswith("B-"):
                   start = i
                   kind = tag[2:]
       if start is not None:
           spans.add((start, len(tags), kind))
       return spans
```

```python
assert bio_spans(("O", "B-NP", "I-NP", "B-VN")) == {(1, 3, "NP"), (3, 4, "VN")}
assert bio_spans(("B-NP", "B-NP", "O")) == {(0, 1, "NP"), (1, 2, "NP")}
assert bio_spans(("O", "O")) == set()
assert bio_spans(()) == set()
print("Extraction des segments vérifiée.")
```

**À mesurer.** À la largeur POS retenue, comparez la référence tout `O`
à deux modèles, l’un initialisé au hasard et l’autre avec les vecteurs fournis.
Pour ces vecteurs, reprenez le réglage de gel retenu en POS ou utilisez
une table ajustable si la table aléatoire a gagné.
Choisissez sur le micro-F1 de validation. Un segment est correct si ses
deux bornes et son type correspondent à la référence. Le micro-F1 agrège
les comptes de segments sur tous les blocs.

```python
def span_score(y_true, y_pred):
    return chunk_metrics(y_true, y_pred, chunk_val, bio_spans)["f1"]

def show_chunk_metrics(name, scores):
    print(f"{name} · précision {scores['precision']:.4f} · rappel {scores['recall']:.4f}")
    print(f"  F1 segment {scores['f1']:.4f} · accuracy token brute {scores['accuracy']:.4f}")
    print(
        f"  Segments prédits {scores['segments prédits']:,} · référence "
        f"{scores['segments référence']:,} · transitions invalides {scores['transitions invalides']:,}"
    )

_, chunk_y_val = make_windows(chunk_val, pos_width, word_to_id, chunk_to_id)
all_o = np.full_like(chunk_y_val, chunk_to_id["O"])
show_chunk_metrics("Référence tout O", chunk_metrics(chunk_y_val, all_o, chunk_val, bio_spans))

# Si le POS a retenu une table aléatoire, tester les vecteurs ajustables en plus.
transfer_mode = pos_selected["mode"]
if transfer_mode == "aleatoire":
    transfer_mode = "preentraine_ajuste"
chunk_candidates = [
    run_experiment(chunk_train, chunk_val, CHUNK_TAGS, pos_width, mode, span_score)
    for mode in ("aleatoire", transfer_mode)
]
show_candidates(chunk_candidates)
chunk_selected = best_candidate(chunk_candidates)
chunk_x_val, _ = make_windows(chunk_val, pos_width, word_to_id, chunk_to_id)
chunk_pred_val = predict_ids(chunk_selected["model"], chunk_x_val, batch_size=BATCH_SIZE)
show_chunk_metrics("Modèle retenu", chunk_metrics(chunk_y_val, chunk_pred_val, chunk_val, bio_spans))
```

**Votre réponse E4.** Justifiez le modèle retenu. Expliquez pourquoi
la référence tout `O` peut avoir une accuracy positive et un F1 segment nul.
Donnez un exemple où une erreur de borne suffit à faire manquer un segment.

À largeur 7, je retiens le modèle préentraîné ajustable, car il obtient le meilleur micro-F1 sur les segments en validation.

La référence tout O a une accuracy positive parce qu’elle étiquette correctement les tokens réellement hors segment. En revanche, elle ne prédit aucun segment : son F1 segment est donc nul.

Par exemple, si la référence est B-NP I-NP O et la prédiction B-NP O O, le modèle prédit (0, 1, "NP") au lieu de (0, 2, "NP"). Le type et le début sont corrects, mais la borne de fin diffère : le segment n’est pas compté comme correct.

## E5 · Évaluation finale et analyse d’erreurs

**À faire après la sélection.** Notez dans le rendu les deux configurations
retenues à partir de la validation. Exécutez ensuite cette section une fois
pour lire les résultats sur les fichiers test du dépôt.

```python
print("POS retenu :", pos_selected["width"], pos_selected["mode"])
print("Chunking retenu :", chunk_selected["width"], chunk_selected["mode"])

pos_test = read_blocks(DATA / "test.txt")
pos_x_test, pos_y_test = make_windows(pos_test, pos_selected["width"], word_to_id, pos_to_id)
pos_pred_test = predict_ids(pos_selected["model"], pos_x_test, batch_size=BATCH_SIZE)
compare_pos_groups(
    pos_test, pos_train, pos_y_test,
    {"Référence lexicale": lexical_baseline(pos_train, pos_test, pos_to_id), "POS retenu": pos_pred_test},
)

chunk_test, changed_test = normalize_chunks(read_blocks(DATA / "test_chunk.txt"))
chunk_x_test, chunk_y_test = make_windows(
    chunk_test, chunk_selected["width"], word_to_id, chunk_to_id,
)
chunk_pred_test = predict_ids(chunk_selected["model"], chunk_x_test, batch_size=BATCH_SIZE)
print(f"Chunking — {changed_test:,} tags test normalisés.")
show_chunk_metrics("Chunking — référence tout O", chunk_metrics(
    chunk_y_test, np.full_like(chunk_y_test, chunk_to_id["O"]), chunk_test, bio_spans,
))
show_chunk_metrics(
    "Chunking — modèle retenu", chunk_metrics(chunk_y_test, chunk_pred_test, chunk_test, bio_spans),
)
```

```python
pos_pairs = Counter(
    (POS_TAGS[truth], POS_TAGS[pred])
    for truth, pred in zip(pos_y_test, pos_pred_test) if truth != pred
)
print("Confusions POS (référence, prédiction) :", pos_pairs.most_common(5))

def show_first_error(blocks, y_true, y_pred, tags):
    offset = 0
    for block in blocks:
        end = offset + len(block.words)
        mistakes = np.flatnonzero(y_true[offset:end] != y_pred[offset:end])
        if len(mistakes):
            local = int(mistakes[0])
            print(f"{'Token':<20} {'Référence':<14} Prédiction")
            for i in range(max(0, local - 3), min(len(block.words), local + 5)):
                print(
                    f"{block.words[i]:<20} {tags[y_true[offset + i]]:<14} "
                    f"{tags[y_pred[offset + i]]}"
                )
            return
        offset = end

show_first_error(pos_test, pos_y_test, pos_pred_test, POS_TAGS)
print()

offset = 0
for block in chunk_test:
    end = offset + len(block.words)
    pred_tags, _ = repair_iob2(tuple(CHUNK_TAGS[i] for i in chunk_pred_test[offset:end]))
    offset = end
    if len(block.words) > 45:
        continue
    reference, predicted = bio_spans(block.tags), bio_spans(pred_tags)
    if reference == predicted:
        continue
    print("Bloc de chunking :", " ".join(block.words))
    for name, spans in (("Segments manqués", reference - predicted),
                        ("Segments en trop", predicted - reference)):
        print(name, [
            (" ".join(block.words[start:stop]), kind, (start, stop))
            for start, stop, kind in sorted(spans)[:4]
        ])
    break
```

**Rendu.** Joignez le notebook complété et une synthèse d’une page.
Notez le profil et la graine. Donnez les tableaux de validation qui
justifient vos choix et les résultats test avec leurs effectifs. Commentez
une confusion POS et un segment manqué ou prédit en trop.

**Facultatif.** Répétez la comparaison avec trois graines et résumez la
moyenne et l’écart-type en validation, ou essayez une table Word2Vec
entraînée sur les textes d’apprentissage.

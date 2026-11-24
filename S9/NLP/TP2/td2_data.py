"""Lecture des corpus, partitions et mesures du TD."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import re

import numpy as np


BOS, EOS, UNK = "<s>", "</s>", "UUUNKKK"
POS_TAGS = tuple(
    "ADJ ADJWH ADV ADVWH CC CLO CLR CLS CS DET DETWH ET I NC NPP P P+D "
    "P+PRO PONCT PREF PRO PROREL PROWH VINF VPR VPP V VS VIMP".split()
)
CHUNK_TAGS = ("O",) + tuple(
    f"{prefix}-{kind}"
    for kind in ("NP", "AP", "CONJ", "AdP", "VN", "PP", "UNKNOWN")
    for prefix in ("B", "I")
)

# Bloc textuel commun aux fichiers train et test de la révision distribuée.
# Son retrait de train permet de garder les étiquettes du test fermées.
SHARED_BLOCK = "dcbc04889962fa5a9c3c90d100bc1dd926364912252f1c39e1f826c1f91d6412"


@dataclass(frozen=True)
class Block:
    words: tuple[str, ...]
    tags: tuple[str, ...]


def read_blocks(path):
    """Lit deux colonnes TSV. La ligne vide marque une frontière de bloc."""
    blocks, words, tags = [], [], []
    with path.open(encoding="utf-8") as source:
        for number, raw in enumerate(source, 1):
            line = raw.strip()
            if not line or line.startswith("-DOCSTART-\t"):
                if words:
                    blocks.append(Block(tuple(words), tuple(tags)))
                    words, tags = [], []
                continue
            columns = line.split("\t")
            if len(columns) != 2 or not all(columns):
                raise ValueError(f"{path.name}:{number}, deux colonnes attendues.")
            word, tag = columns
            words.append(word)
            tags.append(tag.partition("|")[0].replace("_", ""))
    if words:
        blocks.append(Block(tuple(words), tuple(tags)))
    if not blocks:
        raise ValueError(f"Aucun bloc dans {path}.")
    return blocks


def block_key(block):
    return tuple(word.lower() for word in block.words)


def development_split(blocks, seed=42):
    """Retire le chevauchement audité et les doublons exacts, puis sépare par bloc."""
    unique = {}
    excluded = duplicates = 0
    for block in blocks:
        key = block_key(block)
        if sha256("\n".join(key).encode("utf-8")).hexdigest() == SHARED_BLOCK:
            excluded += 1
            continue
        if key in unique:
            if unique[key].tags != block.tags:
                raise ValueError("Deux annotations différentes pour un même bloc.")
            duplicates += 1
            continue
        unique[key] = block
    blocks = list(unique.values())
    if len(blocks) < 2:
        raise ValueError("Il faut au moins deux blocs après dédoublonnage.")
    order = np.random.default_rng(seed).permutation(len(blocks))
    val_size = max(1, round(0.2 * len(blocks)))
    train = [blocks[i] for i in order[val_size:]]
    val = [blocks[i] for i in order[:val_size]]
    return train, val, {"doublons retirés": duplicates, "chevauchements écartés": excluded}


def with_token_budget(blocks, budget):
    """Prend des blocs entiers dans l'ordre déjà mélangé, dans la limite donnée."""
    if budget is None:
        return blocks
    chosen = []
    for block in blocks:
        if len(block.words) <= budget:
            chosen.append(block)
            budget -= len(block.words)
    if not chosen:
        raise ValueError("Budget insuffisant pour un bloc complet.")
    return chosen


def load_vectors(directory):
    words = (directory / "vocab.txt").read_text(encoding="utf-8").splitlines()
    vectors = np.loadtxt(directory / "wordVectors.txt", dtype=np.float32)
    word_to_id = {word: idx for idx, word in enumerate(words)}
    if vectors.shape != (len(words), 50) or len(word_to_id) != len(words):
        raise ValueError("Le vocabulaire et la table à 50 dimensions doivent être alignés.")
    return words, word_to_id, vectors


def word_id(word, word_to_id):
    """Applique la convention du corpus pour les mots inconnus et les nombres."""
    word = word.lower()
    if word in word_to_id:
        return word_to_id[word]
    if not any(char.isalpha() for char in word):
        word = re.sub(r"\d", "NB", word)
        if word.startswith("NB"):
            word = word.replace(".", "").replace(",", "")
    return word_to_id.get(word, word_to_id[UNK])


def training_vocabulary(blocks):
    return {word.lower() for block in blocks for word in block.words}


def centre_groups(blocks, train_words, word_to_id):
    """Masques dans l'ordre des cibles, avant toute réduction vers UNK."""
    words = [word for block in blocks for word in block.words]
    unseen = np.array([word.lower() not in train_words for word in words], dtype=bool)
    unknown = np.array([word_id(word, word_to_id) == word_to_id[UNK] for word in words], dtype=bool)
    return {
        "tous": np.ones(len(words), dtype=bool),
        "centres non vus": unseen,
        "non vus avec vecteur": unseen & ~unknown,
        "non vus sans vecteur": unseen & unknown,
    }


def lexical_baseline(train, evaluation, tag_to_id):
    """Tag POS le plus fréquent pour le mot central, puis majorité globale."""
    counts = defaultdict(Counter)
    overall = Counter()
    for block in train:
        for word, tag in zip(block.words, block.tags):
            counts[word.lower()][tag] += 1
            overall[tag] += 1
    majority = overall.most_common(1)[0][0]
    by_word = {word: tags.most_common(1)[0][0] for word, tags in counts.items()}
    return np.array(
        [tag_to_id[by_word.get(word.lower(), majority)] for block in evaluation for word in block.words]
    )


def accuracy(y_true, y_pred):
    return float(np.mean(y_true == y_pred)) if len(y_true) else float("nan")


def pos_metrics(y_true, y_pred, groups, n_tags):
    """Accuracy par groupe et macro-F1 sur les classes présentes dans la référence."""
    scores = {
        name: {"n": int(mask.sum()), "accuracy": accuracy(y_true[mask], y_pred[mask])}
        for name, mask in groups.items()
    }
    counts = np.bincount(n_tags * y_true + y_pred, minlength=n_tags**2).reshape(n_tags, n_tags)
    true_count, pred_count = counts.sum(axis=1), counts.sum(axis=0)
    observed = true_count > 0
    f1 = 2 * counts.diagonal()[observed] / (true_count + pred_count)[observed]
    return scores, float(f1.mean())


def repair_iob2(tags):
    """Traite un I-X sans B-X ou I-X juste avant comme un début de groupe."""
    fixed = []
    previous_type = None
    repairs = 0
    for tag in tags:
        if tag == "O":
            previous_type = None
        else:
            prefix, kind = tag.split("-", 1)
            if prefix == "I" and kind != previous_type:
                tag = f"B-{kind}"
                repairs += 1
            previous_type = kind
        fixed.append(tag)
    return tuple(fixed), repairs


def normalize_chunks(blocks):
    normalized, count = [], 0
    for block in blocks:
        tags, repairs = repair_iob2(block.tags)
        normalized.append(Block(block.words, tags))
        count += repairs
    return normalized, count


def chunk_metrics(y_true, y_pred, blocks, decode_spans):
    """Micro P/R/F1 par correspondance exacte de (début, fin, type) dans chaque bloc."""
    if len(y_true) != len(y_pred) or len(y_true) != sum(len(block.words) for block in blocks):
        raise ValueError("La référence et la prédiction doivent avoir une valeur par token.")
    correct = predicted = gold = invalid = offset = 0
    for block in blocks:
        end = offset + len(block.words)
        reference = tuple(CHUNK_TAGS[i] for i in y_true[offset:end])
        raw_prediction = tuple(CHUNK_TAGS[i] for i in y_pred[offset:end])
        prediction, repairs = repair_iob2(raw_prediction)
        gold_spans = decode_spans(reference)
        pred_spans = decode_spans(prediction)
        correct += len(gold_spans & pred_spans)
        predicted += len(pred_spans)
        gold += len(gold_spans)
        invalid += repairs
        offset = end
    return {
        "precision": correct / predicted if predicted else 0.0,
        "recall": correct / gold if gold else 0.0,
        "f1": 2 * correct / (predicted + gold) if predicted + gold else 0.0,
        "accuracy": accuracy(y_true, y_pred),
        "transitions invalides": invalid,
        "segments prédits": predicted,
        "segments référence": gold,
    }

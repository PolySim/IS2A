"""Boucles PyTorch d'entraînement et d'inférence fournies pour le TD."""

from copy import deepcopy
from time import perf_counter

import numpy as np
import torch


def initial_table(vectors, mode, seed):
    """Fournit une copie indépendante de la table pour chaque essai."""
    if mode == "aleatoire":
        return np.random.default_rng(seed).normal(0, vectors.std(), vectors.shape).astype("float32")
    if mode in ("preentraine_gele", "preentraine_ajuste"):
        return vectors.copy()
    raise ValueError(f"Mode de table inconnu {mode!r}.")


def predict_ids(model, features, batch_size=1024):
    """Renvoie un indice de classe par ligne, dans l'ordre des entrées."""
    model.eval()
    predictions = []
    with torch.inference_mode():
        for start in range(0, len(features), batch_size):
            batch = torch.from_numpy(features[start:start + batch_size]).long()
            predictions.append(model(batch).argmax(dim=1).cpu().numpy())
    return np.concatenate(predictions)


def fit_model(
    build_model, train, validation, score, *,
    seed=42, max_epochs=4, patience=2, batch_size=1024,
):
    """Maximise le score de validation et restaure les meilleurs poids."""
    torch.manual_seed(seed)
    model = build_model()
    x_train, y_train = train
    x_val, y_val = validation
    order_rng = np.random.default_rng(seed)
    optimizer = torch.optim.Adam(
        (parameter for parameter in model.parameters() if parameter.requires_grad),
        lr=1e-3, eps=1e-7,
    )
    criterion = torch.nn.CrossEntropyLoss()

    best_score, best_epoch, history = -np.inf, 0, []
    started = perf_counter()
    for epoch in range(1, max_epochs + 1):
        started_epoch = perf_counter()
        order = order_rng.permutation(len(x_train))
        model.train()
        cumulative_loss = 0.0
        for start in range(0, len(order), batch_size):
            indices = order[start:start + batch_size]
            x = torch.from_numpy(x_train[indices]).long()
            y = torch.from_numpy(y_train[indices]).long()
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(x), y)
            loss.backward()
            optimizer.step()
            cumulative_loss += loss.item() * len(indices)
        train_loss = cumulative_loss / len(order)

        prediction = predict_ids(model, x_val, batch_size)
        val_score = score(y_val, prediction)
        history.append((epoch, train_loss, val_score))
        print(
            f"  époque {epoch:2d}  perte {train_loss:.3f}  "
            f"validation {val_score:.4f}  ({perf_counter() - started_epoch:.1f} s)",
            flush=True,
        )
        if val_score > best_score:
            best_score, best_epoch = val_score, epoch
            best_weights = deepcopy(model.state_dict())
        if epoch - best_epoch >= patience:
            break

    model.load_state_dict(best_weights)
    return model, {
        "score": best_score, "epoque": best_epoch, "secondes": perf_counter() - started,
        "historique": history,
    }

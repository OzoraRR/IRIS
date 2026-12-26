"""A small texture MLP ensemble, trained with weighted binary cross entropy."""

import numpy as np
from pathlib import Path

DEFAULT = Path.home() / ".local/share/iris/research/pad-v1.npz"


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def forward(x, params):
    w, b, v, c = params
    hidden = np.maximum(0, x @ w + b)
    return hidden, sigmoid(hidden @ v + c)


def weights(meta):
    groups = meta[:, 3] == "live"
    clips = np.array([":".join(row[1:3]) for row in meta])
    result = np.zeros(len(meta), dtype=np.float32)
    for mask in (groups, ~groups):
        ids, counts = np.unique(clips[mask], return_counts=True)
        if not len(ids):
            raise ValueError("Both classes required")
        result[mask] = (
            len(meta) / 2 / len(ids) / counts[np.searchsorted(ids, clips[mask])]
        )
    return result


def fit(x, meta, dev, validation, seed, epochs=70):
    rng = np.random.default_rng(seed)
    y = (meta[:, 3] == "live").astype(np.float32)
    vy = (validation[:, 3] == "live").astype(np.float32)
    sw, vw = weights(meta), weights(validation)
    d = x.shape[1]
    p = [
        rng.normal(0, (2 / d) ** 0.5, (d, 64)).astype("f"),
        np.zeros(64, "f"),
        rng.normal(0, 0.125, 64).astype("f"),
        np.zeros(1, "f"),
    ]
    mom = [np.zeros_like(t) for t in p]
    var = [np.zeros_like(t) for t in p]
    best = np.inf
    step = 0
    for epoch in range(epochs):
        permutation = rng.permutation(len(y))
        for start in range(0, len(y), 64):
            step += 1
            idx = permutation[start : start + 64]
            batch = x[idx]
            hidden, pred = forward(batch, p)
            delta = (pred - y[idx]) * sw[idx] / len(idx)
            dh = delta[:, None] * p[2] * (hidden > 0)
            grads = [
                batch.T @ dh + 0.0005 * p[0],
                dh.sum(0),
                hidden.T @ delta + 0.0005 * p[2],
                delta.sum(keepdims=True),
            ]
            for param, m, v, g in zip(p, mom, var, grads):
                m *= 0.9
                m += 0.1 * g
                v *= 0.999
                v += 0.001 * g * g
                param -= (
                    0.001
                    * (m / (1 - 0.9**step))
                    / (np.sqrt(v / (1 - 0.999**step)) + 1e-8)
                )
        prob = forward(dev, p)[1]
        loss = -np.mean(vw * np.log(np.clip(np.where(vy, prob, 1 - prob), 1e-7, 1)))
        if loss < best:
            best = loss
            checkpoint = [a.copy() for a in p]
            chosen = epoch + 1
    return checkpoint, chosen


def predict(x, model):
    z = np.clip((x - model["mu"]) / model["sd"], -5, 5)
    return np.mean([forward(z, p)[1] for p in zip(*(model[k] for k in "wbvc"))], axis=0)


def load(path=DEFAULT):
    with np.load(path, allow_pickle=False) as a:
        model = dict(a)
    if not all(np.isfinite(v).all() for v in model.values()) or np.any(
        model["sd"] <= 0
    ):
        raise ValueError("Invalid model")
    return model

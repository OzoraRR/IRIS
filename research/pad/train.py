import argparse, json, os
from pathlib import Path
import numpy as np
from .model import DEFAULT, fit, predict


def clips(meta, score):
    buckets = {}
    for row, s in zip(meta, score, strict=True):
        buckets.setdefault(tuple(row), []).append(s)
    return np.array([row[-1] for row in buckets]), np.array(
        [np.median(vals) for vals in buckets.values()]
    )


def metrics(labels, values, cut):
    if not np.isfinite(values).all():
        raise ValueError("Invalid scores")
    live = labels == "live"
    if not live.any() or live.all():
        raise ValueError("Both classes required")
    accept = values >= cut
    ap = float(accept[~live].mean())
    bp = float((~accept[live]).mean())
    return dict(
        clips=len(labels),
        apcer=ap,
        bpcer=bp,
        acer=(ap + bp) / 2,
        by_type={
            str(k): dict(
                accepted=int(accept[labels == k].sum()), total=int((labels == k).sum())
            )
            for k in np.unique(labels)
        },
    )


def choose(labels, scores):
    unique = np.unique(scores)
    cuts = np.r_[
        0, (unique[:-1] + unique[1:]) / 2, np.nextafter(float(unique[-1]), np.inf)
    ]

    def cost(t):
        m = metrics(labels, scores, float(t))
        return m["acer"], m["apcer"], abs(t - 0.5)

    return float(min(cuts, key=cost))


def train(meta, x):
    if not np.isfinite(x).all():
        raise ValueError("Unscored frames need explicit handling")
    if len(set(meta[:, 1])) != 50 or any(
        len(set(meta[meta[:, 1] == p, 0])) > 1 for p in set(meta[:, 1])
    ):
        raise ValueError("Expected disjoint subjects")
    tr, dev, test = [meta[:, 0] == s for s in ("train", "validation", "test")]
    mu = x[tr].mean(0)
    sd = np.maximum(x[tr].std(0), 1e-5)
    normalize = lambda a: np.clip((a - mu) / sd, -5, 5)
    runs = [
        fit(normalize(x[tr]), meta[tr], normalize(x[dev]), meta[dev], s)
        for s in (5, 17, 41)
    ]
    model = dict(mu=mu, sd=sd)
    for key, layer in zip("wbvc", zip(*(params for params, _ in runs))):
        model[key] = np.stack(layer)
    labels, values = clips(meta[dev], predict(x[dev], model))
    cut = choose(labels, values)
    model["cut"] = np.array(cut)
    report = {
        "epochs": [e for _, e in runs],
        "validation": metrics(labels, values, cut),
    }
    # Evaluate only after model selection and operating point are frozen.
    labels, values = clips(meta[test], predict(x[test], model))
    report["test"] = metrics(labels, values, cut)
    return model, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("features", type=Path)
    parser.add_argument("--out", type=Path, default=DEFAULT)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    with np.load(args.features, allow_pickle=False) as data:
        model, report = train(data["meta"], data["x"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **model)
    text = json.dumps(report, indent=2, allow_nan=False)
    print(text)
    if args.report:
        args.report.write_text(text + "\n")

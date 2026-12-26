# Phase 5 · Passive RGB presentation attack detection

**Research only.** This offline prototype estimates whether a detected face resembles the live or spoof examples in its training distribution. It does not verify identity, detect a pulse, prove physical presence, or control a login.

## Training protocol

The experiment uses 4,063 color JPEGs from the [CASIA-FASD frame subset](https://huggingface.co/datasets/akahana/anti-spoofing-casiafasd/tree/4ea8ec45dee3765e17bb3efedfdcd7af39a3ebfe). The archive digest is pinned in dataset.py. Labels were checked against the [Idiap clip mapping](https://idiap.ch/software/bob/docs/bob/bob.db.casia_fasd/v2.0.5/_modules/bob/db/casia_fasd.html). The source release defines separate train and test subject sets. Subject numbers are local to each release. Every fourth numbered training subject goes to validation. All frames of a clip stay together. The loader checks for exact decoded-image duplicates across partitions.

| Split | Subjects | Frames | Clips |
|---|---:|---:|---:|
| Train | 15 | 1,214 | 180 |
| Validation | 5 | 441 | 60 |
| Test | 30 | 2,408 | 360 |

YuNet localizes one face. Each crop is resized to 112 × 112. Nine uniform local binary pattern histograms at three radii over Y, Cr and Cb contribute 531 features. Twelve blur residual measurements bring the input to 543. Input normalization uses training statistics alone.

Three independently initialized NumPy MLPs each use 64 hidden ReLU units and a sigmoid output. Adam minimizes weighted binary cross-entropy with L2 regularization. Clips contribute equally within each class, and live and attack examples carry equal total weight. Training runs 70 epochs per seed. Validation loss selected epochs 8, 62 and 11. The detector is pretrained. The three classifiers are trained from scratch.

The average network output per frame is aggregated by median across a clip. The validation split selects the threshold minimizing average class error, breaking ties toward fewer accepted attacks. The test split is excluded from threshold and checkpoint selection.

## Held-out results

| Presentation | Classified live | Classified attack |
|---|---:|---:|
| Live | 85 | 5 |
| Warped print | 14 | 76 |
| Cut print | 14 | 76 |
| Video replay | 13 | 77 |

The pooled attack error rate was **15.19%** (41/270), the live rejection rate was **5.56%** (5/90), and their mean was **10.37%**. Validation mean error was 1.11%. The gap and the small number of validation subjects limit confidence in generalization. These are descriptive pilot metrics, not a standardized certification. [Aggregate report](results.json)

## Reproduction

Use the repository requirements and Python 3.11+ on Linux. Obtain the pinned research archive separately under the applicable terms. Keep images, derived features and checkpoints outside Git.

```bash
umask 077
work=$(mktemp -d)
python -m research.pad.dataset /path/to/casiafasd.tar.gz "$work/features.npz"
OPENBLAS_NUM_THREADS=1 python -m research.pad.train "$work/features.npz"
python -m research.pad.pilot --camera
```

The trainer writes to `~/.local/share/iris/research/pad-v1.npz`. Use `--out` for a different training destination. The pilot reads the default file. Add `--media` for isolated checks with your own photo and video on a second device. Press Space for each stage or Escape to exit. No authentication or file recording occurs during the camera check. Keep only the intended presentation in view. Each trial uses seven eligible frames and abstains on incomplete capture. Repeated trials within one session are correlated and the media type is operator-reported.

Camera optics, compression and lighting can create shortcuts. Local performance may differ sharply from this benchmark. The next evaluation should use independently collected sessions and devices, track unscored attempts, and reserve an untouched external test set before considering any deployment.

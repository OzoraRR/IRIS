# Phase 4 · Offline RGB verification

This experiment compares three encoders on the same eligible face pairs. It never calls PAM. No public image is compared with a laptop participant.

## Public pilot results

| Model | False matches (FMR) | False nonmatches (FNMR) | Balanced accuracy | EER | Median encoding time |
|---|---:|---:|---:|---:|---:|
| Dlib ResNet | 12/1,406 (0.85%) | 1/38 (2.63%) | 98.26% | 2.63% | 122.7 ms |
| ArcFace R50 | 9/1,406 (0.64%) | 0/38 (0%) | 99.68% | 0% | 91.6 ms |
| AdaFace IR-50 | 15/1,406 (1.07%) | 0/38 (0%) | 99.47% | 0% | 46.1 ms |

ArcFace had the fewest observed false matches. AdaFace had the lowest median encoder latency. The gap in error counts is too small to establish superiority. The models share the same detection failures. Only **38 of 64** test identities supplied two eligible images. The rates above condition on successful acquisition. They cannot predict end-to-end login success.

## Design and limits

- This is a custom pilot on [Labeled Faces in the Wild](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.fetch_lfw_pairs.html), separate from the official LFW protocol. Sample two distinct images per identity, with 64 calibration and 64 test identities drawn without replacement using seed 2404. The split precedes detection. No identities are shared between those splits. Overlap with upstream pretraining data is unknown.
- Require one eligible YuNet box per image. Exclude a pair when either fails. Do not replace skipped pairs. Keep 43 calibration identities and 38 test identities. Compare one reference against every probe within a split. Cross-person comparisons reuse identities and are statistically dependent.
- Independently calibrate each cosine threshold using only calibration nonmatches, accepting at most 1% of those scores. This illustrative target is too permissive for a real login. Freeze before testing. [FMR and FNMR](https://pages.nist.gov/frvt/html/frvt11.html) measure matcher errors, not authentication-system FAR and FRR.
- Balanced accuracy is the mean of true match and true nonmatch rates. Interpolate EER on the test score sweep only for description. A zero EER means those sampled scores could be separated at some threshold. The frozen threshold can still produce false matches. Never use the test sweep to select a deployment threshold.
- Zero misses in 38 genuine pairs does not establish a zero population error rate. One additional miss moves FNMR by 2.63 percentage points. Timings exclude shared detection. These results do not evaluate presentation attacks, fairness, or liveness.

## Reproduce

Use the [Phase 3 environment](README.md#phase-3--rgb-verification-pilot). Obtain the original LFW archive separately under its research terms. The [scikit-learn archive metadata](https://github.com/scikit-learn/scikit-learn/blob/main/sklearn/datasets/_lfw.py) supplies the reference checksum. Keep the archive outside the repo. The evaluator verifies it before reading JPEG bytes in memory. Only aggregate results and experimental calibration values are in [lfw-pilot.json](lfw-pilot.json).

```bash
python -m research.verification /path/to/lfw.tgz
python -m unittest discover -s tests -v
```

For a separate, opt-in local test, run `python -m research.owner_trial --camera` alone. It loads the frozen pilot thresholds, acquires a fresh neutral reference and scores the first eligible frame for each of five pose prompts with dark and light backgrounds. Use `--first light` to reverse order in another session. Press Escape to stop. The program prints aggregate counts and missed prompts only. It never stores images or vectors. Screen color is a lighting proxy, not a calibrated change in ambient light. This small same-session check measures only genuine attempts. A different participant must never use another person's reference without consent.

## Optional presentation check

Run `python -m research.owner_trial --camera --media` in the isolated evaluator only, with your own media and no other participants in view. Space confirms each stage and Esc cancels. The reference is live and the two media stages have three prompts each. The operator is responsible for ensuring that only the intended presentation is visible. There is no automated ground truth check. A missing detection is an acquisition failure and cannot be credited as liveness protection. The models compare identity only. This small diagnostic is not a certified presentation attack evaluation and does not touch the system login.

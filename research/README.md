# IRIS v2 · Measurement before training

Run these commands from the repository root as your desktop user. They do not invoke PAM, change the greeter, or modify Howdy. Use the reference Linux environment with system OpenCV, NumPy, dlib and PySide6, a readable Howdy config and the integrated IR camera. Do not change file permissions to run an experiment.

| Command | Measurement |
| --- | --- |
| `python -m research.baseline` | Counts recorded Howdy module outcomes for SDDM and Eye Lock since the current compare.py modification time. Use `--since "7 days ago"` for a different window. Journal coverage varies and totals span visible accounts. |
| `python -m research.signal` | Runs five seconds of IR-only diagnostics. Compares YuNet detections on the same frames with raw pixels, gamma correction and percentile stretching. Skips stretching if contrast is too low. No access to enrolled identities. |
| `python -m research.trial --pose front --first dark` | Displays a dark and a light panel in sequence. Checks each against the existing local reference embeddings. Esc cancels. Use only when alone and with authorization. |

The trial approximates the installed unrotated CPU pipeline. It uses the same darkness gate, YuNet box conversion, dlib fallback, 128-dimensional descriptor and configured comparison threshold. It skips ambiguous detections. Timings include camera startup and exclude model loading, UI preparation and PAM. This harness cannot unlock a session. An offline match is not proof of a successful system login.

## Reading results

Each pair creates a random file under `~/.local/state/iris/evaluation/` with mode 0600. It stores pose, screen order, per-attempt stage counts, result and elapsed milliseconds. No camera images, distances, usernames, reference vectors or new embeddings are written. The journal and signal commands print aggregates only.

- **black** means every processed pixel was below 32, even if the sensor returned nonzero values.
- **dark** means some pixels were brighter, but the share below 32 exceeded the configured limit.
- **no_single_face** means a frame passed the light gate but yielded no eligible face region.
- **no_match** means a descriptor was compared and no comparison passed.
- **matched** means at least one descriptor passed. A camera read failure before the first frame yields **capture_error**.

Count attempts as trials. Frames from one attempt are correlated. Successful trials end early, so frame totals are not comparable success rates. Repeat pairs in both orders, across sessions, poses and lighting conditions. Keep a separate log of ambient conditions. Screen brightness and room lighting are not controlled by these scripts.

## Decision rule

If most failures occur before encoding, diagnose the camera, lighting and face localization first. Evaluate a different matcher only on usable images with consent and session-separated validation. Estimate false accepts on independent, authorized negative trials before any deployment. This branch does not train or deploy a model.

## Phase 2 · Paired camera comparison

Run `python -m research.compare` while sitting alone in front of the laptop. Keep the scene, distance and screen content stable throughout. The command uses the reference machine's two V4L2 interfaces sequentially. Each block discards 850 ms of warmup and analyzes 24 frames at 640 × 360. The order is RGB, IR, IR, RGB. Repeat with `--first ir` for the opposite order.

The terminal shows each block and pooled results per sensor. No image, identity score or face embedding is written. Each image is converted to grayscale for a common input representation.

- **median** and **contrast** are the medians of per-frame pixel intensity and the P98 minus P2 intensity span on a subsampled 8-bit image. They describe processed camera output, not calibrated light levels.
- **gate** counts frames passing the local Howdy darkness rule after CLAHE. On RGB this is a hypothetical comparison only.
- **raw**, **gamma** and **clahe** count exactly one YuNet detection at 0.70 after either no enhancement, gamma 0.38 or CLAHE with clip limit 2. These are measured even when the darkness gate rejects a frame.

This is a paired diagnostic across short time windows, not synchronized capture. A detection cannot establish identity, liveness or authentication performance. No results are connected to PAM.

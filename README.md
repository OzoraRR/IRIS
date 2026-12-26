# IRIS

**Intelligent Recognition & Interactive Security**

An interactive Linux lock screen that follows your face and verifies your identity locally.

![A monochrome eye following a simulated face from side to side and blinking](docs/demo.gif)

*Standalone OpenCV demo with synthetic motion. The desktop version renders the eye with Qt Quick and GLSL.*

IRIS started with a question. Could the same laptop camera drive an expressive interface and support face login? The tricky part was that **an eye could follow a person perfectly while login still timed out**. Tracking needs a location. Login needs a match against an enrolled identity. IRIS separates those decisions and shares a pretrained face detector across both paths.

## Try the demo

Python 3.11+ and a graphical desktop are enough for the demo. The first run uses simulated motion. The second command below it opts into a live camera. Neither changes your login settings.

```bash
git clone https://github.com/OzoraRR/IRIS.git
cd IRIS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m iris.demo
```

```bash
python -m iris.demo --camera 0
```

Move left or right to steer the pupil. Press **Q** or **Esc** to quit. Live mode runs YuNet on the selected device and displays only the rendered eye. The demo has no enrollment step and saves no camera frames.

## Where machine learning fits

```mermaid
flowchart LR
    IR[IR camera] --> Y[YuNet via OpenCV]
    RGB[Optional RGB camera] --> T[Visual tracking]
    Y --> T
    T --> S[Landmarks and smoothing]
    S --> Q[Qt Quick and GLSL]
    Y --> B[IR face region]
    B --> H[Howdy and dlib]
    H --> E[128-D embedding]
    E --> M[Compare with enrolled references]
    M --> P[PAM decision]
    PW[Password] --> P
```

| Engineering problem | Implementation |
| --- | --- |
| Follow a face without jitter | [Tracking](iris/tracking.py) runs YuNet at 320 × 192, favors targets close to the previous position and blends the bounding box with eye and nose landmarks. A dead zone suppresses small movements. |
| Make the motion look natural | [EyeScene](apps/lockscreen/EyeScene.qml) uses a damped spring, irregular lid motion and blink transitions. The [fragment shader](apps/lockscreen/gaze.frag) projects the iris onto a sphere. |
| Hand off the camera for login | The [lock screen](apps/lockscreen/Lock.qml) pauses tracking before launching the PAM transaction. The [SDDM greeter](integrations/sddm/Main.qml) releases its tracking worker before login. |
| Reuse a detector across pipelines | The [Howdy adapter](integrations/howdy/detector.py) maps YuNet boxes back to the IR frame and adjusts them for dlib’s landmark predictor. Howdy retains its descriptor, distance comparison and acceptance threshold. |
| Handle different poses | [Guided enrollment](apps/enrollment/setup.py) calibrates a neutral pose and checks stability before handing capture to Howdy. Six optional references cover left, right, up, down, near and far. |

The ML work here is **pretrained model integration, inference and evaluation**. Enrollment adds reference embeddings. It does not train new model weights. The eye follows face position, without estimating where the user is looking.

## What changed after testing

In a single 10-second check on one laptop, the two detectors processed the same 54 IR frames while one person moved their head.

| Detector | Frames meeting the probe condition | Observed share |
| --- | ---: | ---: |
| YuNet | 54 / 54 | 100% |
| dlib frontal detector at Howdy resolution | 45 / 54 | 83.3% |

This observation motivated the adapter. The probe counted any YuNet detection and exactly one dlib detection. The samples are correlated and have no independent ground truth. These numbers describe **frame coverage**, not recognition accuracy or spoof resistance. [Read the test conditions and limitations](docs/evaluation.md).

A separate failure involved three face timeouts consuming the password retry budget. The [SDDM PAM example](integrations/pam/face.pam) records face failures separately and retains the normal account lock check. This lets a user fall back to a password after a camera timeout.

## Explore the project

| Directory | Contents |
| --- | --- |
| [iris](iris) | Runnable demo, tracking code and licensed YuNet weights |
| [apps](apps) | Quickshell session lock, recovery supervisor and PySide6 setup wizard |
| [integrations](integrations) | SDDM Qt plugin, Howdy adapter and isolated PAM routing examples |
| [tests](tests) | Camera-free inference, smoothing, target selection and rendering checks |

Run the same vision checks as GitHub Actions with `python -m unittest discover -s tests -v`.

**Scope and safety.** The standalone demo is the portable entry point. The Linux integrations document a working Hyprland setup and require machine-specific configuration. They retain the original Eye Lock runtime names. Read the [integration notes](docs/integration.md) before adapting them. Face login has no evaluated liveness guarantee. Keep a password and an independent recovery path available.

The bundled [YuNet model](iris/models/yunet.onnx) ships with its [MIT notice](iris/models/yunet-LICENSE). Personal face profiles, private camera captures and third-party eye textures are excluded.

## IRIS v2 research

[Run the local evaluation suite](research/README.md) to separate camera, lighting, face detection and identity comparison failures. All live tests are opt-in and independent of system login.

### Phase 4 · Offline verification

[Read the paired RGB benchmark](research/phase4.md) for acquisition coverage, calibration, false matches, false nonmatches and CPU latency. The pilot is separate from system login.

### Phase 5 · Passive RGB liveness

[Training and held-out results](research/pad/README.md) for a custom texture-based neural classifier. The model remains isolated from login because it misclassified 41 of 270 attack clips.

# Linux integration notes

The reference machine used CachyOS, Hyprland, Quickshell, SDDM with Qt 6, and Howdy with dlib. The repository is a sanitized source snapshot alongside a standalone demo. It omits privileged machine provisioning and the original photographic eye assets.

## Boundaries

- The visual tracker passes normalized coordinates to QML. It can use either camera. Its detections cannot grant login.
- The desktop lock requests Howdy through the dedicated eye-lock-face PAM service. The greeter uses SDDM. The adapter applies to the selected account wherever that Howdy comparison script runs.
- The example account is `iris_demo`. Device indexes are examples. The visual worker accepts `IRIS_IR` and `IRIS_RGB`. Authentication uses the IR path configured in Howdy.
- The Howdy patch is pinned to one upstream file digest. A package upgrade can replace it. Review upstream changes and re-test the adapter before porting it. The integration script can modify system files when elevated.
- The PAM route depends on the surrounding distribution policy and a root-owned runtime directory at `/run/eye-sddm-face` with mode 0700 recreated each boot. The fragment is incomplete by itself. Keep the distribution password stack, a tested recovery session and an independent fallback. Do not copy the fragment over a live PAM service.
- The session supervisor expects a local Quickshell build and Hyprlock. Runtime configuration uses the historical eye-lock identifier.

## Development checks

The base test suite uses only the demo dependencies. The following optional checks also require Linux, dlib, PySide6, a C/C++ toolchain, libpam headers and Qt 6 development tools. Run them from the repository root as a regular user.

```bash
(cd integrations/howdy && python test_detector.py)
(cd apps/enrollment && python test-setup.py)
stage=$(mktemp -d)
integrations/pam/test-route "$stage"
integrations/sddm/build "$stage/theme"
```

The PAM test uses isolated service fixtures. The SDDM build compiles shaders and a plugin into a staging directory. It does not switch your greeter. For a complete theme supply your own licensed `eye.mp4`, `gaze.png` and `sclera.png`, then calibrate the shader for their geometry. For the desktop layout, stage iris/tracking.py as track.py with its adjacent models directory. The demo uses original procedural artwork instead.

## Dependencies and attribution

- [OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) supplies the pretrained detector. Its license accompanies the weights.
- [Howdy](https://github.com/boltgolt/howdy) handles enrollment and identity verification on the reference machine. No enrolled models or dlib identity weights are bundled.
- [Quickshell](https://quickshell.org/) and [SDDM](https://github.com/sddm/sddm) host separate QML entry points.

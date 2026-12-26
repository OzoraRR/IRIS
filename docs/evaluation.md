# Evaluation notes

## Why measure two stages?

A moving pupil only proves the UI received coordinates. A login also requires a usable crop, landmarks and an identity match. The tracking path can use RGB when IR is dim. The authentication experiment used IR only.

## Pilot protocol

One participant faced the integrated 640 × 360 IR camera and turned slightly during a roughly ten-second run. OpenCV processed paired frames in memory. The local probe read 54 frames. None exceeded the configured darkness limit.

- YuNet received resized 320 × 192 frames with a 0.65 score threshold. The probe counted frames containing a result.
- dlib used grayscale contrast enhancement (CLAHE), one upsampling step and a 569 × 320 frame. It counted frames with exactly one face. A native-resolution check also yielded 45 of 54.
- The final adapter uses a 0.70 detection threshold and skips ambiguous YuNet detections. The pilot predates this change.
- Two desktop PAM smoke tests succeeded after integration. The journal confirmed YuNet supplied face regions. Actual post-integration SDDM login was not verified during that test.

These are engineering observations from one device. No recordings, templates or identity scores are included. The probe cannot be replayed against the original frames. A follow-up should use identical scoring rules, independent sessions, labeled empty frames and consistent lighting. Measure false accepts and rejects separately from coverage, alongside latency percentiles and CPU use.

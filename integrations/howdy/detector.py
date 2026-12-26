# Eye Lock: only locate faces. Howdy owns all identity decisions.
def eye_locate(frame, gray):
    import hashlib
    import syslog

    if user != "iris_demo" or use_cnn or getattr(eye_locate, "disabled", False):
        return face_detector(gray, 1)
    try:
        h, w = frame.shape[:2]
        if not hasattr(eye_locate, "net"):
            model = "/usr/share/sddm/themes/eye-lock/models/yunet.onnx"
            with open(model, "rb") as fp:
                if (
                    hashlib.file_digest(fp, "sha256").hexdigest()
                    != "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
                ):
                    raise ValueError("model changed")
            eye_locate.net = cv2.FaceDetectorYN.create(
                model, "", (320, 192), 0.70, 0.3, 100
            )
        image = cv2.resize(frame, (320, 192), interpolation=cv2.INTER_AREA)
        faces = eye_locate.net.detect(image)[1]
        if faces is not None and len(faces):
            if len(faces) != 1:
                return []
            x, y, bw, bh = map(float, faces[0][:4])
            if not np.isfinite([x, y, bw, bh]).all() or min(bw, bh) < 24:
                return []
            # Map YuNet's tall box to a square for Howdy's five-point predictor.
            cx, cy = (x + bw * 0.5) * w / 320, (y + bh * 0.59) * h / 192
            r = (bw * w / 320 + bh * h / 192) * 0.25
            left, top = max(0, round(cx - r)), max(0, round(cy - r))
            right, bottom = min(w - 1, round(cx + r)), min(h - 1, round(cy + r))
            if right <= left or bottom <= top:
                return []
            if not getattr(eye_locate, "reported", False):
                syslog.syslog(
                    syslog.LOG_INFO, "Eye Lock: YuNet supplied face region to Howdy"
                )
                eye_locate.reported = True
            return [dlib.rectangle(left, top, right, bottom)]
    except Exception:
        eye_locate.disabled = True
        syslog.syslog(
            syslog.LOG_WARNING, "Eye Lock: YuNet unavailable, using Howdy detector"
        )
    return face_detector(gray, 1)

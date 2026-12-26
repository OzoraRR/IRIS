import syslog

syslog.syslog = lambda *args: None
import runpy, numpy as np, dlib, cv2


class Fake:
    result = None

    def detect(self, frame):
        if isinstance(self.result, Exception):
            raise self.result
        return None, self.result


stub = dlib.rectangle(2, 2, 70, 70)
locate = runpy.run_path(
    "detector.py",
    init_globals=dict(
        cv2=cv2,
        dlib=dlib,
        np=np,
        user="iris_demo",
        use_cnn=False,
        face_detector=lambda g, n: [stub],
    ),
)["eye_locate"]
net = Fake()
locate.net = net
locate.reported = True


def test(value):
    net.result = value
    return locate(np.zeros((320, 569, 3), dtype=np.uint8), None)


box = [100, 40, 100, 120]
assert test(None) == [stub]
assert test([box, box]) == []
assert test([[0, 0, float("nan"), 50]]) == []
assert test([[0, 0, 8, 8]]) == []
(rect,) = test([box])
assert (
    rect != stub
    and 0 <= rect.left() < rect.right() < 569
    and 0 <= rect.top() < rect.bottom() < 320
)
locate.__globals__["user"] = "other"
assert test([box]) == [stub]
locate.__globals__["user"] = "iris_demo"
assert test(RuntimeError()) == [stub] and locate.disabled
print(
    "Geometry, invalid detections, multiple faces, account scope and fallback tests passed"
)

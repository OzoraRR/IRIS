import runpy, numpy as np, os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
s = runpy.run_path("setup.py")
app = s["W"].QApplication([])
s["Setup"].refresh.__globals__["profiles"] = lambda: {}
w = s["Setup"]()


class Camera:
    def read(self):
        return True, np.full((192, 320, 3), 128, np.uint8)

    def release(self):
        pass


class Detector:
    def detect(self, img):
        return None, [[90, 10, 130, 160, 120, 60, 180, 60, 161, 90, 123, 120, 180, 120]]


class Process(s["C"].QProcess):
    def start(self, exe, args):
        assert args[-1] == "EyeLock-Left"
        self.captured = True


w.camera = Camera()
w.check = lambda *args: [1]
w.detector = Detector()
w.clahe = s["cv2"].createCLAHE(2.0, (8, 8))
w.proc = Process()
w.baseline = (0, 0.5, 60)
w.name = "Left"
w.deadline = float("inf")
w.samples = []
for i in range(15):
    w.frame()
assert w.saving and w.proc.captured
w.refresh.__func__.__globals__["profiles"] = lambda: {"EyeLock-Left": 2}
w.done(0, None)
assert w.choices.count() == 5 and "Saved" in w.status.text()
print("Simulated enrollment passed")

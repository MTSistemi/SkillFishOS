"""desktop_shot.py FILE: the whole screen of KWin into FILE."""
import os
import sys
import threading
from PyQt6.QtCore import QCoreApplication
from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusUnixFileDescriptor
from PyQt6.QtGui import QImage
app = QCoreApplication([])
r, w = os.pipe()
i = QDBusInterface("org.kde.KWin", "/org/kde/KWin/ScreenShot2", "org.kde.KWin.ScreenShot2", QDBusConnection.sessionBus())
i.setTimeout(8000)
data = []
t = threading.Thread(target=lambda: data.append(os.fdopen(r, "rb").read()))
t.start()
m = i.call("CaptureWorkspace", {}, QDBusUnixFileDescriptor(w))
os.close(w)
a = m.arguments()
if m.errorMessage():
    print("ERR", m.errorMessage()); sys.stdout.flush(); os._exit(1)
a = a[0]
t.join(6)
img = QImage(data[0], a["width"], a["height"], a["stride"], QImage.Format(a["format"]))
if not img.save(sys.argv[1]):
    os._exit(1)
os._exit(0)

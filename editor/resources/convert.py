from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap

p = Path("/home/bolcaflorinrares/Documents/repo/PLC-Sim/editor/resources/icon.png")
img = QImage()
img.load(str(p))
if img.isNull():
    raise RuntimeError("Nu pot citi fișierul sursă")
pm = QPixmap.fromImage(img).scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
pm.save(str(p), "PNG")
print("Salvat OK:", not pm.isNull())
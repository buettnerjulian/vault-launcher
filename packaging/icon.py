"""Regenerate the Windows icon at native taskbar, Start and Explorer sizes."""
from pathlib import Path
import struct
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QLinearGradient, QColor, QPen

def render(size):
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 64, size / 64)
    def gradient(top, bottom):
        g = QLinearGradient(10, 4, 48, 62)
        g.setColorAt(0, QColor(top))
        g.setColorAt(1, QColor(bottom))
        return g
    p.setBrush(gradient("#224869", "#08182f"))
    p.setPen(QPen(QColor("#40738e"), 1.5))
    p.drawRoundedRect(QRectF(1.5, 1.5, 61, 61), 15, 15)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#d2fff9"), 5.5))
    p.drawRoundedRect(QRectF(20.5, 11, 23, 33), 11.5, 11.5)
    p.setPen(Qt.NoPen)
    p.setBrush(gradient("#9fffe9", "#1ec4aa"))
    p.drawRoundedRect(QRectF(13, 26, 38, 27), 6, 6)
    p.setBrush(QColor("#092236"))
    p.drawEllipse(QRectF(27, 32, 10, 10))
    p.drawRoundedRect(QRectF(29.5, 37, 5, 10), 1.5, 1.5)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    assert image.save(buf, "PNG")
    return bytes(buf.data())

images = [(size, render(size)) for size in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)]
offset = 6 + 16 * len(images)
with Path("vault.ico").open("wb") as stream:
    stream.write(struct.pack("<HHH", 0, 1, len(images)))
    for size, data in images:
        stream.write(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    for _, data in images:
        stream.write(data)

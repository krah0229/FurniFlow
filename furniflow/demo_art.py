"""Draws the simple placeholder pictures that demo mode uses.

They are flat illustrations made from rectangles and ovals, not real photos.
Only the standard library is used, so demo mode needs no image package.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

Color = tuple[int, int, int]
WIDTH, HEIGHT = 480, 360


class Canvas:
    """A small RGB picture that you can draw rectangles and ovals on."""

    def __init__(self, background: Color, width: int = WIDTH, height: int = HEIGHT):
        self.width, self.height = width, height
        self.pixels = bytearray(bytes(background) * (width * height))

    def rect(self, x: int, y: int, w: int, h: int, color: Color) -> None:
        """Fill a rectangle. Anything outside the picture is cut off."""
        left, right = max(x, 0), min(x + w, self.width)
        if right <= left:
            return
        row = bytes(color) * (right - left)
        for yy in range(max(y, 0), min(y + h, self.height)):
            start = (yy * self.width + left) * 3
            self.pixels[start:start + len(row)] = row

    def oval(self, cx: int, cy: int, rx: int, ry: int, color: Color) -> None:
        """Fill an oval, one row at a time."""
        for yy in range(cy - ry, cy + ry + 1):
            half = int(rx * (1 - ((yy - cy) / ry) ** 2) ** 0.5)
            self.rect(cx - half, yy, 2 * half + 1, 1, color)

    def save(self, path: Path) -> None:
        """Write the picture as a PNG file."""
        stride = self.width * 3
        raw = b"".join(b"\x00" + bytes(self.pixels[y * stride:(y + 1) * stride]) for y in range(self.height))

        def chunk(kind: bytes, data: bytes) -> bytes:
            body = kind + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)  # 8-bit RGB
        png = bytes([0x89]) + b"PNG\r\n" + bytes([0x1A]) + b"\n"
        png += chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        Path(path).write_bytes(png)


def draw_desk(path: Path) -> None:
    """A wooden desk with a drawer unit."""
    c = Canvas((238, 232, 220))
    c.rect(0, 285, WIDTH, 75, (214, 205, 190))  # floor
    c.oval(240, 300, 160, 14, (192, 182, 166))  # shadow
    c.rect(90, 130, 300, 26, (150, 100, 60))  # desk top
    c.rect(90, 130, 300, 6, (178, 126, 82))  # light edge on top
    c.rect(100, 156, 18, 132, (120, 78, 46))  # left leg
    c.rect(362, 156, 18, 132, (120, 78, 46))  # right leg
    c.rect(255, 156, 108, 76, (136, 90, 52))  # drawer unit
    c.rect(262, 164, 94, 28, (146, 98, 58))
    c.oval(309, 178, 6, 6, (232, 200, 120))  # drawer knob
    c.rect(150, 140, 60, 2, (120, 80, 48))  # the scratch on top
    c.save(path)


def draw_desk_closeup(path: Path) -> None:
    """A close-up of the desk top, with the scratch."""
    c = Canvas((226, 216, 200))
    c.rect(0, 110, WIDTH, 160, (150, 100, 60))  # desk top
    for y in range(124, 270, 22):  # wood grain
        c.rect(0, y, WIDTH, 2, (138, 90, 54))
    c.rect(0, 270, WIDTH, 26, (120, 78, 46))  # front edge
    c.rect(170, 190, 130, 4, (200, 156, 116))  # the scratch
    c.save(path)


def draw_sofa(path: Path) -> None:
    """A grey three-seater sofa."""
    c = Canvas((226, 232, 240))
    c.rect(0, 290, WIDTH, 70, (205, 212, 224))  # floor
    c.oval(240, 300, 180, 14, (188, 196, 210))  # shadow
    c.rect(70, 100, 340, 120, (118, 126, 138))  # back
    c.rect(60, 205, 360, 75, (142, 150, 162))  # seat
    c.rect(38, 140, 46, 140, (108, 116, 128))  # left arm
    c.rect(396, 140, 46, 140, (108, 116, 128))  # right arm
    for x in (182, 298):  # gaps between the cushions
        c.rect(x, 205, 4, 75, (112, 120, 132))
        c.rect(x, 110, 4, 95, (104, 112, 124))
    c.rect(60, 280, 16, 18, (70, 60, 52))  # feet
    c.rect(404, 280, 16, 18, (70, 60, 52))
    c.save(path)


def draw_bookshelf(path: Path) -> None:
    """A wooden bookshelf with five shelves and some books."""
    c = Canvas((236, 240, 226))
    c.rect(0, 300, WIDTH, 60, (210, 214, 200))  # floor
    c.rect(150, 40, 180, 262, (160, 112, 70))  # frame
    c.rect(160, 50, 160, 242, (118, 80, 48))  # back panel
    book_colors = [(190, 70, 60), (60, 110, 160), (230, 190, 80), (80, 140, 100), (150, 90, 150)]
    for shelf in range(5):
        top = 50 + shelf * 48
        x = 164
        for n in range(6):  # six books on each shelf, with slightly different heights
            width = 14 + (n * 3 + shelf) % 6
            height = 30 + (n * 5 + shelf * 3) % 12
            c.rect(x, top + 42 - height, width, height, book_colors[(n + shelf) % len(book_colors)])
            x += width + 3
        c.rect(156, top + 42, 168, 6, (160, 112, 70))  # the shelf board
    c.save(path)

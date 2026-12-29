"""Fast screen grab: copies just the pixels asked for, not every monitor."""
import ctypes
from ctypes import wintypes

from PIL import Image

_u, _g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
_P = ctypes.c_void_p
for f, res, args in (
        (_u.GetDC, _P, [_P]), (_g.CreateCompatibleDC, _P, [_P]), (_g.SelectObject, _P, [_P, _P]),
        (_g.DeleteObject, wintypes.BOOL, [_P]),
        (_g.CreateDIBSection, _P, [_P, _P, wintypes.UINT, ctypes.POINTER(_P), _P, wintypes.DWORD]),
        (_g.BitBlt, wintypes.BOOL, [_P] + [ctypes.c_int] * 4 + [_P, ctypes.c_int, ctypes.c_int, wintypes.DWORD])):
    f.restype, f.argtypes = res, args


class _Header(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("planes", wintypes.WORD),
                ("bits", wintypes.WORD), ("comp", wintypes.DWORD), ("img", wintypes.DWORD), ("xp", wintypes.LONG),
                ("yp", wintypes.LONG), ("used", wintypes.DWORD), ("imp", wintypes.DWORD)]


class Grabber:
    """Keeps its buffers between calls. Use each one from a single thread."""

    def __init__(self):
        self.screen, self.mem, self.cache = _u.GetDC(None), None, {}

    def __call__(self, box):
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        if (w, h) not in self.cache:
            if len(self.cache) > 6:                 # the window was resized a lot
                for _, bmp, _ in self.cache.values():
                    _g.DeleteObject(bmp)
                self.cache.clear()
            head = _Header(ctypes.sizeof(_Header), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            bits, dc = _P(), _g.CreateCompatibleDC(self.screen)
            bmp = _g.CreateDIBSection(self.screen, ctypes.byref(head), 0, ctypes.byref(bits), None, 0)
            _g.SelectObject(dc, bmp)
            self.cache[w, h] = (dc, bmp, bits)
        dc, _, bits = self.cache[w, h]
        if not _g.BitBlt(dc, 0, 0, w, h, self.screen, x0, y0, 0x00CC0020):
            raise OSError("screen grab failed")
        return Image.frombytes("RGB", (w, h), ctypes.string_at(bits, w * h * 4), "raw", "BGRX")

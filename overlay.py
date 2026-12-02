import ctypes
import os
import threading

from rich.cells import cell_len

user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None
kernel32 = ctypes.windll.kernel32 if hasattr(ctypes, "windll") else None
MARK = (1, 2, 3)
if user32:
    from ctypes import wintypes as wt
    user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetForegroundWindow.restype = wt.HWND
    user32.ClientToScreen.argtypes = [wt.HWND, ctypes.c_void_p]
    user32.IsIconic.argtypes = [wt.HWND]
    user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]


class COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class FONTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("nFont", ctypes.c_ulong), ("dwFontSize", COORD),
                ("FontFamily", ctypes.c_uint), ("FontWeight", ctypes.c_uint), ("FaceName", ctypes.c_wchar * 32)]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def trace(text=None):
    f = os.environ.get("OVLOG")
    if f:
        import traceback
        with open(f, "a", encoding="utf8") as fh:
            fh.write((text or traceback.format_exc()) + chr(10))


def dpi():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def console_window():
    """The window handle when this is the classic console window (its font size is known), else 0."""
    try:
        hwnd = kernel32.GetConsoleWindow()
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        return hwnd if hwnd and buf.value == "ConsoleWindowClass" else 0
    except Exception:
        return 0


def cell_px():
    try:
        fi = FONTINFO()
        fi.cbSize = ctypes.sizeof(fi)
        h = kernel32.GetStdHandle(-11)
        if kernel32.GetCurrentConsoleFontEx(h, False, ctypes.byref(fi)) and fi.dwFontSize.X > 0 and fi.dwFontSize.Y > 0:
            return fi.dwFontSize.X, fi.dwFontSize.Y
    except Exception:
        pass
    return None


class Overlay:
    """A borderless picture window laid over a block of console cells: real pixels instead of characters.
    It never takes the keyboard focus and only shows while the console itself is the active window."""

    def __init__(self, image, hwnd):
        self.image, self.hwnd = image, hwnd
        self.rect = None
        self.alive = True
        threading.Thread(target=self.run, daemon=True).start()

    def set_rect(self, rect):
        self.rect = rect

    def stop(self):
        self.alive = False

    def run(self):
        trace('run start')
        try:
            import tkinter as tk
            from PIL import Image, ImageTk
            src = Image.open(self.image).convert("RGB")
            trace('img ok')
            root = tk.Tk()
            trace('tk ok')
            root.overrideredirect(True)
            root.configure(bg="black")
            label = tk.Label(root, bd=0, highlightthickness=0, bg="black")
            label.pack(fill="both", expand=True)
            root.update_idletasks()
            win = int(root.wm_frame(), 16)
            user32.SetWindowLongW(win, -20, user32.GetWindowLongW(win, -20) | 0x08000000 | 0x80 | 0x20)
            user32.ShowWindow(win, 0)
        except Exception:
            trace()
            return
        trace('setup done')
        cache = {}
        shown = {"on": False}

        def hide():
            if shown["on"]:
                user32.ShowWindow(win, 0)
                shown["on"] = False

        def tick():
            if not self.alive:
                hide()
                root.destroy()
                return
            try:
                rect, cell = self.rect, cell_px()
                active = user32.GetForegroundWindow() == self.hwnd and not user32.IsIconic(self.hwnd)
                trace(f"tick rect={rect} cell={cell} active={active} fg={user32.GetForegroundWindow()} h={self.hwnd}")
                if not (rect and cell and active):
                    hide()
                else:
                    pt = POINT(0, 0)
                    user32.ClientToScreen(self.hwnd, ctypes.byref(pt))
                    c0, r0, c1, r1 = rect
                    x, y, w, h = pt.x + c0 * cell[0], pt.y + r0 * cell[1], (c1 - c0) * cell[0], (r1 - r0) * cell[1]
                    if w > 8 and h > 8:
                        if cache.get("size") != (w, h):
                            k = max(w / src.width, h / src.height)
                            im = src.resize((max(w, round(src.width * k)), max(h, round(src.height * k))), Image.LANCZOS)
                            ox, oy = (im.width - w) // 2, (im.height - h) // 2
                            cache["photo"] = ImageTk.PhotoImage(im.crop((ox, oy, ox + w, oy + h)))
                            cache["size"] = (w, h)
                            label.configure(image=cache["photo"])
                        ok = user32.SetWindowPos(win, wt.HWND(-1), x, y, w, h, 0x10 | 0x40)
                        trace(f"swp={ok} win={win} {x},{y},{w},{h}")
                        shown["on"] = True
            except Exception:
                trace()
                hide()
            root.after(60, tick)
        root.after(60, tick)
        try:
            root.mainloop()
        except Exception:
            trace()


def start(image, hwnd=None):
    hwnd = hwnd or console_window()
    if not hwnd or not os.path.exists(image) or cell_px() is None:
        return None
    try:
        import PIL
        import tkinter
    except Exception:
        return None
    return Overlay(image, hwnd)


def find_marked(lines):
    """Bounding box (col0, row0, col1, row1) of the cells painted with the marker colour in rendered segments."""
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    for y, segs in enumerate(lines):
        col = 0
        for seg in segs:
            n = cell_len(seg.text) if seg.text else 0
            bg = seg.style.bgcolor if seg.style else None
            if bg is not None and bg.triplet is not None and tuple(bg.triplet) == MARK:
                x0, x1, y0, y1 = min(x0, col), max(x1, col + n), min(y0, y), max(y1, y + 1)
            col += n
    return (x0, y0, x1, y1) if x1 > 0 else None

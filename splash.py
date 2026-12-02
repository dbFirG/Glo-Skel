import os
import threading
import time


def show(image, work, state, title="GLO.SKEL", version=""):
    """Borderless window with the picture, the title and a loading bar. `work` runs in a thread,
    `state()` returns (percent, text). Returns False when the window cannot be shown."""
    try:
        import tkinter as tk
        from PIL import Image, ImageDraw, ImageEnhance, ImageTk
        img = Image.open(image).convert("RGB")
    except Exception:
        return False
    w, h = img.size
    scale = min(1.0, 960 / w)
    if scale < 1.0:
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        w, h = img.size
    img = ImageEnhance.Brightness(img).enhance(0.8)
    shade = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(shade)
    for y in range(h):
        k = max(0.0, (y - h * 0.45) / (h * 0.55))
        d.line([(0, y), (w, y)], fill=int(215 * k ** 1.4))
    img = Image.composite(Image.new("RGB", (w, h), (4, 5, 8)), img, shade)
    try:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 2}")
        photo = ImageTk.PhotoImage(img)
        cv = tk.Canvas(root, width=w, height=h, highlightthickness=0, bd=0)
        cv.pack()
        cv.create_image(0, 0, image=photo, anchor="nw")
    except Exception:
        return False
    cv.create_text(w // 2, h - 112, text=title, fill="#f2f4f8", font=("Segoe UI Semibold", 30))
    cv.create_text(w // 2, h - 80, text=version, fill="#9aa3b2", font=("Segoe UI", 10))
    x0, x1, y0 = int(w * 0.18), int(w * 0.82), h - 52
    cv.create_rectangle(x0, y0, x1, y0 + 4, fill="#2a2f3a", width=0)
    fill = cv.create_rectangle(x0, y0, x0, y0 + 4, fill="#e8ebf2", width=0)
    pct = cv.create_text(x1, y0 + 20, text="0%", fill="#e8ebf2", font=("Segoe UI", 10), anchor="e")
    txt = cv.create_text(x0, y0 + 20, text="", fill="#9aa3b2", font=("Segoe UI", 10), anchor="w")
    th = threading.Thread(target=work, daemon=True)
    th.start()
    shown = {"p": 0.0, "end": None}

    def tick():
        p, text = state()
        shown["p"] += (p - shown["p"]) * 0.35
        cv.coords(fill, x0, y0, x0 + (x1 - x0) * shown["p"] / 100.0, y0 + 4)
        cv.itemconfigure(pct, text=f"{int(round(shown['p']))}%")
        cv.itemconfigure(txt, text=text[:80])
        if not th.is_alive():
            if shown["end"] is None:
                shown["end"] = time.time()
            if shown["p"] > 99.5 or time.time() - shown["end"] > 1.2:
                if time.time() - shown["end"] > 0.25:
                    root.destroy()
                    return
        root.after(30, tick)

    root.after(30, tick)
    root.mainloop()
    return True

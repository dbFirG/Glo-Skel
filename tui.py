import contextlib
import glob
import io
import json
import msvcrt
import os
import shutil
import sys
import threading
import time

from rich import box
from rich.align import Align
from rich.console import Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

os.environ.setdefault("GLOG_minloglevel", "3")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import animal2bvh
import models
import parts as P
import video2bvh
from paths import APP_DIR as HERE, VERSION

CONFIG = os.path.join(HERE, "settings.json")
NAME = "GLO.SKEL"
WIDTH = 86
SUPPORT_URL = "https://t.me/GloSkel"
SIGMA_MAX = 8.0
SPIN = "|/-\\"
FPS = [0, 24, 25, 30, 60]

EN = {
    '× Не скачалось: {names}. Нужен интернет; без этих моделей часть функций не заработает.': "× Couldn't download: {names}. You need internet; some features won't work without these models.",
    'Все нейросети на месте.': 'All neural nets are in place.',
    'Скачиваю {name} ({mb} МБ)…': 'Downloading {name} ({mb} MB)…',
    'Проверяю нейросети…': 'Checking the neural nets…',
    'Видео': 'Video',
    'Что в кадре': "Who's in the shot",
    'Движение': 'Movement',
    'Подпрыгивание': 'Hip bounce',
    'Зацикливание': 'Make it loop',
    'Без скольжения ног': 'Fix foot sliding',
    'Сглаживание': 'Smooth it out',
    'FPS анимации': 'FPS',
    'Начало, сек': 'Start at (sec)',
    'Конец, сек': 'End at (sec)',
    'Все видео папки': 'Do the whole folder',
    'Части тела': 'Pick body parts',
    'Настройки': 'Options',
    'Статус': 'Status',
    'С перемещением (как в видео)': 'Moves like in the video',
    'На месте: бег на месте': 'Stays put (treadmill)',
    'Только вперёд / назад': 'Only forward / back',
    'Только вбок': 'Only sideways',
    'Человек: базовый (тело, руки, ноги)': 'Person: basic (body, arms, legs)',
    'Человек: улучшенный (+ пальцы, челюсть, глаза)': 'Person: full (+ fingers, jaw, eyes)',
    'Человек: улучшенный + кости волос': 'Person: full + hair bones',
    'Животное (4 лапы, вид сбоку)': 'Animal (4 legs, filmed from the side)',
    'вкл': 'on',
    'выкл': 'off',
    'да': 'yes',
    'нет': 'no',
    'оставить': 'keep it',
    'убрать': 'flatten it',
    'бесшовный цикл (на месте)': 'loops smoothly (stays put)',
    'ход от опорных ног': 'moves with the planted feet',
    'как в видео': 'same as the video',
    'до конца': 'till the end',
    'всё тело': 'whole body',
    '(по файлу на часть)': '(a file for each)',
    '(один файл)': '(one file)',
    '(пакет)': '(batch)',
    '√ поза в кэше': '√ already analyzed',
    '(нет видео в папке)': '(no videos here)',
    'Enter обзор…': 'Enter: browse…',
    'Enter открыть раздел': 'Enter: open it',
    '►  Запустить': '►  Go',
    '► Папка': '► Folder',
    '× Кэш': '× Cache',
    '≡ Настройки': '≡ Settings',
    '♥  ТГК': '♥  TG',
    '×  Выход': '×  Quit',
    'выбор': 'move',
    'изменить': 'change',
    'действие': 'do it',
    'выход': 'quit',
    'назад': 'back',
    ' с': ' s',
    'Выберите настройки и нажмите «Запустить».': 'Set things up and hit Go.',
    'Работаю: {name} (на новом видео - минуты, потом мгновенно)': "On it: {name} (first time takes a few minutes, after that it's instant)",
    '√ Готово ({n} шт.)  выберите, куда сохранить…': '√ All done ({n})  now pick where to put it…',
    '× Ошибка: {e}': '× Oops: {e}',
    'Удалено файлов кэша: {n}': 'Cleared {n} cache file(s)',
    'Не удалось открыть окно выбора: {e}': "Couldn't open the file picker: {e}",
    'Выбрано: {p}': 'Picked: {p}',
    'Положите видео в папку программы.': 'Drop a video into the program folder first.',
    'Конец должен быть больше начала.': 'The end has to come after the start.',
    'Открываю наш ТГК: ': 'Opening our Telegram: ',
    '× Не удалось сохранить: {e}. Файлы остались рядом с видео.': "× Couldn't save: {e}. Your files are still next to the video.",
    '√ Сохранено:': '√ Saved to:',
    '{n} кадров, {fps:.0f} fps.  ': '{n} frames, {fps:.0f} fps.  ',
    'Эта часть есть только у «Человек: улучшенный» (пальцы) или «+ кости волос».': 'That part needs the full person mode (fingers) or the one with hair bones.',
    'Выберите видео': 'Pick a video',
    'Все файлы': 'All files',
    'Куда сохранить анимацию': 'Where should it go?',
    'Куда сохранить анимации': 'Where should they go?',
    ' Части тела ': ' Body parts ',
    '   (нужен улучшенный человек)': '   (needs the full person mode)',
    'Вывод: ': 'Save as: ',
    'отдельный файл на каждую часть': 'a separate file for each part',
    'одним файлом, все выбранные части вместе': 'one file with everything you picked',
    'Выбрать все части': 'Pick everything',
    'Сбросить: всё тело одним файлом': 'Reset: whole body, one file',
    '← Назад': '← Back',
    'Пусто = всё тело. В файл всегда попадают родительские кости (таз, грудь…), чтобы часть стояла на своём месте.': 'Leave it empty for the whole body. Parent bones (pelvis, chest…) always tag along so the part sits where it should.',
    'Лицо и голова (челюсть, глаза)': 'Face and head (jaw, eyes)',
    'Волосы (кости под физику)': 'Hair (bones for physics)',
    'Торс и таз': 'Torso and pelvis',
    'Левая рука': 'Left arm',
    'Левая кисть и пальцы': 'Left hand and fingers',
    'Правая рука': 'Right arm',
    'Правая кисть и пальцы': 'Right hand and fingers',
    'Левая нога': 'Left leg',
    'Правая нога': 'Right leg',
    'Голова и шея': 'Head and neck',
    'Спина и таз': 'Back and pelvis',
    'Хвост': 'Tail',
    'Левая передняя лапа': 'Front left leg',
    'Правая передняя лапа': 'Front right leg',
    'Левая задняя лапа': 'Back left leg',
    'Правая задняя лапа': 'Back right leg',
    ' Настройки программы ': ' App settings ',
    'Язык': 'Language',
    'Тема': 'Theme',
}
ZH = {
    '× Не скачалось: {names}. Нужен интернет; без этих моделей часть функций не заработает.': '× 下载失败：{names}。需要联网；缺少这些模型，部分功能无法使用。',
    'Все нейросети на месте.': '所有模型都已就绪。',
    'Скачиваю {name} ({mb} МБ)…': '正在下载 {name}（{mb} MB）…',
    'Проверяю нейросети…': '正在检查神经网络模型…',
    'Видео': '视频',
    'Что в кадре': '画面里是谁',
    'Движение': '移动方式',
    'Подпрыгивание': '臀部起伏',
    'Зацикливание': '循环播放',
    'Без скольжения ног': '防脚滑',
    'Сглаживание': '平滑程度',
    'FPS анимации': '动画帧率',
    'Начало, сек': '开始（秒）',
    'Конец, сек': '结束（秒）',
    'Все видео папки': '处理整个文件夹',
    'Части тела': '选择身体部位',
    'Настройки': '选项',
    'Статус': '状态',
    'С перемещением (как в видео)': '和视频一样会移动',
    'На месте: бег на месте': '原地不动（跑步机）',
    'Только вперёд / назад': '只前后移动',
    'Только вбок': '只左右移动',
    'Человек: базовый (тело, руки, ноги)': '人物：基础（身体、手臂、腿）',
    'Человек: улучшенный (+ пальцы, челюсть, глаза)': '人物：完整（+手指、下巴、眼睛）',
    'Человек: улучшенный + кости волос': '人物：完整 + 头发骨骼',
    'Животное (4 лапы, вид сбоку)': '动物（四条腿，侧面拍摄）',
    'вкл': '开',
    'выкл': '关',
    'да': '是',
    'нет': '否',
    'оставить': '保留',
    'убрать': '去掉',
    'бесшовный цикл (на месте)': '无缝循环（原地）',
    'ход от опорных ног': '跟着落地的脚走',
    'как в видео': '和视频一致',
    'до конца': '到结尾',
    'всё тело': '全身',
    '(по файлу на часть)': '（每部分一个文件）',
    '(один файл)': '（一个文件）',
    '(пакет)': '（批量）',
    '√ поза в кэше': '√ 已分析过',
    '(нет видео в папке)': '（文件夹里没有视频）',
    'Enter обзор…': '回车：浏览…',
    'Enter открыть раздел': '回车：打开',
    '►  Запустить': '►  开始',
    '► Папка': '► 文件夹',
    '× Кэш': '× 缓存',
    '≡ Настройки': '≡ 设置',
    '♥  ТГК': '♥  电报',
    '×  Выход': '×  退出',
    'выбор': '选择',
    'изменить': '修改',
    'действие': '确定',
    'выход': '退出',
    'назад': '返回',
    ' с': ' 秒',
    'Выберите настройки и нажмите «Запустить».': '调好选项，然后点“开始”。',
    'Работаю: {name} (на новом видео - минуты, потом мгновенно)': '处理中：{name}（新视频要几分钟，之后秒出）',
    '√ Готово ({n} шт.)  выберите, куда сохранить…': '√ 搞定了（{n} 个）  选个保存位置吧…',
    '× Ошибка: {e}': '× 出错了：{e}',
    'Удалено файлов кэша: {n}': '已清理 {n} 个缓存文件',
    'Не удалось открыть окно выбора: {e}': '打不开选择窗口：{e}',
    'Выбрано: {p}': '已选择：{p}',
    'Положите видео в папку программы.': '先把视频放进程序文件夹。',
    'Конец должен быть больше начала.': '结束时间要比开始时间晚。',
    'Открываю наш ТГК: ': '正在打开我们的电报频道：',
    '× Не удалось сохранить: {e}. Файлы остались рядом с видео.': '× 保存失败：{e}。文件还在视频旁边。',
    '√ Сохранено:': '√ 已保存到：',
    '{n} кадров, {fps:.0f} fps.  ': '{n} 帧，{fps:.0f} 帧/秒。  ',
    'Эта часть есть только у «Человек: улучшенный» (пальцы) или «+ кости волос».': '这个部位需要选“人物：完整”（手指）或“+ 头发骨骼”。',
    'Выберите видео': '选择视频',
    'Все файлы': '所有文件',
    'Куда сохранить анимацию': '保存到哪里？',
    'Куда сохранить анимации': '保存到哪里？',
    ' Части тела ': ' 身体部位 ',
    '   (нужен улучшенный человек)': '   （需要“人物：完整”）',
    'Вывод: ': '输出：',
    'отдельный файл на каждую часть': '每个部位单独一个文件',
    'одним файлом, все выбранные части вместе': '所选部位合成一个文件',
    'Выбрать все части': '全选',
    'Сбросить: всё тело одним файлом': '重置：全身，一个文件',
    '← Назад': '← 返回',
    'Пусто = всё тело. В файл всегда попадают родительские кости (таз, грудь…), чтобы часть стояла на своём месте.': '不选就是全身。上级骨骼（骨盆、胸部…）会一并带上，这样部位才在正确的位置。',
    'Лицо и голова (челюсть, глаза)': '脸和头（下巴、眼睛）',
    'Волосы (кости под физику)': '头发（物理骨骼）',
    'Торс и таз': '躯干和骨盆',
    'Левая рука': '左臂',
    'Левая кисть и пальцы': '左手和手指',
    'Правая рука': '右臂',
    'Правая кисть и пальцы': '右手和手指',
    'Левая нога': '左腿',
    'Правая нога': '右腿',
    'Голова и шея': '头和脖子',
    'Спина и таз': '背和骨盆',
    'Хвост': '尾巴',
    'Левая передняя лапа': '左前腿',
    'Правая передняя лапа': '右前腿',
    'Левая задняя лапа': '左后腿',
    'Правая задняя лапа': '右后腿',
    ' Настройки программы ': ' 程序设置 ',
    'Язык': '语言',
    'Тема': '主题',
}
DICTS = {"en": EN, "zh": ZH}
LANGS = [("ru", "Русский"), ("en", "English"), ("zh", "中文")]

THEMES = [
    ("neon", "Неон", ("#7dd3fc", "#c084fc", "#4ade80", "#f87171", "#fbbf24", "#f472b6", "#1e1b2e")),
    ("ocean", "Океан", ("#38bdf8", "#2dd4bf", "#86efac", "#fb7185", "#fde047", "#a5b4fc", "#0f2433")),
    ("sunset", "Закат", ("#fb923c", "#f472b6", "#a3e635", "#f87171", "#fde047", "#fda4af", "#2e1a1a")),
    ("matrix", "Матрица", ("#4ade80", "#22c55e", "#bef264", "#f87171", "#facc15", "#86efac", "#0d2414")),
    ("mono", "Моно", ("#e5e7eb", "#9ca3af", "#e5e7eb", "#f87171", "#d1d5db", "#d1d5db", "#262626")),
]
ACCENT = ACCENT2 = OK = BAD = WARN = PINK = HL = ""

cfg = {"lang": None, "theme": "neon"}

RU_LANGS = {"ru", "be", "uk", "kk"}
RU_SURE = {"RU", "BY", "UA", "KZ"}
RU_MAYBE = {"KG", "UZ", "TJ", "TM", "AM", "AZ", "GE", "MD", "LV", "LT", "EE"}
RU_MAYBE_LANGS = {"ky", "uz", "tg", "tk", "hy", "az", "ka", "lv", "lt", "et", "mo"}


def detect_lang():
    langs, countries = set(), set()
    try:
        import ctypes
        import locale
        buf = ctypes.create_unicode_buffer(85)
        ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85)
        names = [buf.value, locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")]
        for name in names:
            parts = name.replace("_", "-").split("-")
            langs.add(parts[0].lower())
            if len(parts) > 1:
                countries.add(parts[-1].upper())
    except Exception:
        pass
    if "zh" in langs or "CN" in countries:
        return "zh", True
    if langs & RU_LANGS or countries & RU_SURE:
        return "ru", True
    if countries & RU_MAYBE or langs & RU_MAYBE_LANGS:
        return "ru", False
    return "en", True


AUTO_LANG, AUTO_SURE = detect_lang()
CHOICES = ["en", "ru", "zh"]


def lang():
    return cfg["lang"] or AUTO_LANG


def tr(s):
    return s if lang() == "ru" else DICTS[lang()].get(s, s)


def tf(s, **kw):
    return tr(s).format(**kw)


def apply_theme():
    global ACCENT, ACCENT2, OK, BAD, WARN, PINK, HL
    pal = dict((k, v) for k, _, v in THEMES).get(cfg["theme"], THEMES[0][2])
    ACCENT, ACCENT2, OK, BAD, WARN, PINK, HL = pal


def load_cfg():
    try:
        with open(CONFIG, encoding="utf8") as fh:
            cfg.update({k: v for k, v in json.load(fh).items() if k in cfg})
    except (OSError, ValueError):
        pass
    apply_theme()


def save_cfg():
    try:
        with open(CONFIG, "w", encoding="utf8") as fh:
            json.dump(cfg, fh)
    except OSError:
        pass


apply_theme()


MOVES = [
    ("С перемещением (как в видео)", False, False),
    ("На месте: бег на месте", True, True),
    ("Только вперёд / назад", True, False),
    ("Только вбок", False, True),
]
WHO = ["Человек: базовый (тело, руки, ноги)",
       "Человек: улучшенный (+ пальцы, челюсть, глаза)",
       "Человек: улучшенный + кости волос",
       "Животное (4 лапы, вид сбоку)"]
st = {"loop": False, "foot": False, "who": 0, "vid": 0, "move": 1, "bob": True, "sigma": 1.5, "fps": 3,
      "start": 0.0, "end": 0.0, "batch": False, "msg": None, "kind": "info",
      "busy": False, "t0": 0.0, "page": "main", "split": False,
      "parts": {"human": [], "animal": []}}
PARTS_ROW = 11
RUN, OPEN, CLEAR, SETTINGS, SUPPORT, QUIT = 12, 13, 14, 15, 16, 17
N_ITEMS = 18


def hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


SHIFT = 0.18


def gradient(s, bold=True):
    a, b = hex2rgb(ACCENT), hex2rgb(ACCENT2)
    t = Text()
    for i, ch in enumerate(s):
        k = SHIFT * i / max(1, len(s) - 1)
        c = "#%02x%02x%02x" % tuple(int(a[j] + (b[j] - a[j]) * k) for j in range(3))
        t.append(ch, style=f"{'bold ' if bold else ''}{c}")
    return t


def banner():
    font = {"G": ("╔═╗", "║ ╦", "╚═╝"), "L": ("╦  ", "║  ", "╩═╝"), "O": ("╔═╗", "║ ║", "╚═╝"),
            "S": ("╔═╗", "╚═╗", "╚═╝"), "K": ("╦╔═", "╠╩╗", "╩ ╩"), "E": ("╔═╗", "║╣ ", "╚═╝"),
            ".": ("  ", "  ", "■ ")}
    art = Group(*(Align.center(gradient(" ".join(font[c][r] for c in NAME))) for r in range(3)))
    return Panel(art, box=box.DOUBLE, border_style=ACCENT2, padding=(0, 2), width=WIDTH)


def videos():
    v = []
    for e in ("mp4", "mov", "avi", "mkv", "webm"):
        v += glob.glob(os.path.join(HERE, f"*.{e}"))
    return sorted(v)


def toggle(on, yes="вкл", no="выкл"):
    return Text(f"■ {tr(yes)}", style=f"bold {OK}") if on else Text(f"○ {tr(no)}", style="dim")


def bar(v, mx, n=12):
    k = round(n * v / mx)
    return Text("█" * k, style=ACCENT) + Text("░" * (n - k), style="dim") + Text(f"  {v:.1f}", style="bold")


def kind_key():
    return "animal" if st["who"] == 3 else "human"


def parts_summary():
    ks = st["parts"][kind_key()]
    if not ks:
        return Text(tr("всё тело"), style="dim")
    names = dict(P.PARTS[kind_key()])
    t = Text(f"{len(ks)}: " + ", ".join(tr(names[k]).split(" (")[0] for k in ks)[:44], style=ACCENT2)
    return t + Text("  " + tr("(по файлу на часть)" if st["split"] else "(один файл)"), style="dim")


def settings(vids):
    name = os.path.basename(vids[st["vid"]]) if vids else tr("(нет видео в папке)")
    cached = vids and os.path.exists(vids[st["vid"]] + ".pose.npz")
    fps = FPS[st["fps"]]
    vid = Text(name[:38] + ("…" if len(name) > 38 else ""))
    if st["batch"]:
        vid.append("  " + tr("(пакет)"), style="dim")
    elif cached:
        vid.append("  " + tr("√ поза в кэше"), style=OK)
    return [
        ("■ ", "Видео", vid),
        ("☻", "Что в кадре", Text(tr(WHO[st["who"]]), style=ACCENT2 if st["who"] else "")),
        ("»", "Движение", Text(tr(MOVES[st["move"]][0]))),
        ("↕ ", "Подпрыгивание", toggle(st["bob"], "оставить", "убрать")),
        ("∞", "Зацикливание", toggle(st["loop"], "бесшовный цикл (на месте)", "выкл")),
        ("▲", "Без скольжения ног", toggle(st["foot"], "ход от опорных ног", "выкл")),
        ("≈", "Сглаживание", bar(st["sigma"], SIGMA_MAX)),
        ("¤ ", "FPS анимации", Text(tr("как в видео") if not fps else f"{fps}")),
        ("→ ", "Начало, сек", Text(f"{st['start']:.1f}")),
        ("← ", "Конец, сек", Text(f"{st['end']:.1f}" if st["end"] else tr("до конца"))),
        ("▒ ", "Все видео папки", toggle(st["batch"], "да", "нет")),
        ("♦", "Части тела", parts_summary()),
    ]


def settings_panel(vids, sel):
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(width=3)
    t.add_column(width=22)
    t.add_column(ratio=1)
    for i, (icon, label, value) in enumerate(settings(vids)):
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        lab = Text(tr(label), style=f"bold {ACCENT}" if on else "")
        val = Text.assemble(("◄ ", ACCENT2), value, (" ►", ACCENT2)) if on else value
        if on and i == 0:
            val.append("   " + tr("Enter обзор…"), style="dim")
        if on and i == PARTS_ROW:
            val.append("   " + tr("Enter открыть раздел"), style="dim")
        t.add_row(mark, icon, lab, val, style=f"on {HL}" if on else "")
    return Panel(t, title=gradient(f" {tr('Настройки')} "), title_align="left", box=box.ROUNDED,
                 border_style=ACCENT, padding=(1, 2), width=WIDTH)


def actions_panel(sel):
    defs = [(RUN, "►  Запустить", OK), (OPEN, "► Папка", ACCENT), (CLEAR, "× Кэш", WARN),
            (SETTINGS, "≡ Настройки", ACCENT2), (SUPPORT, "♥  ТГК", PINK), (QUIT, "×  Выход", BAD)]
    t = Table.grid(expand=True)
    for _ in defs:
        t.add_column(justify="center", ratio=1)
    cells = []
    for idx, label, color in defs:
        on = idx == sel
        cells.append(Text(f" {tr(label)} ", style=f"bold black on {color}" if on else f"bold {color}"))
    t.add_row(*cells)
    return Panel(t, box=box.ROUNDED, border_style=ACCENT2, padding=(0, 1), width=WIDTH)


def status_panel():
    if st["busy"]:
        el = time.time() - st["t0"]
        body = Text.assemble((f"{SPIN[int(el * 10) % len(SPIN)]} ", f"bold {ACCENT}"), st["msg"],
                             (f"   {el:.0f}{tr(' с')}", "dim"))
        color = ACCENT
    else:
        body = Text.from_markup(st["msg"] or tr("Выберите настройки и нажмите «Запустить»."))
        color = {"ok": OK, "err": BAD}.get(st["kind"], "grey50")
    return Panel(body, title=tr("Статус"), title_align="left", box=box.ROUNDED, border_style=color,
                 padding=(0, 2), width=WIDTH)


def footer():
    keys = [("↑↓", "выбор"), ("←→", "изменить"), ("Enter", "действие"), ("Esc", "назад"), ("q", "выход")]
    t = Text(justify="center")
    for k, d in keys:
        t.append(f" {k} ", style=f"bold black on {ACCENT}")
        t.append(f" {tr(d)}  ", style="dim")
    t.append(" L ", style=f"bold black on {ACCENT2}")
    t.append(" EN/RU/中文", style="dim")
    link = Text(justify="center")
    link.append("♥ ", style=PINK)
    link.append(SUPPORT_URL, style=f"underline {ACCENT} link {SUPPORT_URL}")
    return Align.center(Group(t, link), width=WIDTH)


def available(key):
    if key == "hair":
        return st["who"] == 2
    if key in ("handL", "handR"):
        return st["who"] in (1, 2)
    return True


def parts_rows():
    return [("part", k, t) for k, t in P.PARTS[kind_key()]] + [
        ("split", None, ""), ("all", None, "Выбрать все части"),
        ("none", None, "Сбросить: всё тело одним файлом"), ("back", None, "← Назад")]


def parts_panel(sel):
    ks = st["parts"][kind_key()]
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(width=4)
    t.add_column(ratio=1)
    for i, (kind, key, title) in enumerate(parts_rows()):
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        if kind == "part":
            ok = available(key)
            box_ = Text("[x]", style=f"bold {OK}") if key in ks else Text("[ ]", style="dim")
            lab = Text(tr(title) + ("" if ok else tr("   (нужен улучшенный человек)")),
                       style=(f"bold {ACCENT}" if on else "") if ok else "dim")
        elif kind == "split":
            box_ = Text("↔ ", style=ACCENT2)
            head = tr("Вывод: ")
            lab = Text(head) + (Text(tr("отдельный файл на каждую часть"), style=f"bold {OK}") if st["split"]
                                else Text(tr("одним файлом, все выбранные части вместе")))
            lab.stylize(f"bold {ACCENT}" if on else "", 0, len(head))
        else:
            box_, lab = Text("  "), Text(tr(title), style=f"bold {ACCENT}" if on else "")
        t.add_row(mark, box_, lab, style=f"on {HL}" if on else "")
    note = Text(tr("Пусто = всё тело. В файл всегда попадают родительские кости (таз, грудь…), чтобы часть "
                   "стояла на своём месте."), style="dim")
    return Group(Panel(t, title=gradient(tr(" Части тела ")), title_align="left", box=box.ROUNDED,
                       border_style=ACCENT, padding=(1, 2), width=WIDTH),
                 Panel(note, box=box.ROUNDED, border_style="grey50", padding=(0, 2), width=WIDTH))


def prog_rows():
    return ["lang", "theme", "back"]


def prog_panel(sel):
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(width=18)
    t.add_column(ratio=1)
    swatch = Text()
    for key, _, pal in THEMES:
        cur = key == cfg["theme"]
        swatch.append("[" if cur else " ", style="bold")
        swatch.append("██", style=pal[0])
        swatch.append("██", style=pal[1])
        swatch.append("]" if cur else " ", style="bold")
        swatch.append(" ")
    for i, row in enumerate(prog_rows()):
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        if row == "lang":
            lab, val = tr("Язык"), Text(dict(LANGS)[lang()])
        elif row == "theme":
            lab, val = tr("Тема"), swatch
        else:
            lab, val = "", Text(tr("← Назад"))
        if on and row != "back":
            val = Text.assemble(("◄ ", ACCENT2), val, (" ►", ACCENT2))
        t.add_row(mark, Text(lab, style=f"bold {ACCENT}" if on else ""), val, style=f"on {HL}" if on else "")
    return Panel(t, title=gradient(tr(" Настройки программы ")), title_align="left", box=box.ROUNDED,
                 border_style=ACCENT, padding=(1, 2), width=WIDTH)


def lang_panel(sel):
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(ratio=1)
    for i, (code, name) in enumerate([(c, dict(LANGS)[c]) for c in CHOICES]):
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        t.add_row(mark, Text(name, style=f"bold {ACCENT}" if on else ""), style=f"on {HL}" if on else "")
    note = Text("Up/Down + Enter   |   Вверх/Вниз + Enter   |   上下键 + 回车\nLater: key L   |   Позже: клавиша L   |   之后按 L 键切换",
                style="dim")
    return Group(Panel(t, title=gradient(" Language / Язык / 语言 "), title_align="left", box=box.ROUNDED,
                       border_style=ACCENT, padding=(1, 2), width=WIDTH),
                 Panel(note, box=box.ROUNDED, border_style="grey50", padding=(0, 2), width=WIDTH))


def render(sel, vids):
    if st["page"] == "lang":
        return Align.center(Group(banner(), lang_panel(sel)))
    if st["page"] == "parts":
        return Align.center(Group(banner(), parts_panel(sel), status_panel(), footer()))
    if st["page"] == "prog":
        return Align.center(Group(banner(), prog_panel(sel), status_panel(), footer()))
    return Align.center(Group(banner(), settings_panel(vids, sel), actions_panel(sel),
                              status_panel(), footer()))


def say(msg, kind="info"):
    st["msg"], st["kind"] = msg, kind


@contextlib.contextmanager
def quiet_native():
    sys.stderr.flush()
    saved, nul = os.dup(2), os.open(os.devnull, os.O_WRONLY)
    os.dup2(nul, 2)
    try:
        yield
    finally:
        os.dup2(saved, 2)
        os.close(saved)
        os.close(nul)


def job(vids):
    _, lx, lz = MOVES[st["move"]]
    targets = vids if st["batch"] else vids[st["vid"]:st["vid"] + 1]
    done = []
    keys = [k for k, _ in P.PARTS[kind_key()] if k in st["parts"][kind_key()]]
    try:
        with contextlib.redirect_stdout(io.StringIO()), quiet_native():
            for v in targets:
                say(tf("Работаю: {name} (на новом видео - минуты, потом мгновенно)", name=os.path.basename(v)))
                if st["who"] == 3:
                    done.append(animal2bvh.convert_animal(
                        v, None, st["sigma"], lx, not st["bob"], st["start"], st["end"], FPS[st["fps"]],
                        loop=st["loop"], foot_lock=st["foot"], parts=keys, split=st["split"]))
                else:
                    done.append(video2bvh.convert(v, None, st["sigma"], lx, lz, not st["bob"],
                                                  st["start"], st["end"], FPS[st["fps"]],
                                                  st["loop"], st["foot"], st["who"] in (1, 2), st["who"] == 2,
                                                  keys, st["split"]))
        say(f"[bold {OK}]" + tf("√ Готово ({n} шт.)  выберите, куда сохранить…", n=len(done)) + "[/]", "ok")
        st["pending"] = done
    except SystemExit as e:
        say(tf("× Ошибка: {e}", e=e), "err")
    except Exception as e:
        say(tf("× Ошибка: {e}", e=e), "err")
    st["busy"] = False


def clear_cache():
    n = 0
    for f in sum((glob.glob(os.path.join(HERE, f"*.{k}.npz")) for k in ("pose", "animal", "plus")), []):
        os.remove(f)
        n += 1
    say(tf("Удалено файлов кэша: {n}", n=n))


def pick_video(vids):
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        start = os.path.dirname(vids[st["vid"]]) if vids else HERE
        path = filedialog.askopenfilename(
            title=tr("Выберите видео"), initialdir=start,
            filetypes=[(tr("Видео"), "*.mp4 *.mov *.avi *.mkv *.webm *.m4v"), (tr("Все файлы"), "*.*")])
        root.destroy()
    except Exception as e:
        say(tf("Не удалось открыть окно выбора: {e}", e=e), "err")
        return
    if path:
        path = os.path.normpath(path)
        if path not in vids:
            vids.append(path)
        st["vid"] = vids.index(path)
        say(tf("Выбрано: {p}", p=path))


def change(sel, k, vids):
    d = -1 if k == "left" else 1
    if sel == 0 and k == "enter":
        pick_video(vids)
    elif sel == 0 and vids:
        st["vid"] = (st["vid"] + d) % len(vids)
    elif sel == 1:
        st["who"] = (st["who"] + d) % len(WHO)
    elif sel == 2:
        st["move"] = (st["move"] + d) % len(MOVES)
    elif sel == 3:
        st["bob"] = not st["bob"]
    elif sel == 4:
        st["loop"] = not st["loop"]
    elif sel == 5:
        st["foot"] = not st["foot"]
    elif sel == 6 and k != "enter":
        st["sigma"] = min(SIGMA_MAX, max(0.0, round(st["sigma"] + 0.5 * d, 1)))
    elif sel == 7:
        st["fps"] = (st["fps"] + d) % len(FPS)
    elif sel == 8 and k != "enter":
        st["start"] = max(0.0, round(st["start"] + 0.5 * d, 1))
    elif sel == 9 and k != "enter":
        st["end"] = max(0.0, round(st["end"] + 0.5 * d, 1))
    elif sel == 10:
        st["batch"] = not st["batch"]
    elif sel == PARTS_ROW:
        if k == "enter":
            st["page"] = "parts"
    elif k == "enter" and sel == RUN:
        if not vids:
            say(tr("Положите видео в папку программы."), "err")
        elif st["end"] and st["end"] <= st["start"]:
            say(tr("Конец должен быть больше начала."), "err")
        else:
            st["busy"], st["t0"] = True, time.time()
            threading.Thread(target=job, args=(vids,), daemon=True).start()
    elif k == "enter" and sel == OPEN:
        os.startfile(HERE)
    elif k == "enter" and sel == CLEAR:
        clear_cache()
    elif k == "enter" and sel == SETTINGS:
        st["page"] = "prog"
    elif k == "enter" and sel == SUPPORT:
        import webbrowser
        webbrowser.open(SUPPORT_URL)
        say(f"{tr('Открываю наш ТГК: ')}[link={SUPPORT_URL}]{SUPPORT_URL}[/link]", "ok")
    elif k == "enter" and sel == QUIT:
        return True
    return False


def prog_action(row, k):
    d = -1 if k == "left" else 1
    if row == "lang":
        i = [c for c, _ in LANGS].index(lang())
        cfg["lang"] = LANGS[(i + d) % len(LANGS)][0]
    elif row == "theme":
        i = [t for t, _, _ in THEMES].index(cfg["theme"])
        cfg["theme"] = THEMES[(i + d) % len(THEMES)][0]
        apply_theme()
    elif row == "back":
        return k == "enter"
    save_cfg()
    return False


def key():
    c = msvcrt.getwch()
    if c in ("\x00", "\xe0"):
        return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "")
    return {"\r": "enter", " ": "enter", "q": "quit", "й": "quit", "\x03": "quit", "\x1b": "esc",
                                                  "l": "lang", "L": "lang", "д": "lang", "Д": "lang"}.get(c, "")


def _move(src, dst):
    if os.path.abspath(src) == os.path.abspath(dst):
        return
    for a, b in ((src, dst), (src + ".blendshapes.json", dst + ".blendshapes.json")):
        if os.path.exists(a):
            shutil.copy2(a, b)
            os.remove(a)


def save_dialog(done):
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        paths = [f for d in done for f in d[3]]
        first = paths[0]
        if len(paths) == 1:
            path = filedialog.asksaveasfilename(
                title=tr("Куда сохранить анимацию"), initialdir=os.path.dirname(first),
                initialfile=os.path.basename(first), defaultextension=".bvh",
                filetypes=[("BVH (Blender)", "*.bvh")])
            saved = [os.path.normpath(path)] if path else []
            if path:
                _move(first, saved[0])
        else:
            folder = filedialog.askdirectory(title=tr("Куда сохранить анимации"), initialdir=os.path.dirname(first))
            saved = []
            for out in paths:
                if folder:
                    dst = os.path.normpath(os.path.join(folder, os.path.basename(out)))
                    _move(out, dst)
                    saved.append(dst)
        root.destroy()
    except Exception as e:
        say(tf("× Не удалось сохранить: {e}. Файлы остались рядом с видео.", e=e), "err")
        return
    where = saved if saved else paths
    n, fps = done[-1][1], done[-1][2]
    tail = f"{where[0]}" + (f"  (+{len(where) - 1})" if len(where) > 1 else "")
    say(f"[bold {OK}]{tr('√ Сохранено:')}[/] {tail}\n" + tf("{n} кадров, {fps:.0f} fps.  ", n=n, fps=fps)
        + "Blender: File → Import → Motion Capture (.bvh)", "ok")


def parts_action(row):
    kind, key, _ = row
    ks = st["parts"][kind_key()]
    if kind == "part":
        if not available(key):
            say(tr("Эта часть есть только у «Человек: улучшенный» (пальцы) или «+ кости волос»."), "err")
        elif key in ks:
            ks.remove(key)
        else:
            ks.append(key)
    elif kind == "split":
        st["split"] = not st["split"]
    elif kind == "all":
        ks[:] = [k for k, _ in P.PARTS[kind_key()] if available(k)]
    elif kind == "none":
        ks.clear()
    elif kind == "back":
        return True
    return False


def check_models():
    code = "en" if cfg["lang"] is None and not AUTO_SURE else lang()
    t = (lambda x: x) if code == "ru" else (lambda x: DICTS[code].get(x, x))
    print(t("Проверяю нейросети…"))

    def report(key, state, err):
        name, size = models.MODELS[key][0], models.MODELS[key][1]
        if state == "ok" or state == "done":
            print(f"  √ {name}")
        elif state == "download":
            print("  " + t("Скачиваю {name} ({mb} МБ)…").format(name=name, mb=size // 1048576))
        elif state == "fail":
            print(f"  × {name}: {err}")

    def progress(key, done, total):
        print(f"\r    {done * 100 // total}%", end="", flush=True)

    failed = models.ensure(progress=progress, report=report)
    if failed:
        names = ", ".join(models.MODELS[k][0] for k in failed)
        message = t("× Не скачалось: {names}. Нужен интернет; без этих моделей часть функций не заработает.").format(names=names)
        print(message)
        time.sleep(2.5)
        say(message, "err")
    else:
        print(t("Все нейросети на месте."))
        time.sleep(0.4)


def utf8_output():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def cli(args):
    utf8_output()
    if args[:1] == ["--version"]:
        print(f"Glo.Skel {VERSION}")
        return True
    if args[:1] == ["--selftest"]:
        import tempfile
        load_cfg()
        check_models()
        if len(args) > 1:
            out = os.path.join(tempfile.mkdtemp(), "selftest.bvh")
            if len(args) > 2 and args[2] == "animal":
                res = animal2bvh.convert_animal(args[1], out, end=2.0, loop=False)
            else:
                res = video2bvh.convert(args[1], out, end=2.0, plus=True)
            print("selftest ok:", res[1], "frames,", os.path.getsize(res[0]), "bytes")
        return True
    return False


def main():
    if cli(sys.argv[1:]):
        return
    os.system("")
    load_cfg()
    check_models()
    print(f"\x1b]0;{NAME} {VERSION}\x07", end="")
    vids, state = videos(), {"sel": 0, "psel": 0, "ssel": 0, "lsel": CHOICES.index(AUTO_LANG)}
    if cfg["lang"] is None and not AUTO_SURE:
        st["page"] = "lang"
    cur = lambda: {"parts": state["psel"], "prog": state["ssel"], "lang": state["lsel"]}.get(st["page"], state["sel"])
    with Live(get_renderable=lambda: render(cur(), vids), screen=True,
              refresh_per_second=12, vertical_overflow="crop") as live:
        while True:
            if st.get("pending") and not st["busy"]:
                done, st["pending"] = st["pending"], None
                save_dialog(done)
            if not msvcrt.kbhit():
                time.sleep(0.03)
                continue
            k = key()
            if k == "quit":
                break
            if k == "lang" and st["page"] != "lang":
                cfg["lang"] = CHOICES[(CHOICES.index(lang()) + 1) % len(CHOICES)]
                save_cfg()
                live.refresh()
                continue
            if st["page"] == "lang":
                if k in ("up", "down"):
                    state["lsel"] = (state["lsel"] + (1 if k == "down" else -1)) % len(CHOICES)
                elif k in ("enter", "esc"):
                    cfg["lang"] = CHOICES[state["lsel"]] if k == "enter" else AUTO_LANG
                    save_cfg()
                    st["page"] = "main"
                live.refresh()
                continue
            if st["page"] in ("parts", "prog"):
                rows, name = (parts_rows(), "psel") if st["page"] == "parts" else (prog_rows(), "ssel")
                state[name] %= len(rows)
                if k == "up":
                    state[name] = (state[name] - 1) % len(rows)
                elif k == "down":
                    state[name] = (state[name] + 1) % len(rows)
                elif k == "esc":
                    st["page"] = "main"
                elif k in ("enter", "left", "right"):
                    back = parts_action(rows[state[name]]) if name == "psel" else prog_action(rows[state[name]], k)
                    if back:
                        st["page"] = "main"
                live.refresh()
                continue
            if k == "up":
                state["sel"] = (state["sel"] - 1) % N_ITEMS
            elif k == "down":
                state["sel"] = (state["sel"] + 1) % N_ITEMS
            elif k and not st["busy"] and change(state["sel"], k, vids):
                break
            live.refresh()


if __name__ == "__main__":
    main()

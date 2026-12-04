import contextlib
import glob
import io
import json
import msvcrt
import os
import shutil
import subprocess
import sys
import threading
import time

def enable_vt():
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            return bool(k.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        pass
    return False


VT = enable_vt()

from rich import box
from rich.align import Align
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

os.environ.setdefault("GLOG_minloglevel", "3")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import animal2bvh
import face2bvh
import formats
import animations
import models
import nvidia_pose
import parts as P
import props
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
    'Чистый скелет (без видео: только анимации)': 'Clean skeleton (no video: animations only)',
    'Строю чистый скелет с выбранными анимациями': 'Building a clean skeleton with the chosen animations',
    'не нужно: чистый скелет': 'not needed: clean skeleton',
    'фото: скопировать позу': 'photo: copy the pose',
    'Видео и фото': 'Video and photo',
    'Фото поддерживаются только для человека.': 'Photos work for people only.',
    'Тело': 'Body',
    'Голова': 'Head',
    'Лицо': 'Face',
    'Свои': 'Yours',
    'Действия': 'Actions',
    'анимации': 'animations',
    'Анимации': 'Animations',
    'включено: {n}': 'on: {n}',
    'Enter или D: открыть окно': 'Enter or D: open the window',
    'Сила': 'Strength',
    'Выключить все': 'Turn all off',
    'Папка своих анимаций': 'Folder of your animations',
    'Создать свою (шаблон)': 'Create your own (template)',
    'своя': 'yours',
    'Бог анимаций': 'Animation god',
    'вкл/выкл': 'on/off',
    'сила': 'strength',
    'настройки': 'settings',
    'Создан шаблон: {p}': 'Template created: {p}',
    'Сила: множитель всех включённых анимаций (0,0-2,0). ◄ ► меняют.': 'Strength: multiplier of all enabled animations (0.0-2.0). ◄ ► change it.',
    'Выключить все анимации.': 'Turn all animations off.',
    'Свои анимации: положите в папку файлы .json (колебания суставов, лицо) или .bvh (повторяется поверх движения).': 'Your animations: put .json files (joint oscillations, face) or .bvh files (looped on top of the motion) into the folder.',
    'Создать в папке пример своей анимации .json, открыть можно в блокноте.': 'Create an example .json animation in the folder; open it in Notepad.',
    'Анимации: бог анимаций с кучей лёгких анимаций (дыхание, кивки, зевота…) и своими. Enter или D открывает окно.': 'Animations: the animation god window with many light animations (breathing, nods, yawn...) and your own. Enter or D opens it.',
    'Недавно': 'Recent',
    'Видео или фото из папки программы. ◄ ► листать, Enter: выбрать любой файл. Фото даёт позу (кости с картинки).': 'Videos from the program folder. ◄ ► to browse, Enter: pick any file.',
    'Что в кадре: человек (базовый или с пальцами и лицом), животное, только лицо или чистый скелет без видео (он играет анимации из окна «Бог анимаций», длина в строке «Конец»).': 'What is in the frame: a human (basic, or with fingers and face), an animal, or a face only.',
    '«На месте» для бега на месте и циклов; «с перемещением» как в видео.': '"In place" for running on the spot and loops; "with travel" as in the video.',
    'Подпрыгивание: оставить естественное покачивание таза или убрать.': 'Bounce: keep the natural sway of the hips or remove it.',
    'Бесшовный цикл: анимация без шва, годится для бега на месте.': 'Seamless loop: an animation without a seam, good for running in place.',
    'Без скольжения ног: ход считается от опорных ног.': 'No foot sliding: travel is computed from the planted feet.',
    'Сглаживание: больше значит плавнее, но теряются резкие движения.': 'Smoothing: more means smoother, but sharp moves get lost.',
    'FPS анимации: как в видео или 24, 25, 30, 60.': 'Animation FPS: as in the video, or 24, 25, 30, 60.',
    'Начало отрезка, сек. ◄ ► шаг 0,5.': 'Start of the range, sec. ◄ ► step 0.5.',
    'Конец отрезка, сек. 0 значит до конца видео.': 'End of the range, sec. 0 means to the end of the video.',
    'Обработать подряд все видео из папки программы.': 'Process every video in the program folder in a row.',
    'Кисти: «умный» режим ищет руки отдельной моделью, точнее, но дольше.': 'Hands: the "smart" mode finds hands with a separate model, more accurate but slower.',
    'Части тела: сохранить только выбранные части (лицо, руки, ноги…). Enter открывает раздел.': 'Body parts: keep only the chosen parts (face, arms, legs…). Enter opens the page.',
    'Предмет в руке: чашка, меч или своя модель. Enter открывает раздел.': 'Held object: a cup, a sword or your own model. Enter opens the page.',
    'Сборка персонажа: лицо, тело и пальцы из разных видео. Enter открывает раздел.': 'Character build: face, body and fingers from different videos. Enter opens the page.',
    'Формат файла: BVH, GLB (glTF) или оба.': 'File format: BVH, GLB (glTF) or both.',
    'Человек в кадре': 'Person in frame',
    'Точность': 'Precision',
    'высокая (два прохода, дольше)': 'high (two passes, slower)',
    'обычная': 'normal',
    'Точность: высокая усредняет кадр и его зеркальное отражение, поза чище и кости ровнее, но поиск позы идёт вдвое дольше.': 'Precision: high averages the frame and its mirror image, the pose is cleaner and bones steadier, but pose search takes about twice as long.',
    'авто (самый крупный)': 'auto (the biggest)',
    '№ {n} слева направо': 'No. {n} from the left',
    'Человек в кадре: если людей несколько, выберите кого вести. Enter показывает кадр с номерами.': 'Person in frame: with several people pick whom to follow. Enter shows a frame with numbers.',
    'Ищу людей в кадре…': 'Looking for people in the frame…',
    'Людей в кадре: {n}. Номера слева направо, зелёный: кого ведём.': 'People in frame: {n}. Numbered from the left, green: the one we follow.',
    'В кадре людей: {n}. Выбран: {w}.': 'People in frame: {n}. Chosen: {w}.',
    'самый крупный': 'the biggest',
    'Запустить конвертацию выбранного видео (клавиша R).': 'Start converting the selected video (key R).',
    'Открыть папку программы с результатами.': 'Open the program folder with the results.',
    'Удалить кэш поз (повторный запуск станет дольше).': 'Delete the pose cache (the next run will take longer).',
    'Язык, тема, облако NVIDIA и видео-инструкция.': 'Language, theme, NVIDIA cloud and the video tutorial.',
    'Наш Телеграм-канал.': 'Our Telegram channel.',
    'Выход (клавиша Q).': 'Quit (key Q).',
    'Источник': 'Source',
    'Движение и вид': 'Motion and look',
    'Время и частота': 'Time and rate',
    'Дополнительно': 'Extras',
    'Вывод': 'Output',
    'запуск': 'run',
    '► Видео: как получить и вставить ключ NVIDIA': '► Video: how to get and paste the NVIDIA key',
    'Видео-инструкция не найдена: help/nvidia_tutorial.mp4': 'Tutorial video not found: help/nvidia_tutorial.mp4',
    'Открываю видео-инструкцию в плеере по умолчанию.': 'Opening the tutorial in your default video player.',
    'Глубина и ход': 'Depth and travel',
    'облако NVIDIA': 'NVIDIA cloud',
    'офлайн': 'offline',
    'Ключ NVIDIA API': 'NVIDIA API key',
    'ID функции': 'Function ID',
    'задан': 'set',
    'не задан': 'not set',
    'Enter ввести': 'Enter to type',
    'Облако NVIDIA (3D Body Pose) улучшает ход вперёд-назад. Нужен свой ключ с build.nvidia.com и ffmpeg; видео при этом уходит на сервер NVIDIA. Без ключа или при ошибке работает офлайн.': 'The NVIDIA cloud (3D Body Pose) improves forward/back travel. You need your own key from build.nvidia.com and ffmpeg; the video is sent to NVIDIA servers. Without a key, or on an error, it works offline.',
    'Сначала введите ключ.': 'Enter the key first.',
    'Вставьте значение (пусто = удалить)': 'Paste the value (empty = remove)',
    'Сохранено в settings.json на этом компьютере.': 'Saved in settings.json on this computer.',
    'Ход и глубина из облака NVIDIA.': 'Travel and depth came from the NVIDIA cloud.',
    'Облако не сработало, использован офлайн-расчёт: {e}': 'The cloud did not work, the offline estimate was used: {e}',
    'Формат файла': 'File format',
    'BVH (Blender, Maya, Unity)': 'BVH (Blender, Maya, Unity)',
    'GLB / glTF (Blender, Godot, Unity, Unreal)': 'GLB / glTF (Blender, Godot, Unity, Unreal)',
    'оба: BVH и GLB': 'both: BVH and GLB',
    'Сборка персонажа': 'Character build',
    ' Сборка персонажа ': ' Character build ',
    'разделы из разных видео': 'sections from different videos',
    'разделов: {n}': 'sections: {n}',
    'Лицо (крупный план: голова, мимика)': 'Face (close-up: head, expressions)',
    'Тело (корпус, руки, ноги)': 'Body (torso, arms, legs)',
    'Пальцы (кисти крупно)': 'Fingers (hands close-up)',
    '(выкл)': '(off)',
    '► Собрать': '► Build',
    'Каждый раздел берёт своё видео. Сначала лицо, потом тело и пальцы. Результат: файл на раздел и character.glo.json; в Blender: --project character.glo.json (общая анимация одной модели).': 'Each section takes its own video. Face first, then body and fingers. Result: one file per section and character.glo.json; in Blender: --project character.glo.json (one shared animation of one model).',
    'Выберите видео хотя бы для одного раздела.': 'Pick a video for at least one section.',
    'Раздел «{sec}»: {name}': 'Section "{sec}": {name}',
    '√ Собрано разделов: {n}  выберите папку…': '√ Sections built: {n}  choose a folder…',
    'Куда сохранить персонажа': 'Where to save the character',
    'Только лицо (говорящая голова, плеч не нужно)': 'Face only (talking head, no shoulders needed)',
    'голова': 'head',
    'правая нога': 'right leg',
    'левая нога': 'left leg',
    'Видно лишь часть времени, пропажи достроены по соседним кадрам (см. .fill.json): {p}': 'Seen only part of the time, gaps filled from the neighbouring frames (see .fill.json): {p}',
    'Не в кадре, кости не созданы: {p}': 'Not in the frame, no bones made: {p}',
    'коробка': 'box',
    'мяч': 'ball',
    'меч': 'sword',
    'палка': 'stick',
    'книга': 'book',
    'телефон': 'phone',
    'бутылка': 'bottle',
    'чашка': 'cup',
    'Предмет попадёт в .bvh как кость в кисти и в файл .prop.json; в Blender его создаст и прикрепит скрипт blender/apply_bvh_to_model.py. 0 = весь клип.': 'The prop goes into the .bvh as a bone in the hand and into a .prop.json file; in Blender the script blender/apply_bvh_to_model.py creates and attaches it. 0 = whole clip.',
    'Предмет: 3D-модель или файл параметров': 'Prop: a 3D model or a parameters file',
    ' Предмет в руке ': ' Prop in hand ',
    '3D-модель или .json с параметрами': '3D model or a .json with parameters',
    'Загрузить файл…': 'Load a file…',
    'весь клип': 'whole clip',
    'Держит до, сек': 'Holds until, sec',
    'Держит с, сек': 'Holds from, sec',
    'поперёк кисти (рукоятка)': 'across the hand (handle)',
    'от ладони (чашка, телефон)': 'up from the palm (cup, phone)',
    'вдоль пальцев (меч, палка)': 'along the fingers (sword, stick)',
    'Как лежит в руке': 'How it sits in the hand',
    'Длина, см': 'Length, cm',
    'Толщина, см': 'Thickness, cm',
    'Ширина, см': 'Width, cm',
    'левая': 'left',
    'правая': 'right',
    'Рука': 'Hand',
    'Предмет': 'Prop',
    'левая рука': 'left hand',
    'правая рука': 'right hand',
    'из файла': 'from a file',
    'без предмета': 'no prop',
    'Предмет в руке': 'Prop in hand',
    '(только у «улучшенного» человека)': '(full person mode only)',
    'максимум: все попытки (дольше)': 'max: every attempt (slower)',
    'умный: отдельная модель на обрезках': 'smart: separate model on crops',
    'стандартный (общая модель)': 'standard (one shared model)',
    'Кисти': 'Hand finding',
    'Своя модель: скрипт blender/apply_bvh_to_model.py': 'Your own character: script blender/apply_bvh_to_model.py',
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
    'Видео из папки программы. ◄ ► листать, Enter: выбрать любой файл.': 'Videos from the program folder. ◄ ► to browse, Enter: pick any file.',
}
ZH = {
    'Чистый скелет (без видео: только анимации)': '干净骨架（无需视频：仅动画）',
    'Строю чистый скелет с выбранными анимациями': '正在用所选动画生成干净骨架',
    'не нужно: чистый скелет': '不需要：干净骨架',
    'фото: скопировать позу': '照片：复制姿势',
    'Видео и фото': '视频和照片',
    'Фото поддерживаются только для человека.': '照片仅支持人物。',
    'Тело': '身体',
    'Голова': '头部',
    'Лицо': '脸部',
    'Свои': '自定义',
    'Действия': '操作',
    'анимации': '动画',
    'Недавно': '最近',
    'Видео или фото из папки программы. ◄ ► листать, Enter: выбрать любой файл. Фото даёт позу (кости с картинки).': '程序文件夹中的视频或照片。用 ◄ ► 浏览，Enter 选择任意文件。照片会得到姿势（从图片提取骨骼）。',
    'Что в кадре: человек (базовый или с пальцами и лицом), животное, только лицо или чистый скелет без видео (он играет анимации из окна «Бог анимаций», длина в строке «Конец»).': '画面内容：人物（基础或含手指和面部）、动物或仅面部。',
    '«На месте» для бега на месте и циклов; «с перемещением» как в видео.': '“原地”用于原地跑和循环；“带位移”与视频一致。',
    'Подпрыгивание: оставить естественное покачивание таза или убрать.': '起伏：保留骨盆的自然晃动或去除。',
    'Бесшовный цикл: анимация без шва, годится для бега на месте.': '无缝循环：没有接缝的动画，适合原地跑。',
    'Без скольжения ног: ход считается от опорных ног.': '防滑步：根据着地的脚计算位移。',
    'Сглаживание: больше значит плавнее, но теряются резкие движения.': '平滑：数值越大越顺滑，但会丢失急速动作。',
    'FPS анимации: как в видео или 24, 25, 30, 60.': '动画帧率：与视频相同，或 24、25、30、60。',
    'Начало отрезка, сек. ◄ ► шаг 0,5.': '片段开始（秒），◄ ► 步长 0.5。',
    'Конец отрезка, сек. 0 значит до конца видео.': '片段结束（秒），0 表示到视频结尾。',
    'Обработать подряд все видео из папки программы.': '依次处理程序文件夹中的所有视频。',
    'Кисти: «умный» режим ищет руки отдельной моделью, точнее, но дольше.': '手部：“智能”模式用单独的模型找手，更准但更慢。',
    'Части тела: сохранить только выбранные части (лицо, руки, ноги…). Enter открывает раздел.': '身体部位：只保留所选部位（脸、手臂、腿…），回车打开页面。',
    'Предмет в руке: чашка, меч или своя модель. Enter открывает раздел.': '手持物：杯子、剑或自己的模型，回车打开页面。',
    'Сборка персонажа: лицо, тело и пальцы из разных видео. Enter открывает раздел.': '角色组装：来自不同视频的脸、身体和手指，回车打开页面。',
    'Формат файла: BVH, GLB (glTF) или оба.': '文件格式：BVH、GLB (glTF) 或两者。',
    'Человек в кадре': '画面中的人物',
    'Точность': '精度',
    'высокая (два прохода, дольше)': '高（两遍，较慢）',
    'обычная': '普通',
    'Точность: высокая усредняет кадр и его зеркальное отражение, поза чище и кости ровнее, но поиск позы идёт вдвое дольше.': '精度：高精度会对画面及其镜像取平均，姿态更干净、骨骼更稳，但姿态检测约慢一倍。',
    'авто (самый крупный)': '自动（最大的）',
    '№ {n} слева направо': '从左数第 {n} 位',
    'Человек в кадре: если людей несколько, выберите кого вести. Enter показывает кадр с номерами.': '画面中的人物：有多人时选择跟随谁。按 Enter 显示带编号的画面。',
    'Ищу людей в кадре…': '正在查找画面中的人物…',
    'Людей в кадре: {n}. Номера слева направо, зелёный: кого ведём.': '画面中有 {n} 人。从左到右编号，绿色为跟随对象。',
    'В кадре людей: {n}. Выбран: {w}.': '画面中有 {n} 人。已选择：{w}。',
    'самый крупный': '最大的',
    'Запустить конвертацию выбранного видео (клавиша R).': '开始转换所选视频（R 键）。',
    'Открыть папку программы с результатами.': '打开存放结果的程序文件夹。',
    'Удалить кэш поз (повторный запуск станет дольше).': '删除姿态缓存（下次运行会更慢）。',
    'Язык, тема, облако NVIDIA и видео-инструкция.': '语言、主题、NVIDIA 云端和视频教程。',
    'Наш Телеграм-канал.': '我们的 Telegram 频道。',
    'Выход (клавиша Q).': '退出（Q 键）。',
    'Источник': '来源',
    'Движение и вид': '动作与外观',
    'Время и частота': '时间与帧率',
    'Дополнительно': '更多',
    'Вывод': '输出',
    'запуск': '运行',
    '► Видео: как получить и вставить ключ NVIDIA': '► 视频：如何获取并填入 NVIDIA 密钥',
    'Видео-инструкция не найдена: help/nvidia_tutorial.mp4': '未找到教程视频：help/nvidia_tutorial.mp4',
    'Открываю видео-инструкцию в плеере по умолчанию.': '正在用默认播放器打开教程视频。',
    'Глубина и ход': '深度与移动',
    'облако NVIDIA': 'NVIDIA 云端',
    'офлайн': '离线',
    'Ключ NVIDIA API': 'NVIDIA API 密钥',
    'ID функции': '函数 ID',
    'задан': '已设置',
    'не задан': '未设置',
    'Enter ввести': '回车输入',
    'Сначала введите ключ.': '请先输入密钥。',
    'Сохранено в settings.json на этом компьютере.': '已保存在本机的 settings.json 中。',
    'Ход и глубина из облака NVIDIA.': '移动与深度来自 NVIDIA 云端。',
    'Формат файла': '文件格式',
    'оба: BVH и GLB': '两者：BVH 和 GLB',
    'Сборка персонажа': '角色组装',
    ' Сборка персонажа ': ' 角色组装 ',
    'разделы из разных видео': '来自不同视频的部分',
    'разделов: {n}': '部分：{n}',
    'Лицо (крупный план: голова, мимика)': '脸部（特写：头部、表情）',
    'Тело (корпус, руки, ноги)': '身体（躯干、手臂、腿）',
    'Пальцы (кисти крупно)': '手指（手部特写）',
    '(выкл)': '（关）',
    '► Собрать': '► 生成',
    'Каждый раздел берёт своё видео. Сначала лицо, потом тело и пальцы. Результат: файл на раздел и character.glo.json; в Blender: --project character.glo.json (общая анимация одной модели).': '每个部分使用各自的视频。先脸部，再身体和手指。结果：每部分一个文件和 character.glo.json；在 Blender 中使用 --project character.glo.json（同一模型的一份动画）。',
    'Выберите видео хотя бы для одного раздела.': '请至少为一个部分选择视频。',
    'Раздел «{sec}»: {name}': '部分“{sec}”：{name}',
    '√ Собрано разделов: {n}  выберите папку…': '√ 已生成部分：{n}  请选择文件夹…',
    'Куда сохранить персонажа': '角色保存到哪里',
    'Только лицо (говорящая голова, плеч не нужно)': '仅脸部（说话的头部，不需要肩膀）',
    'голова': '头',
    'правая нога': '右腿',
    'левая нога': '左腿',
    'Видно лишь часть времени, пропажи достроены по соседним кадрам (см. .fill.json): {p}': '只在部分时间可见，缺失部分根据前后帧补全（见 .fill.json）：{p}',
    'Не в кадре, кости не созданы: {p}': '不在画面中，未生成骨骼：{p}',
    'коробка': '盒子',
    'мяч': '球',
    'меч': '剑',
    'палка': '木棍',
    'книга': '书',
    'телефон': '手机',
    'бутылка': '瓶子',
    'чашка': '杯子',
    'Предмет попадёт в .bvh как кость в кисти и в файл .prop.json; в Blender его создаст и прикрепит скрипт blender/apply_bvh_to_model.py. 0 = весь клип.': '道具会作为手部骨骼写入 .bvh，并生成 .prop.json；在 Blender 中由脚本 blender/apply_bvh_to_model.py 创建并绑定。0 = 整个视频。',
    'Предмет: 3D-модель или файл параметров': '道具：3D模型或参数文件',
    ' Предмет в руке ': ' 手中道具 ',
    '3D-модель или .json с параметрами': '3D模型或参数 .json',
    'Загрузить файл…': '加载文件…',
    'весь клип': '整个视频',
    'Держит до, сек': '持有结束（秒）',
    'Держит с, сек': '持有开始（秒）',
    'поперёк кисти (рукоятка)': '横跨手掌（握把）',
    'от ладони (чашка, телефон)': '垂直手掌（杯子、手机）',
    'вдоль пальцев (меч, палка)': '沿手指方向（剑、棍）',
    'Как лежит в руке': '握持方式',
    'Длина, см': '长度（厘米）',
    'Толщина, см': '厚度（厘米）',
    'Ширина, см': '宽度（厘米）',
    'левая': '左',
    'правая': '右',
    'Рука': '手',
    'Предмет': '道具',
    'левая рука': '左手',
    'правая рука': '右手',
    'из файла': '来自文件',
    'без предмета': '无道具',
    'Предмет в руке': '手中道具',
    '(только у «улучшенного» человека)': '（仅“人物：完整”）',
    'максимум: все попытки (дольше)': '最强：全部尝试（更慢）',
    'умный: отдельная модель на обрезках': '智能：单独模型检测手部裁剪',
    'стандартный (общая модель)': '标准（通用模型）',
    'Кисти': '手部检测',
    'Своя модель: скрипт blender/apply_bvh_to_model.py': '用于自己的角色：脚本 blender/apply_bvh_to_model.py',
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
    'Видео из папки программы. ◄ ► листать, Enter: выбрать любой файл.': '程序文件夹里的视频。◄ ► 翻页，回车：选择任意文件。',
    'Анимации': '动画',
    'включено: {n}': '已开启：{n}',
    'Enter или D: открыть окно': '回车或 D：打开窗口',
    'Сила': '强度',
    'Выключить все': '全部关闭',
    'Папка своих анимаций': '自定义动画文件夹',
    'Создать свою (шаблон)': '新建自定义动画（模板）',
    'своя': '自定义',
    'Бог анимаций': '动画之神',
    'вкл/выкл': '开/关',
    'сила': '强度',
    'настройки': '设置',
    'Создан шаблон: {p}': '已创建模板：{p}',
    'Сила: множитель всех включённых анимаций (0,0-2,0). ◄ ► меняют.': '强度：所有已开启动画的倍数（0.0-2.0）。用 ◄ ► 调整。',
    'Выключить все анимации.': '关闭所有动画。',
    'Свои анимации: положите в папку файлы .json (колебания суставов, лицо) или .bvh (повторяется поверх движения).': '自定义动画：把 .json（关节摆动、面部）或 .bvh（叠加循环在动作上）文件放进文件夹。',
    'Создать в папке пример своей анимации .json, открыть можно в блокноте.': '在文件夹里新建一个 .json 动画示例，可用记事本打开。',
    'Анимации: бог анимаций с кучей лёгких анимаций (дыхание, кивки, зевота…) и своими. Enter или D открывает окно.': '动画：动画之神窗口，里面有很多轻量动画（呼吸、点头、打哈欠……）和你自己的动画。回车或 D 打开。',
    'Облако NVIDIA (3D Body Pose) улучшает ход вперёд-назад. Нужен свой ключ с build.nvidia.com и ffmpeg; видео при этом уходит на сервер NVIDIA. Без ключа или при ошибке работает офлайн.': 'NVIDIA 云端（3D Body Pose）能改善前后方向的位移。需要你自己的 build.nvidia.com 密钥和 ffmpeg；视频会发送到 NVIDIA 服务器。没有密钥或出错时离线运行。',
    'Вставьте значение (пусто = удалить)': '粘贴数值（留空 = 删除）',
    'Облако не сработало, использован офлайн-расчёт: {e}': '云端未生效，已改用离线计算：{e}',
}
DICTS ={"en": EN, "zh": ZH}
LANGS = [("ru", "Русский"), ("en", "English"), ("zh", "中文")]

THEMES = [
    ("neon", "Неон", ("#7dd3fc", "#c084fc", "#4ade80", "#f87171", "#fbbf24", "#f472b6", "#1e1b2e")),
    ("ocean", "Океан", ("#38bdf8", "#2dd4bf", "#86efac", "#fb7185", "#fde047", "#a5b4fc", "#0f2433")),
    ("sunset", "Закат", ("#fb923c", "#f472b6", "#a3e635", "#f87171", "#fde047", "#fda4af", "#2e1a1a")),
    ("matrix", "Матрица", ("#4ade80", "#22c55e", "#bef264", "#f87171", "#facc15", "#86efac", "#0d2414")),
    ("mono", "Моно", ("#e5e7eb", "#9ca3af", "#e5e7eb", "#f87171", "#d1d5db", "#d1d5db", "#262626")),
]
ACCENT = ACCENT2 = OK = BAD = WARN = PINK = HL = ""

cfg = {"lang": None, "theme": "neon", "nv_on": False, "nv_key": "", "nv_func": "", "last": {}}
LAST_KEYS = ["loop", "foot", "hands", "who", "move", "bob", "sigma", "fps", "split", "fmt", "parts", "person", "hq", "anims", "anim_k"]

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
    for k, v_ in (cfg.get("last") or {}).items():
        if k in LAST_KEYS and k in st and type(v_) is type(st[k]):
            st[k] = v_
    apply_theme()


def save_last():
    cfg["last"] = {k: st[k] for k in LAST_KEYS}
    save_cfg()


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
       "Животное (4 лапы, вид сбоку)",
       "Только лицо (говорящая голова, плеч не нужно)",
       "Чистый скелет (без видео: только анимации)"]
st = {"loop": False, "foot": False, "hands": 1, "who": 0, "vid": 0, "move": 1, "bob": True, "sigma": 1.5, "fps": 3,
      "start": 0.0, "end": 0.0, "batch": False, "msg": None, "kind": "info",
      "busy": False, "t0": 0.0, "log": [], "fmt": 0, "person": 0, "hq": False, "anims": [], "anim_k": 1.0, "page": "main", "split": False,
      "parts": {"human": [], "animal": []}}
PARTS_ROW = 12
PROP_ROW = 13
BUILD_ROW = 14
PERSON_ROW = 15
PRECISE_ROW = 16
ANIM_ROW = 17
FORMAT_ROW = 18
RUN, OPEN, CLEAR, SETTINGS, SUPPORT, QUIT = 19, 20, 21, 22, 23, 24
N_ITEMS = 25
MAX_PERSON = 4
FORMAT_TEXT = ["BVH (Blender, Maya, Unity)", "GLB / glTF (Blender, Godot, Unity, Unreal)", "оба: BVH и GLB"]
BUILD_KEYS = ["face", "body", "hands"]
BUILD_TITLES = {"face": "Лицо (крупный план: голова, мимика)", "body": "Тело (корпус, руки, ноги)",
                "hands": "Пальцы (кисти крупно)"}
bsec = {"face": -1, "body": -1, "hands": -1}
PROP_NAMES = {"cup": "чашка", "bottle": "бутылка", "phone": "телефон", "book": "книга", "stick": "палка",
              "sword": "меч", "ball": "мяч", "box": "коробка"}
PROP_KEYS = list(props.PRESETS)
AXIS_TEXT = {"along": "вдоль пальцев (меч, палка)", "up": "от ладони (чашка, телефон)", "across": "поперёк кисти (рукоятка)"}
pui = {"type": 0, "hand": "R", "size": [10.0, 10.0, 10.0], "axis": "up", "frm": 0.0, "to": 0.0, "file": None}
HANDS = ["off", "smart", "max"]
HANDS_TEXT = ["стандартный (общая модель)", "умный: отдельная модель на обрезках", "максимум: все попытки (дольше)"]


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


def term_lines():
    return shutil.get_terminal_size((100, 40)).lines


def banner():
    if term_lines() < 32:
        return Align.center(gradient(f" {NAME} ", True), width=WIDTH)
    font = {"G": ("╔═╗", "║ ╦", "╚═╝"), "L": ("╦  ", "║  ", "╩═╝"), "O": ("╔═╗", "║ ║", "╚═╝"),
            "S": ("╔═╗", "╚═╗", "╚═╝"), "K": ("╦╔═", "╠╩╗", "╩ ╩"), "E": ("╔═╗", "║╣ ", "╚═╝"),
            ".": ("  ", "  ", "■ ")}
    art = Group(*(Align.center(gradient(" ".join(font[c][r] for c in NAME))) for r in range(3)))
    return Panel(art, box=box.DOUBLE, border_style=ACCENT2, padding=(0, 2), width=WIDTH)


def videos():
    v = []
    for e in ("mp4", "mov", "avi", "mkv", "webm", "jpg", "jpeg", "png", "webp", "bmp"):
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


def prop_label(i):
    if i == 0:
        return tr("без предмета")
    if i <= len(PROP_KEYS):
        return tr(PROP_NAMES[PROP_KEYS[i - 1]])
    return tr("из файла") + (": " + os.path.basename(pui["file"]["model"] or "") if pui["file"] and pui["file"].get("model") else "")


def prop_summary():
    if pui["type"] == 0:
        return Text(tr("без предмета"), style="dim")
    hand = tr("правая рука") if pui["hand"] == "R" else tr("левая рука")
    return Text(f"{prop_label(pui['type'])}, {hand}", style=ACCENT2)


def build_prop():
    if pui["type"] == 0:
        return None
    if pui["type"] <= len(PROP_KEYS):
        spec = props.load_spec(PROP_KEYS[pui["type"] - 1], pui["hand"], list(pui["size"]))
        spec["axis"] = pui["axis"]
    elif pui["file"]:
        spec = props.normalize(dict(pui["file"], hand=pui["hand"]))
    else:
        return None
    if pui["to"] > pui["frm"]:
        spec["held"] = [pui["frm"], pui["to"]]
    return spec


def build_summary():
    n = sum(1 for k in BUILD_KEYS if bsec[k] >= 0)
    if not n:
        return Text(tr("разделы из разных видео"), style="dim")
    return Text(tf("разделов: {n}", n=n), style=ACCENT2)


def hands_value():
    t = Text(tr(HANDS_TEXT[st["hands"]]), style=ACCENT2 if st["hands"] else "")
    if st["who"] not in (1, 2):
        t.append("  " + tr("(только у «улучшенного» человека)"), style="dim")
    return t


def person_value():
    if not st["person"]:
        return Text(tr("авто (самый крупный)"))
    return Text(tf("№ {n} слева направо", n=st["person"]), style=ACCENT2)


def settings(vids):
    name = os.path.basename(vids[st["vid"]]) if vids else tr("(нет видео в папке)")
    cached = vids and os.path.exists(vids[st["vid"]] + ".pose.npz")
    fps = FPS[st["fps"]]
    vid = Text(name[:38] + ("…" if len(name) > 38 else ""))
    if st["who"] == 5:
        vid = Text(tr("не нужно: чистый скелет"), style="dim")
    elif st["batch"]:
        vid.append("  " + tr("(пакет)"), style="dim")
    elif vids and video2bvh.is_photo(vids[st["vid"]]):
        vid.append("  " + tr("фото: скопировать позу"), style=ACCENT2)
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
        ("☼", "Кисти", hands_value()),
        ("♦", "Части тела", parts_summary()),
        ("♣", "Предмет в руке", prop_summary()),
        ("▦", "Сборка персонажа", build_summary()),
        ("☺", "Человек в кадре", person_value()),
        ("◎", "Точность", toggle(st["hq"], "высокая (два прохода, дольше)", "обычная")),
        ("✿", "Анимации", anim_summary()),
        ("◊", "Формат файла", Text(tr(FORMAT_TEXT[st["fmt"]]), style=ACCENT2 if st["fmt"] else "")),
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
        if on and i in (PROP_ROW, BUILD_ROW):
            val.append("   " + tr("Enter открыть раздел"), style="dim")
        if on and i == PARTS_ROW:
            val.append("   " + tr("Enter открыть раздел"), style="dim")
        if i in GROUPS and term_lines() >= 40:
            t.add_row("", "", Text("── " + tr(GROUPS[i]) + " ", style=f"dim {ACCENT2}"), "")
        t.add_row(mark, icon, lab, val, style=f"on {HL}" if on else "")
    return Panel(t, title=gradient(f" {tr('Настройки')} "), title_align="left", box=box.ROUNDED,
                 border_style=ACCENT, padding=(0, 2), width=WIDTH)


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


HINTS = ['Видео из папки программы. ◄ ► листать, Enter: выбрать любой файл.', 'Что в кадре: человек (базовый или с пальцами и лицом), животное, только лицо или чистый скелет без видео (он играет анимации из окна «Бог анимаций», длина в строке «Конец»).', '«На месте» для бега на месте и циклов; «с перемещением» как в видео.', 'Подпрыгивание: оставить естественное покачивание таза или убрать.', 'Бесшовный цикл: анимация без шва, годится для бега на месте.', 'Без скольжения ног: ход считается от опорных ног.', 'Сглаживание: больше значит плавнее, но теряются резкие движения.', 'FPS анимации: как в видео или 24, 25, 30, 60.', 'Начало отрезка, сек. ◄ ► шаг 0,5.', 'Конец отрезка, сек. 0 значит до конца видео.', 'Обработать подряд все видео из папки программы.', 'Кисти: «умный» режим ищет руки отдельной моделью, точнее, но дольше.', 'Части тела: сохранить только выбранные части (лицо, руки, ноги…). Enter открывает раздел.', 'Предмет в руке: чашка, меч или своя модель. Enter открывает раздел.', 'Сборка персонажа: лицо, тело и пальцы из разных видео. Enter открывает раздел.', 'Человек в кадре: если людей несколько, выберите кого вести. Enter показывает кадр с номерами.', 'Точность: высокая усредняет кадр и его зеркальное отражение, поза чище и кости ровнее, но поиск позы идёт вдвое дольше.', 'Анимации: бог анимаций с кучей лёгких анимаций (дыхание, кивки, зевота…) и своими. Enter или D открывает окно.', 'Формат файла: BVH, GLB (glTF) или оба.', 'Запустить конвертацию выбранного видео (клавиша R).', 'Открыть папку программы с результатами.', 'Удалить кэш поз (повторный запуск станет дольше).', 'Язык, тема, облако NVIDIA и видео-инструкция.', 'Наш Телеграм-канал.', 'Выход (клавиша Q).']
GROUPS = {0: 'Источник', 2: 'Движение и вид', 7: 'Время и частота', 11: 'Дополнительно', 18: 'Вывод'}


def status_panel(sel=None, height=None, width=WIDTH):
    big = height is not None
    hint = tr(HINTS[sel]) if sel is not None and 0 <= sel < len(HINTS) else tr("Выберите настройки и нажмите «Запустить».")
    if st["busy"]:
        el = time.time() - st["t0"]
        now = Text.assemble((f"{SPIN[int(el * 10) % len(SPIN)]} ", f"bold {ACCENT}"), st["msg"] or "",
                            (f"   {el:.0f}{tr(' с')}", "dim"))
        color = ACCENT
    else:
        now = Text.from_markup(st["msg"]) if st["msg"] else Text(hint, style="dim")
        color = {"ok": OK, "err": BAD}.get(st["kind"], "grey50")
    if not big:
        return Panel(now, title=tr("Статус"), title_align="left", box=box.ROUNDED, border_style=color,
                     padding=(0, 2), width=width)
    parts = [now]
    if st["msg"] or st["busy"]:
        parts += [Text(""), Text(hint, style="dim")]
    old = st["log"][:-1] if st["log"] and st["log"][-1][1] == (st["msg"] and Text.from_markup(st["msg"]).plain) else st["log"]
    if old:
        parts += [Text(""), Text("── " + tr("Недавно") + " ", style=f"dim {ACCENT2}")]
        for stamp, line, kind in old[-6:]:
            parts.append(Text.assemble((stamp + "  ", "dim"), (line, {"ok": OK, "err": BAD}.get(kind, "grey62"))))
    return Panel(Group(*parts), title=tr("Статус"), title_align="left", box=box.ROUNDED, border_style=color,
                 padding=(1, 2), width=width, height=height)


def anim_items():
    return animations.catalog(animations.folder_of(HERE))


def anim_ids():
    return [x["id"] for x in anim_items()]


def anim_text(item, which):
    i = {"ru": 0, "en": 1, "zh": 2}.get(lang(), 0)
    return item[which][i]


def anim_summary():
    on = [i for i in st["anims"] if i in anim_ids()]
    t = Text(tf("включено: {n}", n=len(on)) if on else tr("выкл"), style=ACCENT2 if on else "dim")
    t.append("   " + tr("Enter или D: открыть окно"), style="dim")
    return t


def anim_rows():
    return ["power"] + [x["id"] for x in anim_items()] + ["all_off", "folder", "template"]


def tabs():
    t = Text(justify="center")
    for key_, label, page in (("A", "Настройки", "main"), ("D", "Бог анимаций", "anim")):
        on = st["page"] == page
        t.append(f" {key_} ", style=f"bold black on {ACCENT2 if on else 'grey50'}")
        t.append(f" {tr(label)} ", style=f"bold {ACCENT}" if on else "dim")
        t.append("  ")
    return Align.center(t, width=WIDTH)


AW = 50


def anim_group_name(g):
    if g < len(animations.GROUPS):
        return animations.GROUPS[g][{"ru": 0, "en": 1, "zh": 2}.get(lang(), 0)]
    return tr("Свои")


def anim_side(sel, height, width, focus):
    items = anim_items()
    rows = anim_rows()
    by_id = {x["id"]: x for x in items}
    sel = min(sel, len(rows) - 1)
    lines, seen = [], set()
    for i, row in enumerate(rows):
        g = "power" if row == "power" else ("act" if row not in by_id else by_id[row]["group"])
        if g not in seen and g != "power":
            seen.add(g)
            lines.append(("hdr", tr("Действия") if g == "act" else anim_group_name(g)))
        lines.append(("row", i))
    avail = max(6, height - 2 - 2 - 6)
    pos = next(k for k, (kind, v) in enumerate(lines) if kind == "row" and v == sel)
    top = min(max(0, pos - avail // 2), max(0, len(lines) - avail))
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=1)
    t.add_column(width=2)
    t.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    t.add_column(width=13, no_wrap=True)
    shown = lines[top:top + avail]
    for kind, v in shown:
        if kind == "hdr":
            t.add_row("", "", Text("── " + v + " ", style=f"dim {ACCENT2}"), "")
            continue
        row = rows[v]
        on = focus and v == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        sty = f"on {HL}" if on else ""
        if row == "power":
            t.add_row(mark, "≡", Text(tr("Сила"), style=f"bold {ACCENT}" if on else "bold"), bar(st["anim_k"], 2.0, 8), style=sty)
        elif row in ("all_off", "folder", "template"):
            label = {"all_off": "Выключить все", "folder": "Папка своих анимаций", "template": "Создать свою (шаблон)"}[row]
            t.add_row(mark, {"all_off": "×", "folder": "►", "template": "+"}[row],
                      Text(tr(label), style=f"bold {ACCENT}" if on else ""), "", style=sty)
        else:
            it = by_id[row]
            enabled = row in st["anims"]
            nm = Text(anim_text(it, "name"), style=f"bold {ACCENT}" if on else (OK if enabled else ""))
            if it["custom"]:
                nm.append(" ★", style=ACCENT2)
            t.add_row(mark, Text("■" if enabled else "○", style=f"bold {OK}" if enabled else "dim"), nm,
                      Text(tr("вкл"), style=OK) if enabled else "", style=sty)
    for _ in range(avail - len(shown)):
        t.add_row("", "", "", "")
    cur_ = rows[sel]
    text = anim_text(by_id[cur_], "desc") if cur_ in by_id else tr({
        "power": "Сила: множитель всех включённых анимаций (0,0-2,0). ◄ ► меняют.",
        "all_off": "Выключить все анимации.",
        "folder": "Свои анимации: положите в папку файлы .json (колебания суставов, лицо) или .bvh (повторяется поверх движения).",
        "template": "Создать в папке пример своей анимации .json, открыть можно в блокноте."}[cur_])
    keys = Text.assemble((" A " if focus else " D ", f"bold black on {ACCENT2}"), (" " + tr("настройки" if focus else "анимации") + " ", "dim"),
                         (" Enter ", f"bold black on {ACCENT}"), (" " + tr("вкл/выкл"), "dim"))
    on_n = len([i for i in st["anims"] if i in by_id])
    inner = Group(t, Text("─" * (width - 6), style=f"dim {ACCENT2}"), Text(text, style="dim"), Text(""), Align.center(keys))
    more = f"  ↑{top}  ↓{max(0, len(lines) - top - avail)}" if len(lines) > avail else ""
    title = gradient(f" {tr('Бог анимаций')} ")
    title.append(f" {on_n}/{len(items)}{more} ", style="dim")
    return Panel(inner, title=title, title_align="left", box=box.ROUNDED, border_style=ACCENT if focus else "grey50",
                 padding=(1, 2), width=width, height=height)


def anim_panel(sel):
    items = anim_items()
    rows = anim_rows()
    avail = max(6, term_lines() - 19)
    top = min(max(0, sel - avail // 2), max(0, len(rows) - avail))
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(width=3)
    t.add_column(width=26, no_wrap=True, overflow="ellipsis")
    t.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    by_id = {x["id"]: x for x in items}
    shown = rows[top:top + avail]
    for off, row in enumerate(shown):
        i = top + off
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        if row == "power":
            val = Text.assemble(("◄ ", ACCENT2), bar(st["anim_k"] - 0.0, 2.0, 12), (" ►", ACCENT2)) if on else bar(st["anim_k"], 2.0, 12)
            t.add_row(mark, "≋", Text(tr("Сила"), style=f"bold {ACCENT}" if on else ""), val, style=f"on {HL}" if on else "")
        elif row in ("all_off", "folder", "template"):
            label = {"all_off": "Выключить все", "folder": "Папка своих анимаций", "template": "Создать свою (шаблон)"}[row]
            icon = {"all_off": "×", "folder": "►", "template": "+"}[row]
            t.add_row(mark, icon, Text(tr(label), style=f"bold {ACCENT}" if on else ""), Text(tr("Enter"), style="dim") if on else "",
                      style=f"on {HL}" if on else "")
        else:
            it = by_id[row]
            enabled = row in st["anims"]
            name = Text(anim_text(it, "name"), style=f"bold {ACCENT}" if on else ("" if enabled else "dim"))
            val = Text(("■ " if enabled else "○ "), style=f"bold {OK}" if enabled else "dim", no_wrap=True, overflow="ellipsis")
            val.append(anim_text(it, "desc"), style="dim")
            if it["custom"]:
                val.append("  " + tr("своя"), style=ACCENT2)
            t.add_row(mark, "✿" if not it["custom"] else "★", name, val, style=f"on {HL}" if on else "")
    more_up, more_dn = top, max(0, len(rows) - top - avail)
    head = ""
    if more_up or more_dn:
        head = f"  ↑{more_up}  ↓{more_dn}"
    on_n = len([i for i in st["anims"] if i in by_id])
    title = gradient(f" {tr('Бог анимаций')} ") 
    title.append(f"  {on_n}/{len(items)}{head} ", style="dim")
    return Panel(t, title=title, title_align="left", box=box.ROUNDED, border_style=ACCENT, padding=(0, 2), width=WIDTH)


def anim_note(sel):
    rows = anim_rows()
    row = rows[min(sel, len(rows) - 1)]
    by_id = {x["id"]: x for x in anim_items()}
    if row in by_id:
        text = anim_text(by_id[row], "desc")
    else:
        text = {"power": "Сила: множитель всех включённых анимаций (0,0-2,0). ◄ ► меняют.",
                "all_off": "Выключить все анимации.",
                "folder": "Свои анимации: положите в папку файлы .json (колебания суставов, лицо) или .bvh (повторяется поверх движения).",
                "template": "Создать в папке пример своей анимации .json, открыть можно в блокноте."}[row]
        text = tr(text)
    keys = Text.assemble((" ↑↓ ", f"bold black on {ACCENT}"), (" " + tr("выбор") + "  ", "dim"),
                         (" Enter ", f"bold black on {ACCENT}"), (" " + tr("вкл/выкл") + "  ", "dim"),
                         (" ◄► ", f"bold black on {ACCENT}"), (" " + tr("сила") + "  ", "dim"),
                         (" A ", f"bold black on {ACCENT2}"), (" " + tr("настройки") + "  ", "dim"),
                         (" Esc ", f"bold black on {ACCENT}"), (" " + tr("назад"), "dim"))
    return Group(Panel(Text(text, style="dim"), box=box.ROUNDED, border_style="grey50", padding=(0, 2), width=WIDTH),
                 Align.center(keys, width=WIDTH))


def anim_action(sel, k):
    rows = anim_rows()
    row = rows[min(sel, len(rows) - 1)]
    d = -1 if k == "left" else 1
    if row == "power":
        if k != "enter":
            st["anim_k"] = min(2.0, max(0.0, round(st["anim_k"] + 0.25 * d, 2)))
    elif row == "all_off":
        if k == "enter":
            st["anims"] = []
    elif row == "folder":
        if k == "enter":
            os.makedirs(animations.folder_of(HERE), exist_ok=True)
            os.startfile(animations.folder_of(HERE))
    elif row == "template":
        if k == "enter":
            say(tf("Создан шаблон: {p}", p=animations.make_template(animations.folder_of(HERE))), "ok")
    elif k == "enter":
        if row in st["anims"]:
            st["anims"].remove(row)
        else:
            st["anims"].append(row)


def footer():
    keys = [("↑↓", "выбор"), ("←→", "изменить"), ("Enter", "действие"), ("R", "запуск"), ("Esc", "назад"), ("q", "выход")]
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
    return ["lang", "theme", "nv_on", "nv_key", "nv_help", "back"]


def nv_state():
    key, func = nvidia_pose.credentials()
    return bool(key), bool(func)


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
        elif row == "nv_on":
            lab, val = tr("Глубина и ход"), (Text(tr("облако NVIDIA"), style=f"bold {OK}") if cfg["nv_on"] else Text(tr("офлайн"), style="dim"))
        elif row == "nv_key":
            have = nv_state()[0]
            lab, val = tr("Ключ NVIDIA API"), Text("●●●●●●●● " + tr("задан") if have else tr("не задан"), style=OK if have else "dim")
            val.append("   " + tr("Enter ввести"), style="dim")
        elif row == "nv_func":
            have = nv_state()[1]
            lab, val = tr("ID функции"), Text(tr("задан") if have else tr("не задан"), style=OK if have else "dim")
            val.append("   " + tr("Enter ввести"), style="dim")
        elif row == "nv_help":
            lab, val = "", Text(tr("► Видео: как получить и вставить ключ NVIDIA"), style=f"bold {ACCENT2}")
        else:
            lab, val = "", Text(tr("← Назад"))
        if on and row in ("lang", "theme", "nv_on"):
            val = Text.assemble(("◄ ", ACCENT2), val, (" ►", ACCENT2))
        t.add_row(mark, Text(lab, style=f"bold {ACCENT}" if on else ""), val, style=f"on {HL}" if on else "")
    note = Text(tr("Облако NVIDIA (3D Body Pose) улучшает ход вперёд-назад. Нужен свой ключ с build.nvidia.com и ffmpeg; "
                   "видео при этом уходит на сервер NVIDIA. Без ключа или при ошибке работает офлайн."), style="dim")
    return Group(Panel(t, title=gradient(tr(" Настройки программы ")), title_align="left", box=box.ROUNDED,
                       border_style=ACCENT, padding=(1, 2), width=WIDTH),
                 Panel(note, box=box.ROUNDED, border_style="grey50", padding=(0, 2), width=WIDTH))


def prop_rows():
    return ["type", "hand", "w", "d", "l", "axis", "frm", "to", "file", "back"]


def prop_panel(sel):
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(width=22)
    t.add_column(ratio=1)
    is_model = pui["type"] > len(PROP_KEYS)
    for i, row in enumerate(prop_rows()):
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        dim = row in ("w", "d", "l") and (pui["type"] == 0 or is_model)
        if row == "type":
            lab, val = tr("Предмет"), Text(prop_label(pui["type"]), style=ACCENT2 if pui["type"] else "")
        elif row == "hand":
            lab, val = tr("Рука"), Text(tr("правая") if pui["hand"] == "R" else tr("левая"))
        elif row in ("w", "d", "l"):
            k = "wdl".index(row)
            lab, val = tr(("Ширина, см", "Толщина, см", "Длина, см")[k]), Text(f"{pui['size'][k]:.0f}")
        elif row == "axis":
            lab, val = tr("Как лежит в руке"), Text(tr(AXIS_TEXT[pui["axis"]]))
        elif row == "frm":
            lab, val = tr("Держит с, сек"), Text(f"{pui['frm']:.1f}")
        elif row == "to":
            lab, val = tr("Держит до, сек"), Text(f"{pui['to']:.1f}" if pui["to"] else tr("весь клип"))
        elif row == "file":
            lab, val = tr("Загрузить файл…"), Text(tr("3D-модель или .json с параметрами"), style="dim")
        else:
            lab, val = "", Text(tr("← Назад"))
        if on and row not in ("file", "back"):
            val = Text.assemble(("◄ ", ACCENT2), val, (" ►", ACCENT2))
        t.add_row(mark, Text(lab, style="dim" if dim else (f"bold {ACCENT}" if on else "")), val,
                  style=f"on {HL}" if on else "")
    note = Text(tr("Предмет попадёт в .bvh как кость в кисти и в файл .prop.json; в Blender его создаст и прикрепит "
                   "скрипт blender/apply_bvh_to_model.py. 0 = весь клип."), style="dim")
    return Group(Panel(t, title=gradient(tr(" Предмет в руке ")), title_align="left", box=box.ROUNDED,
                       border_style=ACCENT, padding=(1, 2), width=WIDTH),
                 Panel(note, box=box.ROUNDED, border_style="grey50", padding=(0, 2), width=WIDTH))


def prop_action(row, k):
    d = -1 if k == "left" else 1
    if row == "type":
        pui["type"] = (pui["type"] + d) % (len(PROP_KEYS) + 2)
        if 1 <= pui["type"] <= len(PROP_KEYS):
            shape, size, axis = props.PRESETS[PROP_KEYS[pui["type"] - 1]]
            pui["size"], pui["axis"] = [float(x) for x in size], axis
        elif pui["type"] > len(PROP_KEYS) and not pui["file"]:
            pui["type"] = 0 if d > 0 else len(PROP_KEYS)
    elif row == "hand":
        pui["hand"] = "L" if pui["hand"] == "R" else "R"
    elif row in ("w", "d", "l"):
        if k != "enter" and 1 <= pui["type"] <= len(PROP_KEYS):
            i = "wdl".index(row)
            pui["size"][i] = max(1.0, pui["size"][i] + d)
    elif row == "axis":
        order = list(AXIS_TEXT)
        pui["axis"] = order[(order.index(pui["axis"]) + d) % len(order)]
    elif row == "frm" and k != "enter":
        pui["frm"] = max(0.0, round(pui["frm"] + 0.5 * d, 1))
    elif row == "to" and k != "enter":
        pui["to"] = max(0.0, round(pui["to"] + 0.5 * d, 1))
    elif row == "file" and k == "enter":
        load_prop_file()
    elif row == "back":
        return k == "enter"
    return False


def load_prop_file():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(
            title=tr("Предмет: 3D-модель или файл параметров"),
            filetypes=[(tr("Предмет"), "*.json " + " ".join("*" + e for e in props.MODEL_EXT)), (tr("Все файлы"), "*.*")])
        root.destroy()
        if path:
            pui["file"] = props.load_spec(path, pui["hand"])
            pui["type"] = len(PROP_KEYS) + 1
            say(tf("Выбрано: {p}", p=os.path.normpath(path)))
    except Exception as e:
        say(tf("× Ошибка: {e}", e=e), "err")


def build_rows():
    return [("sec", k) for k in BUILD_KEYS] + [("run", None), ("back", None)]


def build_panel(sel, vids):
    t = Table.grid(padding=(0, 1), expand=True)
    t.add_column(width=2)
    t.add_column(width=38)
    t.add_column(ratio=1)
    for i, (kind, key_) in enumerate(build_rows()):
        on = i == sel
        mark = Text("▌", style=f"bold {ACCENT2}") if on else Text(" ")
        if kind == "sec":
            j = bsec[key_]
            val = Text(os.path.basename(vids[j])[:22], style=ACCENT2) if 0 <= j < len(vids) else Text(tr("(выкл)"), style="dim")
            if on:
                val = Text.assemble(("◄ ", ACCENT2), val, (" ►", ACCENT2), ("   " + tr("Enter обзор…"), "dim"))
            lab = Text(f"{BUILD_KEYS.index(key_) + 1}. " + tr(BUILD_TITLES[key_]), style=f"bold {ACCENT}" if on else "")
        elif kind == "run":
            lab, val = Text(tr("► Собрать"), style=f"bold {OK}"), Text("")
        else:
            lab, val = Text(""), Text(tr("← Назад"))
        t.add_row(mark, lab, val, style=f"on {HL}" if on else "")
    note = Text(tr("Каждый раздел берёт своё видео. Сначала лицо, потом тело и пальцы. Результат: файл на раздел и "
                   "character.glo.json; в Blender: --project character.glo.json (общая анимация одной модели)."), style="dim")
    return Group(Panel(t, title=gradient(tr(" Сборка персонажа ")), title_align="left", box=box.ROUNDED,
                       border_style=ACCENT, padding=(1, 2), width=WIDTH),
                 Panel(note, box=box.ROUNDED, border_style="grey50", padding=(0, 2), width=WIDTH))


def build_action(row, k, vids):
    kind, key_ = row
    d = -1 if k == "left" else 1
    if kind == "sec":
        if k == "enter":
            pick_video(vids)
            bsec[key_] = st["vid"]
        else:
            bsec[key_] = (bsec[key_] + 1 + d) % (len(vids) + 1) - 1
    elif kind == "run" and k == "enter":
        if not any(0 <= bsec[x] < len(vids) for x in BUILD_KEYS):
            say(tr("Выберите видео хотя бы для одного раздела."), "err")
        else:
            st["busy"], st["t0"] = True, time.time()
            threading.Thread(target=build_job, args=(list(vids),), daemon=True).start()
    elif kind == "back":
        return k == "enter"
    return False


def build_job(vids):
    _, lx, lz = MOVES[st["move"]]
    out, done = None, []
    try:
        with contextlib.redirect_stdout(io.StringIO()), quiet_native():
            for key_ in BUILD_KEYS:
                if not 0 <= bsec[key_] < len(vids):
                    continue
                v = vids[bsec[key_]]
                say(tf("Раздел «{sec}»: {name}", sec=tr(BUILD_TITLES[key_]).split(" (")[0], name=os.path.basename(v)))
                out = os.path.splitext(v)[0] + f".{key_}.bvh"
                if key_ == "face":
                    res = face2bvh.convert_face(v, out, st["sigma"], st["start"], st["end"], FPS[st["fps"]])
                elif key_ == "body":
                    res = video2bvh.convert(v, out, st["sigma"], lx, lz, not st["bob"], st["start"], st["end"],
                                            FPS[st["fps"]], st["loop"], st["foot"], False, False, [], False, "off", None)
                else:
                    res = video2bvh.convert(v, out, st["sigma"], lx, lz, not st["bob"], st["start"], st["end"],
                                            FPS[st["fps"]], False, False, True, False, ["handL", "handR"], False,
                                            HANDS[st["hands"]] if st["hands"] else "smart", None)
                done.append((key_, res))
        st["pending_build"] = done
        say(f"[bold {OK}]" + tf("√ Собрано разделов: {n}  выберите папку…", n=len(done)) + "[/]", "ok")
    except (SystemExit, Exception) as e:
        say(tf("× Ошибка: {e}", e=e), "err")
    st["busy"] = False


PART_FOR = {"face": "face", "body": "body", "hands": "hands"}


def build_save(done):
    try:
        import json
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        first = done[0][1][0]
        folder = filedialog.askdirectory(title=tr("Куда сохранить персонажа"), initialdir=os.path.dirname(first))
        root.destroy()
        folder = os.path.normpath(folder) if folder else os.path.dirname(first)
        secs = []
        for key_, res in done:
            dst = os.path.join(folder, os.path.basename(res[0]))
            _move(res[0], dst)
            secs.append({"name": key_, "bvh": os.path.basename(dst), "parts": PART_FOR[key_]})
        path = os.path.join(folder, "character.glo.json")
        with open(path, "w", encoding="utf8", newline="\n") as fh:
            json.dump({"version": 1, "sections": secs}, fh, ensure_ascii=False, indent=2)
    except Exception as e:
        say(tf("× Не удалось сохранить: {e}. Файлы остались рядом с видео.", e=e), "err")
        return
    say(f"[bold {OK}]{tr('√ Сохранено:')}[/] {path}\n"
        + "blender model.blend -b --python apply_bvh_to_model.py -- --project character.glo.json", "ok")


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


_probe = Console(width=WIDTH, file=io.StringIO())
CON = Console(force_terminal=True, color_system="truecolor") if VT else None


def render(sel, vids):
    pg = st["page"]
    if pg == "lang":
        return Align.center(Group(banner(), lang_panel(sel)))
    pages = {"build": lambda: [build_panel(sel, vids)], "parts": lambda: [parts_panel(sel)],
             "prop": lambda: [prop_panel(sel)], "prog": lambda: [prog_panel(sel)],
             "anim": lambda: [tabs(), anim_panel(sel), anim_note(sel)]}
    body = pages[pg]() if pg in pages else [tabs(), settings_panel(vids, sel), actions_panel(sel)]
    if pg == "anim":
        body = [tabs(), anim_panel(sel), anim_note(sel)]
    hint_sel = sel if pg == "main" else None
    cols = shutil.get_terminal_size((100, 40)).columns
    left_w = min(64, cols - WIDTH - AW - 4)
    if pg in ("main", "anim") and left_w >= 34:
        focus = pg == "anim"
        main = Group(banner(), settings_panel(vids, -1 if focus else sel), actions_panel(-1 if focus else sel), footer())
        height = len(_probe.render_lines(main, _probe.options, pad=False))
        grid = Table.grid(padding=(0, 1))
        grid.add_column(width=left_w)
        grid.add_column(width=WIDTH)
        grid.add_column(width=AW)
        grid.add_row(status_panel(None if focus else sel, height, left_w), main,
                     anim_side(sel if focus else st.get("asel", 0), height, AW, focus))
        return Align.center(grid)
    if pg == "anim":
        body = [tabs(), anim_panel(sel), anim_note(sel)]
    if cols >= WIDTH + 38:
        main = Group(banner(), *body, footer())
        height = len(_probe.render_lines(main, _probe.options, pad=False))
        grid = Table.grid(padding=(0, 1))
        grid.add_column(width=min(64, cols - WIDTH - 3))
        grid.add_column(width=WIDTH)
        grid.add_row(status_panel(hint_sel, height, min(64, cols - WIDTH - 3)), main)
        return Align.center(grid)
    return Align.center(Group(banner(), *body, status_panel(hint_sel), footer()))


def say(msg, kind="info"):
    st["msg"], st["kind"] = msg, kind
    plain = Text.from_markup(msg).plain if msg else ""
    if plain and (not st["log"] or st["log"][-1][1] != plain):
        st["log"].append((time.strftime("%H:%M"), plain, kind))
        del st["log"][:-30]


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


PART_NAMES = {"legL": "левая нога", "legR": "правая нога", "armL": "левая рука", "armR": "правая рука", "head": "голова"}


def visibility_notes():
    if st["who"] in (3, 4):
        return ""
    rep_ = video2bvh.LAST_REPORT
    lines = []
    if cfg["nv_on"] and rep_.get("cloud"):
        lines.append(tr("Ход и глубина из облака NVIDIA.") if rep_["cloud"] == "ok"
                     else tf("Облако не сработало, использован офлайн-расчёт: {e}", e=rep_["cloud"]))
    if rep_.get("people", 1) > 1:
        lines.append(tf("В кадре людей: {n}. Выбран: {w}.", n=rep_["people"], w=tr("самый крупный") if not st["person"] else st["person"]))
    if rep_["absent"]:
        lines.append(tf("Не в кадре, кости не созданы: {p}", p=", ".join(tr(PART_NAMES[x]) for x in rep_["absent"])))
    if rep_["partial"]:
        lines.append(tf("Видно лишь часть времени, пропажи достроены по соседним кадрам (см. .fill.json): {p}",
                        p=", ".join(tr(PART_NAMES[x]) for x in rep_["partial"])))
    return "\n".join(lines)


def job(vids):
    _, lx, lz = MOVES[st["move"]]
    targets = [None] if st["who"] == 5 else (vids if st["batch"] else vids[st["vid"]:st["vid"] + 1])
    done = []
    chosen = [i for i in st["anims"] if i in anim_ids()]
    keys = [k for k, _ in P.PARTS[kind_key()] if k in st["parts"][kind_key()]]
    try:
        with contextlib.redirect_stdout(io.StringIO()), quiet_native():
            for v in targets:
                if v is None:
                    say(tr("Строю чистый скелет с выбранными анимациями"))
                    done.append(video2bvh.clean_skeleton(os.path.join(HERE, "clean_skeleton.bvh"), st["end"] or 10.0,
                                                         FPS[st["fps"]] or 30.0, chosen, st["anim_k"], keys, st["split"]))
                    continue
                if video2bvh.is_photo(v) and st["who"] in (3, 4):
                    say(tr("Фото поддерживаются только для человека."), "err")
                    continue
                say(tf("Работаю: {name} (на новом видео - минуты, потом мгновенно)", name=os.path.basename(v)))
                if st["who"] == 4:
                    done.append(face2bvh.convert_face(v, None, st["sigma"], st["start"], st["end"], FPS[st["fps"]]))
                elif st["who"] == 3:
                    done.append(animal2bvh.convert_animal(
                        v, None, st["sigma"], lx, not st["bob"], st["start"], st["end"], FPS[st["fps"]],
                        loop=st["loop"], foot_lock=st["foot"], parts=keys, split=st["split"]))
                else:
                    done.append(video2bvh.convert(v, None, st["sigma"], lx, lz, not st["bob"],
                                                  st["start"], st["end"], FPS[st["fps"]],
                                                  st["loop"], st["foot"], st["who"] in (1, 2), st["who"] == 2,
                                                  keys, st["split"], HANDS[st["hands"]], build_prop(), False,
                                                  bool(cfg["nv_on"] and nv_state()[0]), st["person"], st["hq"], chosen, st["anim_k"]))
        if not done:
            st["busy"] = False
            return
        done = [(d_[0], d_[1], d_[2], formats.apply_format(d_[3], formats.FORMATS[st["fmt"]])) for d_ in done]
        done = [(d_[3][0],) + d_[1:] for d_ in done]
        st["notes"] = visibility_notes()
        say(f"[bold {OK}]" + tf("√ Готово ({n} шт.)  выберите, куда сохранить…", n=len(done)) + "[/]"
            + (("\n" + st["notes"]) if st["notes"] else ""), "ok")
        st["pending"] = done
    except SystemExit as e:
        say(tf("× Ошибка: {e}", e=e), "err")
    except Exception as e:
        say(tf("× Ошибка: {e}", e=e), "err")
    st["busy"] = False


def person_preview(vids):
    import people
    try:
        say(tr("Ищу людей в кадре…"))
        with contextlib.redirect_stdout(io.StringIO()), quiet_native():
            path, n = people.preview(vids[st["vid"]], st["person"])
        if path:
            os.startfile(path)
        say(tf("Людей в кадре: {n}. Номера слева направо, зелёный: кого ведём.", n=n), "ok")
    except BaseException as e:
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
            filetypes=[(tr("Видео и фото"), "*.mp4 *.mov *.avi *.mkv *.webm *.m4v *.jpg *.jpeg *.png *.webp *.bmp"), (tr("Все файлы"), "*.*")])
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
    elif sel == 11:
        st["hands"] = (st["hands"] + d) % len(HANDS)
    elif sel == PARTS_ROW:
        if k == "enter":
            st["page"] = "parts"
    elif sel == PROP_ROW:
        if k == "enter":
            st["page"] = "prop"
    elif sel == BUILD_ROW:
        if k == "enter":
            st["page"] = "build"
    elif sel == PERSON_ROW:
        if k == "enter":
            if not vids:
                say(tr("Положите видео в папку программы."), "err")
            elif not st["busy"]:
                st["busy"], st["t0"] = True, time.time()
                threading.Thread(target=person_preview, args=(vids,), daemon=True).start()
        else:
            st["person"] = (st["person"] + d) % (MAX_PERSON + 1)
    elif sel == PRECISE_ROW:
        st["hq"] = not st["hq"]
    elif sel == ANIM_ROW:
        if k == "enter":
            st["page"] = "anim"
    elif sel == FORMAT_ROW:
        st["fmt"] = (st["fmt"] + d) % len(FORMAT_TEXT)
    elif k == "enter" and sel == RUN:
        if not vids and st["who"] != 5:
            say(tr("Положите видео в папку программы."), "err")
        elif st["end"] and st["end"] <= st["start"] and st["who"] != 5:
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
    elif row == "nv_on":
        if not cfg["nv_on"] and not nv_state()[0]:
            say(tr("Сначала введите ключ."), "err")
        else:
            cfg["nv_on"] = not cfg["nv_on"]
    elif row in ("nv_key", "nv_func") and k == "enter":
        ask_secret(row)
    elif row == "nv_help" and k == "enter":
        play_tutorial()
    elif row == "back":
        return k == "enter"
    save_cfg()
    return False


def play_tutorial():
    path = os.path.join(HERE, "help", "nvidia_tutorial.mp4")
    if not os.path.exists(path):
        say(tr("Видео-инструкция не найдена: help/nvidia_tutorial.mp4"), "err")
        return
    try:
        os.startfile(path)
        say(tr("Открываю видео-инструкцию в плеере по умолчанию."), "ok")
    except OSError as e:
        say(tf("× Ошибка: {e}", e=e), "err")


def ask_secret(row):
    try:
        import tkinter as tk
        from tkinter import simpledialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        title = tr("Ключ NVIDIA API") if row == "nv_key" else tr("ID функции")
        value = simpledialog.askstring(title, tr("Вставьте значение (пусто = удалить)"), parent=root,
                                       show="*" if row == "nv_key" else None)
        root.destroy()
    except Exception as e:
        say(tf("× Ошибка: {e}", e=e), "err")
        return
    if value is not None:
        cfg[row] = value.strip()
        if not nv_state()[0]:
            cfg["nv_on"] = False
        say(tr("Сохранено в settings.json на этом компьютере."), "ok")


def key():
    c = msvcrt.getwch()
    if c in ("\x00", "\xe0"):
        return {"H": "up", "P": "down", "K": "left", "M": "right", "G": "home", "O": "end", "I": "pgup", "Q": "pgdn"}.get(msvcrt.getwch(), "")
    return {"\r": "enter", " ": "enter", "q": "quit", "й": "quit", "\x03": "quit", "\x1b": "esc",
                                                  "l": "lang", "L": "lang", "д": "lang", "Д": "lang", "a": "winL", "A": "winL", "ф": "winL", "Ф": "winL",
                                                  "d": "winR", "D": "winR", "в": "winR", "В": "winR", "r": "run", "R": "run", "к": "run", "К": "run"}.get(c, "")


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
                initialfile=os.path.basename(first), defaultextension=os.path.splitext(first)[1],
                filetypes=[("BVH (Blender)", "*.bvh")] if first.endswith(".bvh") else [("GLB / glTF", "*.glb")])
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
        + "Blender: File → Import → Motion Capture (.bvh)\n" + tr("Своя модель: скрипт blender/apply_bvh_to_model.py")
        + (("\n" + st.get("notes", "")) if st.get("notes") else ""), "ok")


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


def startup_view(pct, text):
    k = round(40 * pct / 100)
    bar_ = Text("█" * k, style=ACCENT) + Text("░" * (40 - k), style="dim") + Text(f"  {pct:3d}%", style="bold")
    return Align.center(Group(banner(), Panel(Group(bar_, Text(text, style="dim")), box=box.ROUNDED,
                                              border_style=ACCENT, padding=(1, 2), width=WIDTH)))


def check_models():
    code = "en" if cfg["lang"] is None and not AUTO_SURE else lang()
    t = (lambda x: x) if code == "ru" else (lambda x: DICTS[code].get(x, x))
    keys = list(models.MODELS)
    total = sum(models.MODELS[k][1] for k in keys) or 1
    cur = {"done": 0, "part": 0, "text": t("Проверяю нейросети…")}
    failed = []

    def pct():
        return min(100, int(100 * (cur["done"] + cur["part"]) / total))

    def work():
        for key in keys:
            name, size = models.MODELS[key][0], models.MODELS[key][1]
            cur["text"] = t("Проверяю нейросети…") + "  " + name
            cur["part"] = 0

            def report(k, state, err, name=name, size=size):
                if state == "download":
                    cur["text"] = t("Скачиваю {name} ({mb} МБ)…").format(name=name, mb=size // 1048576)

            def progress(k, done, tot, size=size):
                cur["part"] = size * done // max(1, tot)

            failed.extend(models.ensure([key], progress=progress, report=report))
            cur["done"] += size
            cur["part"] = 0
        cur["text"] = t("Все нейросети на месте.") if not failed else ""

    th = threading.Thread(target=work, daemon=True)
    with Live(get_renderable=lambda: startup_view(pct(), cur["text"]), screen=True, refresh_per_second=10, console=CON):
        th.start()
        while th.is_alive():
            time.sleep(0.05)
        time.sleep(0.35)
    if failed:
        names = ", ".join(models.MODELS[k][0] for k in failed)
        message = t("× Не скачалось: {names}. Нужен интернет; без этих моделей часть функций не заработает.").format(names=names)
        print(message)
        time.sleep(2.5)
        say(message, "err")


def owns_console():
    try:
        import ctypes
        ids = (ctypes.c_uint * 8)()
        return ctypes.windll.kernel32.GetConsoleProcessList(ids, 8) <= 1
    except Exception:
        return True


def open_own_window():
    """Start the menu in a fresh console window so the old console text is not mixed into it."""
    if os.environ.get("GLOSKEL_WINDOW") or "--here" in sys.argv or not sys.stdin.isatty() or owns_console():
        return False
    cmd = [sys.executable] + ([] if getattr(sys, "frozen", False) else [os.path.abspath(__file__)])
    try:
        subprocess.Popen(cmd, env=dict(os.environ, GLOSKEL_WINDOW="1"), cwd=HERE,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
    except OSError:
        return False
    return True


def maximize_console():
    try:
        import ctypes
        u = ctypes.windll.user32
        buf = ctypes.create_unicode_buffer(256)
        for hwnd in (ctypes.windll.kernel32.GetConsoleWindow(), u.GetForegroundWindow()):
            if hwnd:
                u.GetClassNameW(hwnd, buf, 256)
                if buf.value in ("CASCADIA_HOSTING_WINDOW_CLASS", "ConsoleWindowClass"):
                    u.ShowWindow(hwnd, 3)
                    time.sleep(0.15)
                    return
    except Exception:
        pass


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
    if open_own_window():
        return
    os.system("")
    maximize_console()
    load_cfg()
    check_models()
    print(f"\x1b]0;{NAME} {VERSION}\x07", end="")
    vids, state = videos(), {"sel": 0, "psel": 0, "ssel": 0, "qsel": 0, "bsel": 0, "asel": 0, "lsel": CHOICES.index(AUTO_LANG)}
    if cfg["lang"] is None and not AUTO_SURE:
        st["page"] = "lang"
    cur = lambda: {"parts": state["psel"], "prog": state["ssel"], "prop": state["qsel"], "build": state["bsel"], "anim": state["asel"], "lang": state["lsel"]}.get(st["page"], state["sel"])
    sig = lambda: (st["msg"], st["kind"], st["busy"], len(st["log"]), shutil.get_terminal_size((100, 40)))
    last = {"sig": None, "t": 0.0}
    with Live(get_renderable=lambda: render(cur(), vids), screen=True, auto_refresh=False, console=CON,
              vertical_overflow="crop") as live:
        while True:
            if st.get("pending") and not st["busy"]:
                done, st["pending"] = st["pending"], None
                save_dialog(done)
            if st.get("pending_build") and not st["busy"]:
                done, st["pending_build"] = st["pending_build"], None
                build_save(done)
            if not msvcrt.kbhit():
                now, cur_sig = time.time(), sig()
                if cur_sig != last["sig"] or (st["busy"] and now - last["t"] > 0.1):
                    last["sig"], last["t"] = cur_sig, now
                    live.refresh()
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
            if k in ("winL", "winR") and st["page"] in ("main", "anim"):
                st["page"] = "main" if k == "winL" else "anim"
                live.refresh()
                continue
            if st["page"] == "anim":
                n_rows = len(anim_rows())
                state["asel"] %= n_rows
                st["asel"] = state["asel"]
                if k == "up":
                    state["asel"] = (state["asel"] - 1) % n_rows
                elif k == "down":
                    state["asel"] = (state["asel"] + 1) % n_rows
                elif k == "home":
                    state["asel"] = 0
                elif k == "end":
                    state["asel"] = n_rows - 1
                elif k == "pgup":
                    state["asel"] = max(0, state["asel"] - 8)
                elif k == "pgdn":
                    state["asel"] = min(n_rows - 1, state["asel"] + 8)
                elif k == "esc":
                    st["page"] = "main"
                elif k in ("enter", "left", "right"):
                    anim_action(state["asel"], k)
                    save_last()
                live.refresh()
                continue
            if st["page"] in ("parts", "prog", "prop", "build"):
                rows, name = {"parts": (parts_rows(), "psel"), "prog": (prog_rows(), "ssel"), "prop": (prop_rows(), "qsel"),
                              "build": (build_rows(), "bsel")}[st["page"]]
                state[name] %= len(rows)
                if k == "up":
                    state[name] = (state[name] - 1) % len(rows)
                elif k == "down":
                    state[name] = (state[name] + 1) % len(rows)
                elif k == "esc":
                    st["page"] = "main"
                elif k in ("enter", "left", "right"):
                    act = {"psel": lambda r: parts_action(r), "ssel": lambda r: prog_action(r, k), "qsel": lambda r: prop_action(r, k),
                           "bsel": lambda r: build_action(r, k, vids)}
                    back = act[name](rows[state[name]])
                    if back:
                        st["page"] = "main"
                live.refresh()
                continue
            if k in ("up", "down", "home", "end", "pgup", "pgdn") and not st["busy"]:
                st["msg"] = None
            if k == "up":
                state["sel"] = (state["sel"] - 1) % N_ITEMS
            elif k == "down":
                state["sel"] = (state["sel"] + 1) % N_ITEMS
            elif k == "home":
                state["sel"] = 0
            elif k == "end":
                state["sel"] = N_ITEMS - 1
            elif k == "pgup":
                state["sel"] = max(0, state["sel"] - 5)
            elif k == "pgdn":
                state["sel"] = min(N_ITEMS - 1, state["sel"] + 5)
            elif k == "run" and not st["busy"]:
                state["sel"] = RUN
                change(RUN, "enter", vids)
            elif k and not st["busy"] and change(state["sel"], k, vids):
                break
            if k in ("left", "right", "enter"):
                save_last()
            live.refresh()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        if os.environ.get("GLOSKEL_WINDOW"):
            input("Enter...")

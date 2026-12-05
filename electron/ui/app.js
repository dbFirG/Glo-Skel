const IC = {
  flag: 'M4 22V4M4 4h13l-2 4 2 4H4',
  check: 'M20 6 9 17l-5-5', x: 'M18 6 6 18M6 6l12 12', down: 'm6 9 6 6 6-6', up2: 'm18 15-6-6-6 6', right: 'm9 18 6-6-6-6', left: 'M19 12H5M12 19l-7-7 7-7', plus: 'M12 5v14M5 12h14',
  trash: 'M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6', dl: 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3', up: 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12',
  video: 'M23 7l-7 5 7 5V7zM1 5h15v14H1z', grid: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z', spark: 'M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z',
  cube: 'M21 8 12 3 3 8v8l9 5 9-5V8zM3 8l9 5 9-5M12 13v8', sliders: 'M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6',
  folder: 'M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2z',
  send: 'm22 2-7 20-4-9-9-4zM22 2 11 13', play: 'M6 3l14 9-14 9z', info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16v-4M12 8h.01',
  users: 'M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8',
  alert: 'M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z', clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2',
  refresh: 'M21 12a9 9 0 1 1-3-6.7L21 8M21 3v5h-5', key: 'M21 2l-9.6 9.6M15.5 7.5l3 3L22 7l-3-3M7.5 10.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z',
  file: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6', stop: 'M5 5h14v14H5z', camera: 'M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2zM12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
  eye: 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', repeat: 'M17 1l4 4-4 4M3 11V9a4 4 0 0 1 4-4h14M7 23l-4-4 4-4M21 13v2a4 4 0 0 1-4 4H3',
  hand: 'M18 11V6a2 2 0 0 0-4 0M14 10V4a2 2 0 0 0-4 0v6M10 10.5V6a2 2 0 0 0-4 0v8M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.9-5.9-2.4L3 16a2 2 0 0 1 3-2.7L8 15',
  layers: 'm12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5',
};
const ic = (n, c) => `<svg viewBox="0 0 24 24" fill="none" stroke="${c || 'currentColor'}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${IC[n]}"/></svg>`;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const $ = s => document.querySelector(s);

const FPS = [0, 24, 25, 30, 60], HANDS = ['off', 'smart', 'max'];
const WHO = [['Человек: базовый', 'Тело, руки, ноги'], ['Человек: улучшенный', '+ пальцы, челюсть, глаза'], ['Человек + волосы', 'улучшенный и кости волос'], ['Животное', '4 лапы, вид сбоку'], ['Только лицо', 'Говорящая голова, плеч не нужно'], ['Чистый скелет', 'Без видео, только анимации']];
const MOVES = ['С перемещением, как в видео', 'На месте: бег на месте', 'Только вперёд / назад', 'Только вбок'];
const LAST = ['loop', 'foot', 'hands', 'who', 'move', 'bob', 'sigma', 'fps', 'split', 'fmt', 'parts', 'person', 'hq', 'anims', 'anim_k'];
const AXES = [['along', 'Вдоль пальцев (меч)'], ['up', 'От ладони (чашка)'], ['across', 'Поперёк кисти']];
const PROPN = { cup: 'Чашка', bottle: 'Бутылка', phone: 'Телефон', book: 'Книга', stick: 'Палка', sword: 'Меч', ball: 'Мяч', box: 'Коробка' };
const PARTN = { face: 'Лицо и голова', hair: 'Волосы', torso: 'Торс и таз', armL: 'Левая рука', handL: 'Левая кисть и пальцы', armR: 'Правая рука', handR: 'Правая кисть и пальцы', legL: 'Левая нога', legR: 'Правая нога', head: 'Голова и шея', spine: 'Спина и таз', tail: 'Хвост', frontL: 'Левая передняя лапа', frontR: 'Правая передняя лапа', backL: 'Левая задняя лапа', backR: 'Правая задняя лапа' };
const CIS = ['BY', 'UA', 'KZ', 'KG', 'UZ', 'TJ', 'TM', 'AM', 'AZ', 'GE', 'MD', 'LV', 'LT', 'EE'];

const S = {
  view: 'boot', lang: 'ru', cfg: {}, eng: null, vid: null, status: '', statusKind: '', who: 0, move: 1, bob: true, loop: false, foot: false, sigma: 1.5, fps: 0, start: 0, end: 0,
  hands: 0, person: 0, hq: false, pmodel: 0, fmt: 0, anims: [], anim_k: 1, parts: { human: [], animal: [] }, split: false, advOpen: true,
  prop: { type: '', hand: 'R', size: [10, 10, 10], axis: 'up', frm: 0, to: 0, file: null },
  build: { face: null, body: null, hands: null }, batch: [], models: null, job: null, mode: 'job', result: null, saved: null, people: null, peopleBusy: false, viewer: null, vfile: null, vinfo: null, hot: false, buildDone: null,
};

const t = (s, v) => { let r = (S.lang === 'ru' ? s : (I18N[S.lang] && I18N[S.lang][s])) || s; if (v) for (const k in v) r = r.replace('{' + k + '}', v[k]); return r; };
const L3 = a => a[{ ru: 0, en: 1, zh: 2 }[S.lang]] || a[0];
const kind = () => (S.who === 3 ? 'animal' : 'human');
const api = (p, b) => gs.api(p, b === undefined ? {} : b);
const say = (m, k) => { S.status = m; S.statusKind = k || ''; const el = $('.status'); if (el) { el.firstChild.textContent = m; el.className = 'status ' + (k === 'err' ? 'err' : ''); } };

function save() {
  const last = {}; LAST.forEach(k => (last[k] = S[k]));
  api('/api/settings', { last });
}
function load(last) { LAST.forEach(k => { if (last && k in last && typeof last[k] === typeof S[k]) S[k] = last[k]; }); }

const seg = (key, opts, sel, extra) => `<div class="seg">${opts.map((o, i) => `<div data-a="set" data-k="${key}" data-v="${i}" ${extra || ''} class="${i === sel ? 'on' : ''}">${esc(o)}</div>`).join('')}</div>`;
const tog = (key, on) => `<div class="tog ${on ? 'on' : ''}" data-a="tog" data-k="${key}"><i></i></div>`;
const trow = (key, name, desc, on) => `<div class="tr"><div class="t"><b>${t(name)}</b>${desc ? `<small>${t(desc)}</small>` : ''}</div>${tog(key, on)}</div>`;
const chip = (txt, c) => `<span class="chip ${c || ''}">${txt}</span>`;
const btn = (txt, a, o = {}) => `<div class="btn ${o.p ? 'p' : ''} ${o.d ? 'd' : ''} ${o.big ? 'big' : ''} ${o.dis ? 'dis' : ''} ${o.block ? 'block' : ''}" data-a="${a}" ${o.attrs || ''}>${o.i ? ic(o.i) : ''}${txt}</div>`;
const card = (title, body, right, gap) => `<div class="card" ${gap ? `style="gap:${gap}px"` : ''}>${title ? `<h3>${title}${right ? `<span class="r">${right}</span>` : ''}</h3>` : ''}${body}</div>`;
const head = (title, sub, crumb) => `<div>${crumb ? `<div class="crumb" data-a="go" data-v="new">${ic('left').replace('<svg', '<svg width="14" height="14"')}${t(crumb)}</div>` : ''}<h1>${title}</h1>${sub ? `<div class="sub">${sub}</div>` : ''}</div>`;
const fmtT = s => { s = Math.round(s); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const mb = n => (n / 1048576).toFixed(1).replace('.', S.lang === 'ru' ? ',' : '.') + ' ' + t('МБ');
const base = p => String(p).split(/[\\/]/).pop();
const dirOf = p => String(p).replace(/[\\/][^\\/]*$/, '');

const NAV = [['new', 'Новая работа', 'video'], ['batch', 'Пакетная обработка', 'grid'], ['anim', 'Анимации', 'spark'], ['viewer', 'Просмотр BVH', 'cube'], ['settings', 'Настройки', 'sliders']];
const NAVOF = { parts: 'new', prop: 'new', build: 'new', people: 'new', run: 'new', result: 'new', lang: 'new' };

function shell(content, flush, fixed) {
  const nav = NAVOF[S.view] || S.view;
  return `<div class="title"><div class="logo">G</div><b>Glo.Skel</b><small>${S.eng ? S.eng.version : ''}</small><div class="wb"><button data-a="win" data-v="min">&#8211;</button><button data-a="win" data-v="max">&#9633;</button><button class="x" data-a="win" data-v="close">&#10005;</button></div></div>
  <div class="body"><div class="side">${NAV.map(n => `<div class="nav ${n[0] === nav ? 'on' : ''}" data-a="go" data-v="${n[0]}">${ic(n[2])}${t(n[1])}${n[0] === 'viewer' ? `<span class="chip acc beta">${t('БЕТА')}</span>` : ''}</div>`).join('')}<div class="grow"></div>
  <div class="seg" style="margin-bottom:6px">${['ru', 'en', 'zh'].map(l => `<div data-a="lang" data-v="${l}" class="${S.lang === l ? 'on' : ''}">${{ ru: 'RU', en: 'EN', zh: '中文' }[l]}</div>`).join('')}</div>
  ${btn(t('Папка результатов'), 'openapp', { i: 'folder', block: 1 })}${btn('Telegram', 'tg', { i: 'send', block: 1 })}
  <div class="row" style="padding:6px 4px;gap:6px"><span class="dot" style="background:var(--ok)"></span><span class="note" style="font-size:11px">${t('Работает офлайн')}</span></div></div>
  <div class="main ${flush ? 'flush' : ''} ${fixed ? 'fixed' : ''}">${content}</div></div>
  <div class="status ${S.statusKind === 'err' ? 'err' : ''}"><span>${esc(S.status || t('Готово к работе'))}</span><span class="sp"></span><span>${t('Версия')} ${S.eng ? S.eng.version : ''}</span></div>`;
}

function whoList() {
  return `<div class="col" style="gap:8px">${WHO.map((w, i) => `<div class="opt ${S.who === i ? 'on' : ''}" data-a="who" data-v="${i}"><span class="rd"></span><div><b style="font-weight:500">${t(w[0])}</b><small>${t(w[1])}</small></div></div>`).join('')}</div>`;
}

function vInfo() {
  const v = S.vid; if (!v) return '';
  const m = [v.seconds ? fmtT(v.seconds) : '', v.w ? v.w + '×' + v.h : '', v.fps ? Math.round(v.fps) + ' fps' : '', v.size ? mb(v.size) : ''].filter(Boolean).join(' · ');
  return m;
}

function vNew() {
  const nvOk = S.eng.nv.key;
  if (!S.vid && S.who !== 5) {
    const vids = S.eng.videos;
    return head(t('Новая работа'), t('Видео или фото человека или животного превращаются в анимацию BVH для Blender')) + `<div class="grid" style="flex:none"><div class="col" style="gap:16px">
    <div class="drop ${S.hot ? 'hot' : ''}"><div class="ic">${ic('up')}</div><b style="font-size:16px">${t('Перетащите видео или фото сюда')}</b><span class="sub">${t('или')}</span>${btn(t('Выбрать файл'), 'pick', { p: 1, i: 'folder' })}<span class="note">mp4 · mov · avi · mkv · webm · jpg · png · webp. ${t('Фото работают только для человека')}</span></div>
    ${vids.length ? card(t('Видео из папки программы'), vids.map((v, i) => `<div class="item"><div class="th"></div><div class="f1"><div class="nm">${esc(v.name)}</div></div>${v.cached ? chip('√ ' + t('поза в кэше'), 'ok') : ''}${btn(t('Выбрать'), 'choose', { attrs: `data-v="${i}"` })}</div>`).join(''), vids.length + ' ' + t('файлов')) : ''}</div>
    <div style="width:380px;flex:none">${card(t('Что в кадре'), whoList() + `<div class="note">${t('Выбор влияет на доступные настройки: пальцы только у «улучшенного» человека, волосы только у «+ волосы».')}</div>`)}</div></div>
    <div class="row" style="margin-top:auto"><span class="note">${t('Сначала выберите видео или фото')}</span><span class="sp"></span>${btn(t('Запустить'), 'noop', { dis: 1, i: 'play', big: 1 })}</div>`;
  }
  const v = S.vid, k = kind(), ks = S.parts[k];
  const filec = who5() ? card(t('Файл'), `<div class="note">${t('Видео не нужно: строится чистый скелет, он играет выбранные анимации. Длину задаёт «Конец».')}</div>`) :
    card(t('Файл'), `<div class="item" style="padding:0;flex-direction:column;align-items:stretch"><div style="height:142px;border-radius:10px;background:#202838 center/cover no-repeat ${v.thumb ? `url(${v.thumb})` : ''}"></div></div><div style="font-weight:500;word-break:break-all">${esc(v.name)}</div><div class="note">${vInfo()}</div><div class="row">${v.photo ? chip(t('фото: скопировать позу'), 'acc') : v.cached ? chip('√ ' + t('поза в кэше'), 'ok') : ''}<span class="sp"></span>${btn(t('Заменить'), 'pick')}</div>`);
  const partsV = ks.length ? ks.length + ': ' + ks.map(x => t(PARTN[x]).split(' (')[0]).join(', ') : t('Всё тело');
  const pv = S.prop.type ? (PROPN[S.prop.type] ? t(PROPN[S.prop.type]) : t('Свой файл')) + ', ' + t(S.prop.hand === 'R' ? 'правая рука' : 'левая рука') : t('Нет');
  const bn = Object.values(S.build).filter(Boolean).length;
  const on = S.anims.filter(i => S.eng.animations.some(a => a.id === i)).length;
  const run = who5() ? 'Запустить' : S.batch.some(b => b.on) && false ? '' : 'Запустить';
  return head(t('Новая работа'), t('Видео или фото превращаются в анимацию BVH для Blender')) + `<div class="grid">
  <div class="col" style="flex:none;width:290px;gap:16px">${filec}${card(t('Что в кадре'), `<select data-c="who">${WHO.map((w, i) => `<option value="${i}" ${S.who === i ? 'selected' : ''}>${t(w[0])}</option>`).join('')}</select>
    <div class="lab">${t('Человек в кадре')}</div><select data-c="person"><option value="0" ${S.person === 0 ? 'selected' : ''}>${t('Авто: самый крупный')}</option>${[1, 2, 3, 4].map(n => `<option value="${n}" ${S.person === n ? 'selected' : ''}>${t('Номер {n} слева', { n })}</option>`).join('')}</select>
    ${btn(t('Показать кадр с номерами'), 'people', { i: 'users', block: 1, dis: who5() || !S.vid })}`)}</div>
  <div class="col" style="gap:16px">${card(t('Основное'), `<div class="lab">${t('Движение')}</div><select data-c="move">${MOVES.map((m, i) => `<option value="${i}" ${S.move === i ? 'selected' : ''}>${t(m)}</option>`).join('')}</select>
    ${trow('bobOff', 'Убрать подпрыгивание', 'Таз не качается вверх-вниз', !S.bob)}${trow('loop', 'Бесшовный цикл', 'Начало и конец совпадают, для бега на месте', S.loop)}${trow('foot', 'Без скольжения ног', 'Ход считается от опорных ног', S.foot)}`)}
  ${card(t('Время и формат'), `<div class="row"><div class="f1 col" style="gap:6px"><div class="lab">${t('Начало, с')}</div><input type="number" step="0.5" min="0" data-i="start" value="${S.start}"></div><div class="f1 col" style="gap:6px"><div class="lab">${t('Конец, с')}</div><input type="number" step="0.5" min="0" data-i="end" value="${S.end}"></div></div>
    <div class="note">${t('0 = до конца видео')}</div><div class="lab">${t('Частота кадров')}</div>${seg('fps', FPS.map((f, i) => (f ? String(f) : t('Исходный'))), FPS.indexOf(S.fps))}<div class="lab">${t('Формат файла')}</div>${seg('fmt', ['BVH', 'GLB', t('Оба')], S.fmt)}`)}</div>
  <div class="col" style="gap:16px">${card(`<span class="adv-h" data-a="adv">${t('Продвинутые настройки')}</span>`, S.advOpen ? `<div class="row"><span class="lab f1">${t('Сглаживание')}</span><b>${S.sigma.toFixed(1)}</b></div><input type="range" min="0" max="8" step="0.5" value="${S.sigma}" data-i="sigma">
    <div class="lab">${t('Нейросеть позы')}</div>${seg('pmodel', [t('Стандартная'), 'GEM-X'], S.pmodel)}<div class="note">${S.pmodel ? t('GEM-X точнее, но на слабой видеокарте очень медленно. Видео до 60 с, один человек.') : t('GEM-X можно скачать в Настройках')}</div>
    <div class="lab">${t('Точность')}</div>${seg('hq', [t('Обычная'), t('Высокая (дольше)')], S.hq ? 1 : 0)}
    <div class="lab">${t('Кисти')}</div>${seg('hands', [t('Стандарт'), t('Умный'), t('Максимум')], S.hands)}<div class="note">${t('Умный режим точнее, но дольше. Только для улучшенного человека')}</div>
    ${trow('nv', 'Облако NVIDIA', 'Улучшает ход вперёд-назад. Видео уходит на сервер NVIDIA', !!(S.cfg.nv_on && nvOk))}` : '', ic(S.advOpen ? 'up2' : 'down').replace('<svg', '<svg width="16" height="16"'), 16)}
  ${card(t('Дополнения'), [['hand', 'Части тела', partsV, 'parts'], ['cube', 'Предмет в руке', pv, 'prop'], ['layers', 'Сборка персонажа', bn ? t('Разделов: {n}', { n: bn }) : t('Разделы из разных видео'), 'build'], ['spark', 'Анимации', on ? t('Включено: {n}', { n: on }) : t('Выкл'), 'anim']].map(r => `<div class="item" data-a="go" data-v="${r[3]}" style="cursor:pointer"><span style="color:var(--acc);width:18px">${ic(r[0])}</span><div class="f1"><div style="font-weight:500">${t(r[1])}</div><div class="mt">${esc(r[2])}</div></div>${ic('right').replace('<svg', '<svg width="16" height="16" style="color:var(--mut)"')}</div>`).join(''), '', 4)}</div></div>
  <div class="row foot"><span style="width:16px;color:var(--mut)">${ic('info')}</span><span class="sub">${t('Первый раз около 2 минут, повтор мгновенный')}</span><span class="sp"></span>${btn(t('Запустить'), 'run', { p: 1, i: 'play', big: 1 })}</div>`;
}
const who5 = () => S.who === 5;

function vParts() {
  const k = kind(), ks = S.parts[k], list = S.eng.parts[k];
  const avail = key => (key === 'hair' ? S.who === 2 : (key === 'handL' || key === 'handR') ? S.who === 1 || S.who === 2 : true);
  const rows = list.map(([key]) => { const ok = avail(key); return `<div class="item" data-a="part" data-v="${key}" style="cursor:${ok ? 'pointer' : 'not-allowed'};${ks.includes(key) ? 'background:var(--accd)' : ''}"><div class="cb ${ks.includes(key) ? 'on' : ''}">${ks.includes(key) ? ic('check') : ''}</div><div class="f1" style="${ok ? '' : 'opacity:.45'}"><b style="font-weight:500">${t(PARTN[key])}</b></div>${ok ? '' : chip(t('нужен улучшенный человек'), 'warn')}</div>`; }).join('');
  const names = ks.map(x => t(PARTN[x]).split(' (')[0]).join(', ');
  const fig = k === 'human' ? `<div class="fig" style="width:200px;height:330px">${[['face', 72, 0, 56, 60, '50%'], ['torso', 55, 66, 90, 110], ['armL', 20, 70, 28, 100], ['handL', 16, 174, 34, 34, '50%'], ['armR', 152, 70, 28, 100], ['handR', 150, 174, 34, 34, '50%'], ['legL', 58, 182, 40, 140], ['legR', 102, 182, 40, 140]].map(f => `<i class="${ks.includes(f[0]) ? 'on' : ''} ${avail(f[0]) ? '' : 'dis'}" data-a="part" data-v="${f[0]}" style="left:${f[1]}px;top:${f[2]}px;width:${f[3]}px;height:${f[4]}px;${f[5] ? 'border-radius:' + f[5] : ''}"></i>`).join('')}</div>` : '';
  return head(t('Части тела'), t('Оставьте в файле только нужное. Пусто означает всё тело'), 'Новая работа') + `<div class="grid"><div class="card f1">${`<h3>${t('Выберите части')}<span class="r">${chip(t(WHO[S.who][0]), 'acc')}</span></h3>`}${rows}</div>
  ${fig ? card(t('Схема'), fig) : ''}<div class="col" style="width:300px;flex:none">${card(t('Как сохранить'), seg('split', [t('Одним файлом'), t('Файл на часть')], S.split ? 1 : 0) + (ks.length ? `<div style="color:var(--acc);font-weight:500;font-size:12px">${t('Выбрано {n}: ', { n: ks.length })}${esc(names)}</div>` : `<div class="note">${t('Пусто = всё тело')}</div>`) + `<div class="note">${t('Родительские кости (таз, грудь…) всегда попадают в файл, чтобы часть стояла на своём месте.')}</div>` + btn(t('Выбрать все части'), 'partall', { block: 1 }) + btn(t('Сбросить: всё тело одним файлом'), 'partnone', { block: 1 }))}${btn(t('Готово'), 'go', { p: 1, i: 'check', big: 1, attrs: 'data-v="new"' })}</div></div>`;
}

function vProp() {
  const p = S.prop, keys = Object.keys(S.eng.props), isModel = p.type && !S.eng.props[p.type];
  return head(t('Предмет в руке'), t('Кость в кисти и файл .prop.json, в Blender предмет создастся сам'), 'Новая работа') + `<div class="grid"><div class="col">${card(t('Предмет'), `<div class="pick">${[['', 'Нет']].concat(keys.map(k => [k, PROPN[k]])).concat([['file', 'Свой файл']]).map(([k, n]) => `<div class="${(k === 'file' ? isModel : p.type === k) ? 'on' : ''}" data-a="proptype" data-v="${k}">${t(n)}</div>`).join('')}</div>${isModel ? `<div class="note">${esc(p.file && p.file.model ? base(p.file.model) : '')}</div>` : ''}`)}
  ${card(t('Положение в руке'), `<div class="lab">${t('Рука')}</div>${seg('phand', [t('Правая'), t('Левая')], p.hand === 'R' ? 0 : 1)}<div class="lab">${t('Как лежит в руке')}</div>${seg('paxis', AXES.map(a => t(a[1])), AXES.findIndex(a => a[0] === p.axis))}
    <div class="row">${['Ширина, см', 'Толщина, см', 'Длина, см'].map((n, i) => `<div class="f1 col" style="gap:6px"><div class="lab">${t(n)}</div><input type="number" min="1" data-i="psize${i}" value="${p.size[i]}" ${isModel || !p.type ? 'disabled' : ''}></div>`).join('')}</div>
    <div class="row"><div class="f1 col" style="gap:6px"><div class="lab">${t('Держит с, с')}</div><input type="number" step="0.5" min="0" data-i="pfrm" value="${p.frm}"></div><div class="f1 col" style="gap:6px"><div class="lab">${t('Держит до, с')}</div><input type="number" step="0.5" min="0" data-i="pto" value="${p.to}"></div></div><div class="note">0 = ${t('весь клип')}</div>`)}</div>
  <div class="col" style="width:300px;flex:none">${card(t('Предпросмотр'), `<div style="height:200px;border-radius:10px;background:rgba(12,20,14,.58);display:grid;place-items:center;color:var(--acc)"><div style="text-align:center"><div style="width:64px;margin:auto">${ic('hand')}</div><div class="note" style="margin-top:8px">${p.type ? (PROPN[p.type] ? t(PROPN[p.type]) : t('Свой файл')) + ' · ' + t(p.hand === 'R' ? 'правая рука' : 'левая рука') : t('Нет')}</div></div></div><div class="note">${t('Для своей модели: 3D-файл (.glb, .fbx, .obj) или .json с параметрами. Размеры у своей модели берутся из файла.')}</div>`)}
  ${btn(t('Убрать предмет'), 'propoff', { d: 1, i: 'trash', block: 1 })}${btn(t('Готово'), 'go', { p: 1, i: 'check', big: 1, attrs: 'data-v="new"' })}</div></div>`;
}

function vBuild() {
  const sec = [['face', 'Лицо', 'Крупный план: голова, мимика'], ['body', 'Тело', 'Корпус, руки, ноги'], ['hands', 'Пальцы', 'Кисти крупным планом']];
  return head(t('Сборка персонажа'), t('Лицо, тело и пальцы из разных видео в одну анимацию одной модели'), 'Новая работа') + `<div class="row" style="align-items:stretch">${sec.map((s, i) => { const f = S.build[s[0]]; return `<div class="card f1">${`<h3>${i + 1}. ${t(s[1])}<span class="r">${f ? chip(t('Видео выбрано'), 'ok') : chip(t('Выкл'))}</span></h3>`}<div class="note">${t(s[2])}</div>${f ? `<div style="font-weight:500;word-break:break-all">${esc(base(f))}</div>${btn(t('Заменить'), 'bpick', { attrs: `data-v="${s[0]}"`, block: 1 })}${btn(t('Убрать'), 'bclear', { attrs: `data-v="${s[0]}"`, block: 1 })}` : `<div style="height:80px;border:1.5px dashed #3A4560;border-radius:10px;display:grid;place-items:center;color:var(--mut)">${t('Добавить видео')}</div>${btn(t('Выбрать видео'), 'bpick', { i: 'folder', attrs: `data-v="${s[0]}"`, block: 1 })}`}</div>`; }).join('')}</div>
  ${card(t('Результат'), `<div class="note">${t('Для каждого раздела создаётся свой файл и общий character.glo.json. Затем выберите папку, куда всё сохранить.')}</div><div class="cmd">blender model.blend -b --python apply_bvh_to_model.py -- --project character.glo.json</div>`)}
  <div class="row" style="margin-top:auto">${btn(t('Назад'), 'go', { attrs: 'data-v="new"' })}<span class="sp"></span>${btn(t('Собрать'), 'dobuild', { p: 1, i: 'layers', big: 1 })}</div>`;
}

function vPeople() {
  const P = S.people;
  return head(t('Человек в кадре'), t('Если людей несколько, выберите, кого вести. Номера слева направо'), 'Новая работа') + `<div class="grid"><div class="card f1"><h3>${t('Кадр из видео')}<span class="r">${P && P.count != null ? chip(t('Людей в кадре: {n}', { n: P.count }), 'acc') : ''}</span></h3>
  ${S.peopleBusy ? `<div class="bar ind" style="margin:80px 0"><i></i></div><div class="note">${t('Ищу людей в кадре…')}</div>` : P && P.path ? `<img src="file:///${esc(P.path.replace(/\\/g, '/'))}?t=${Date.now()}" style="max-width:100%;max-height:420px;border-radius:10px;object-fit:contain;background:rgba(12,20,14,.58)">` : `<div class="note">${t('Нет кадра')}</div>`}<div class="note">${t('Зелёным отмечен тот, кого ведём.')}</div></div>
  <div class="col" style="width:300px;flex:none">${card(t('Кого вести'), [0, 1, 2, 3, 4].map(n => `<div class="opt ${S.person === n ? 'on' : ''}" data-a="person" data-v="${n}"><span class="rd"></span><b style="font-weight:500">${n ? t('Номер {n} слева', { n }) : t('Авто: самый крупный')}</b></div>`).join('') + btn(t('Обновить кадр'), 'people', { i: 'refresh', block: 1 }), '', 8)}${btn(t('Готово'), 'go', { p: 1, i: 'check', big: 1, attrs: 'data-v="new"' })}</div></div>`;
}

function vAnim() {
  const A = S.eng.animations, groups = S.eng.groups.concat([['Свои', 'Yours', '自定义']]);
  const on = S.anims.filter(i => A.some(a => a.id === i)).length;
  const col = g => { const items = A.filter(a => a.group === g); if (!items.length) return ''; return card(L3(groups[g]) + ' ' + (g === 3 ? '★' : ''), items.map(a => `<div class="anim ${S.anims.includes(a.id) ? 'on' : ''}" data-a="anim" data-v="${a.id}"><div class="t"><b style="font-weight:500">${esc(L3(a.name))}${a.custom ? ' ★' : ''}</b><small>${esc(L3(a.desc))}</small></div>${tog('x', S.anims.includes(a.id)).replace('data-a="tog"', '')}</div>`).join(''), items.filter(a => S.anims.includes(a.id)).length + ' / ' + items.length, 6); };
  return head(t('Бог анимаций'), t('Лёгкие анимации поверх движения. Включённые добавятся к результату')) + `<div class="grid" style="flex:none"><div class="col">${col(0)}</div><div class="col">${col(1)}</div><div class="col">${col(2)}${col(3)}</div>
  <div class="col" style="width:260px;flex:none">${card(t('Общие'), `<div class="row"><span class="lab f1">${t('Сила')}</span><b>${S.anim_k.toFixed(2)}</b></div><input type="range" min="0" max="2" step="0.25" value="${S.anim_k}" data-i="anim_k"><div class="note">${t('Множитель всех включённых анимаций, от 0 до 2')}</div><div class="chip acc">${t('Включено: {n}', { n: on })} / ${A.length}</div>${btn(t('Выключить все'), 'animoff', { i: 'x', block: 1 })}`)}
  ${card(t('Свои анимации'), `<div class="note">${t('Положите в папку файлы .json (колебания суставов, лицо) или .bvh (повторяется поверх движения).')}</div>${btn(t('Открыть папку'), 'animfolder', { i: 'folder', block: 1 })}${btn(t('Создать шаблон'), 'animtpl', { i: 'plus', block: 1 })}`)}</div></div>${packsCard()}`;
}

function packsCard() {
  const P = S.packs;
  if (!P) return '';
  const rows = P.map(p => {
    const dl = p.state === 'download', ok = p.installed;
    const chipv = dl ? chip(t('Скачиваю…'), 'acc') : p.state === 'error' ? chip(t('Не удалось скачать: {e}', { e: p.error }), 'err') : ok ? (p.update ? chip(t('Есть обновление'), 'warn') : chip(t('Установлен: {a} из {b}', { a: p.have, b: p.count }), 'ok')) : chip(t('Не установлен'));
    const items = ok ? S.eng.animations.filter(a => a.pack === p.id) : [];
    return `<div class="packrow"><div class="row"><div class="f1"><b style="font-weight:600">${esc(L3(p.name))}</b><div class="note">${t('{n} анимаций', { n: p.count })}</div></div>${chipv}${ok ? btn(t('Обновить'), 'packget', { i: 'refresh', attrs: `data-v="${p.id}"`, dis: dl }) + btn(t('Удалить'), 'packrm', { d: 1, i: 'trash', attrs: `data-v="${p.id}"` }) : btn(t('Скачать'), 'packget', { p: 1, i: 'dl', attrs: `data-v="${p.id}"`, dis: dl })}</div>
    ${items.length ? `<div class="packgrid">${items.map(a => `<div class="anim ${S.anims.includes(a.id) ? 'on' : ''}" data-a="anim" data-v="${esc(a.id)}"><div class="t"><b style="font-weight:500">${esc(L3(a.name))}</b></div><span class="rep" data-a="report" data-v="${esc(a.id)}" title="${esc(t('Пожаловаться на анимацию'))}">${ic('flag')}</span>${tog('x', S.anims.includes(a.id)).replace('data-a="tog"', '')}</div>`).join('')}</div>` : ''}</div>`;
  }).join('');
  return card(t('Паки анимаций'), `<div class="note">${t('Готовые наборы анимаций с GitHub. После скачивания они появятся здесь. Лучше работают в режиме «Чистый скелет».')}</div>${rows}`, '', 14);
}

function vBatch() {
  const cur = S.job && S.job.state === 'running' && S.mode === 'batch';
  const files = S.batch, n = files.filter(f => f.on).length;
  return head(t('Пакетная обработка'), t('Все файлы в списке обрабатываются подряд с параметрами из «Новой работы»')) + `<div class="grid"><div class="card f1"><h3>${t('Очередь')}<span class="r"><span style="display:flex;gap:8px">${btn(t('Добавить файлы'), 'bfiles', { i: 'plus' })}${btn(t('Все видео папки'), 'ball', { i: 'folder' })}${btn(t('Очистить'), 'bclearall', { i: 'trash' })}</span></span></h3>
  ${files.length ? files.map((f, i) => `<div class="item"><div class="cb ${f.on ? 'on' : ''}" data-a="btog" data-v="${i}">${f.on ? ic('check') : ''}</div><div class="f1"><div class="nm">${esc(base(f.path))}</div><div class="mt">${esc(dirOf(f.path))}</div></div><span data-a="brm" data-v="${i}" style="cursor:pointer;color:var(--mut);width:16px">${ic('x')}</span></div>`).join('') : `<div class="note" style="padding:40px;text-align:center">${t('Список пуст. Добавьте файлы.')}</div>`}</div>
  <div class="col" style="width:310px;flex:none">${card(t('Параметры пакета'), [['Что в кадре', t(WHO[S.who][0])], ['Движение', t(MOVES[S.move]).split(',')[0]], ['Частота кадров', S.fps ? S.fps : t('Исходный')], ['Формат файла', ['BVH', 'GLB', t('Оба')][S.fmt]]].map(r => `<div class="kv"><span>${t(r[0])}</span><b style="font-weight:500">${esc(r[1])}</b></div>`).join('') + btn(t('Изменить параметры'), 'go', { i: 'sliders', block: 1, attrs: 'data-v="new"' }), '', 10)}
  <div class="note">${t('Результаты сохранятся рядом с каждым видео. Ошибка в одном файле останавливает пакет.')}</div>${btn(t('Запустить') + (n ? ' (' + n + ')' : ''), 'runbatch', { p: 1, i: 'play', big: 1, dis: !n })}</div></div>`;
}

function vRun() {
  const j = S.job || { state: 'running', log: [], elapsed: 0 }, err = j.state === 'error';
  const title = S.mode === 'people' ? t('Ищу людей в кадре…') : err ? t('Не получилось') : t('Обработка');
  const logs = j.log.map(l => `<div class="${l[0] === 'file' ? 'f' : /error|Traceback|Exception/i.test(l[1]) ? 'e' : ''}">${esc(l[0] === 'file' ? t('Работаю: {name}', { name: l[1] }) : l[0] === 'msg' ? t({ gemx_run: 'GEM-X считает позу на видеокарте…', gemx_cpu: 'GEM-X считает позу на процессоре: это долго, около 4 минут на секунду видео', gemx_fk: 'Собираю скелет из результата GEM-X…', gemx_cached: 'GEM-X: беру готовый результат из кэша' }[l[1]] || 'Строю чистый скелет с выбранными анимациями') : l[1])}</div>`).join('');
  const mm = Math.floor(j.elapsed / 60), ss = String(Math.floor(j.elapsed % 60)).padStart(2, '0');
  return head(title, esc(j.file || '')) + `<div class="grid"><div class="col">${err ? `<div class="banner err">${ic('alert')}<div><b style="color:var(--err)">${t('Ошибка')}</b><div>${esc(j.error || '')}</div></div></div>` : ''}
  ${j.warn && j.warn.length ? `<div class="banner warn">${ic('alert')}<div>${j.warn.map(w => t('Фото поддерживаются только для человека.')).join('<br>')}</div></div>` : ''}
  ${card(err ? t('Остановлено') : t('Идёт обработка'), err ? '' : `<div class="bar ind"><i></i></div><div class="row"><span class="note">${t('На новом видео обработка занимает минуты, при повторе поза берётся из кэша и всё делается мгновенно.')}</span><b>${mm}:${ss}</b></div>`)}
  <div class="row">${err ? btn(t('Изменить параметры'), 'go', { i: 'sliders', attrs: 'data-v="new"' }) + '<span class="sp"></span>' + btn(t('Повторить'), 'rerun', { p: 1, i: 'refresh', big: 1 }) : '<span class="sp"></span>' + btn(t('Отменить'), 'cancel', { d: 1, i: 'stop', big: 1 })}</div></div>
  <div style="width:440px;flex:none">${card(t('Журнал'), `<div class="log" id="log">${logs || '<div>…</div>'}</div>`, btn(t('Копировать'), 'copylog', { i: 'file' }))}</div></div>`;
}

function vResult() {
  const R = S.result, n = R.notes || {}, files = R.items.flatMap(i => i.files), last = R.items[R.items.length - 1];
  const parts = { legL: 'Левая нога', legR: 'Правая нога', armL: 'Левая рука', armR: 'Правая рука', head: 'Голова' };
  const lines = [];
  (n.absent || []).forEach(p => lines.push([C_ERR, t(parts[p] || p), t('Не в кадре, кости не созданы')]));
  (n.partial || []).forEach(p => lines.push([C_WARN, t(parts[p] || p), t('Видно часть времени, достроено по соседним кадрам')]));
  const info = [];
  if (S.cfg.nv_on && n.cloud) info.push(n.cloud === 'ok' ? t('Ход и глубина из облака NVIDIA.') : t('Облако не сработало, использован офлайн-расчёт: {e}', { e: n.cloud }));
  if ((n.people || 1) > 1) info.push(t('В кадре людей: {n}. Выбран: {w}.', { n: n.people, w: S.person ? S.person : t('самый крупный') }));
  const sv = S.saved;
  return `<div class="row"><div class="f1">${head(t('Скелет готов'), `${last.frames} ${t('кадров')} · ${Math.round(last.fps)} fps`)}</div>${chip('√ ' + t('Успешно'), 'ok')}</div><div class="grid"><div class="col">
  ${card(t('Файлы'), files.map(f => `<div class="item" style="background:var(--pan2);padding:10px"><span style="color:var(--acc);width:20px">${ic('file')}</span><div class="f1"><div class="nm" style="white-space:normal;word-break:break-all">${esc(base(f))}</div></div>${/\.bvh$/i.test(f) ? btn(t('Смотреть в 3D'), 'view3d', { i: 'cube', attrs: `data-v="${esc(f)}"` }) : ''}</div>`).join(''), '', 8)}
  ${card(t('Куда сохранить'), sv ? `<div style="color:var(--ok);font-weight:500">√ ${t('Сохранено:')}</div><div style="word-break:break-all;user-select:text">${sv.map(esc).join('<br>')}</div><div class="row">${btn(t('Открыть папку'), 'showsaved', { i: 'folder' })}<span class="sp"></span>${btn(t('Новая работа'), 'newjob', { i: 'plus' })}</div>` : `<div class="note">${t('Файлы пока лежат рядом с видео. Выберите место сохранения.')}</div><div class="row">${btn(t('Открыть папку'), 'showres', { i: 'folder' })}<span class="sp"></span>${btn(t('Сохранить'), 'savefiles', { p: 1, i: 'dl', big: 1 })}</div>`)}
  ${card(t('Как открыть в Blender'), `<div>1.  File → Import → Motion Capture (.bvh)</div><div>2.  ${t('Своя модель: скрипт blender/apply_bvh_to_model.py')}</div>`, '', 8)}</div>
  <div class="col" style="width:390px;flex:none">${card(t('Что видно в кадре'), lines.length ? lines.map(l => `<div class="row" style="align-items:flex-start"><span class="dot" style="background:${l[0]};margin-top:6px"></span><div><b style="font-weight:500">${l[1]}</b><div class="note">${l[2]}</div></div></div>`).join('') : `<div class="row"><span class="dot" style="background:var(--ok)"></span><span>${t('Все части тела видны')}</span></div>`, '', 10)}
  ${info.length ? card(t('Заметки'), info.map(x => `<div class="row" style="align-items:flex-start"><span style="width:14px;color:var(--acc)">${ic('info')}</span><span class="note" style="color:var(--txt)">${esc(x)}</span></div>`).join(''), '', 8) : ''}
  ${btn(t('Новая работа'), 'newjob', { i: 'plus', big: 1, block: 1 })}</div></div>`;
}
const C_ERR = 'var(--err)', C_WARN = 'var(--warn)';

function vBuildDone() {
  const items = S.buildDone;
  return head(t('Сборка персонажа'), t('√ Собрано разделов: {n}', { n: items.length }), 'Новая работа') + card(t('Файлы'), items.map(i => `<div class="item"><span style="color:var(--acc);width:20px">${ic('file')}</span><div class="f1"><div class="nm">${esc(base(i.files[0]))}</div></div>${btn(t('Смотреть в 3D'), 'view3d', { i: 'cube', attrs: `data-v="${esc(i.files[0])}"` })}</div>`).join('')) + `<div class="row">${btn(t('Назад'), 'go', { attrs: 'data-v="build"' })}<span class="sp"></span>${S.saved ? `<span style="color:var(--ok)">√ ${esc(S.saved)}</span>` : btn(t('Куда сохранить персонажа'), 'buildsave', { p: 1, i: 'dl', big: 1 })}</div>`;
}

function vSettings() {
  const m = S.models, ok = m ? m.items.filter(i => i.ok).length : 0, nv = S.eng.nv;
  return head(t('Настройки'), t('Язык, облако NVIDIA и служебные действия')) + `<div class="grid"><div class="col" style="gap:16px">${card(t('Язык'), `<div class="seg">${[['ru', 'Русский'], ['en', 'English'], ['zh', '中文']].map(l => `<div data-a="lang" data-v="${l[0]}" class="${S.lang === l[0] ? 'on' : ''}">${l[1]}</div>`).join('')}</div>`)}
  ${card(t('Нейросети и кэш'), `${btn(t('Проверить и докачать модели'), 'models', { i: 'refresh', block: 1 })}<div class="row"><span class="f1"><b style="font-weight:500">${t('Кэш поз')}</b><div class="note">${t('повторный запуск станет дольше')}</div></span>${btn(t('Очистить'), 'clearcache', { d: 1, i: 'trash' })}</div>`, m ? chip(t('{a} из {b} на месте', { a: ok, b: m.items.length }), ok === m.items.length ? 'ok' : 'warn') : '')}
  ${gemxCard()}</div>
  <div class="col" style="gap:16px">${card(t('Облако NVIDIA'), `${trow('nv', 'Глубина и ход из облака', 'Улучшает ход вперёд-назад. Без ключа или при ошибке работает офлайн', !!(S.cfg.nv_on && nv.key))}
  <div class="lab">${t('Ключ NVIDIA API')} ${nv.key ? chip(t('задан'), 'ok') : chip(t('не задан'))}</div><input type="password" id="nvkey" placeholder="${nv.key ? '●●●●●●●●●●●●' : ''}"><div class="lab">${t('ID функции')} ${nv.func ? chip(t('задан')) : ''}</div><input type="text" id="nvfunc" value="${esc(S.cfg.nv_func || '')}">
  <div class="row">${btn(t('Сохранить ключ'), 'savekey', { i: 'key' })}${btn(t('Удалить ключ'), 'delkey', { d: 1 })}</div>
  <div class="banner warn">${ic('alert')}<div class="note" style="color:#E8D9A0">${t('Облако NVIDIA (3D Body Pose) улучшает ход вперёд-назад. Нужен свой ключ с build.nvidia.com и ffmpeg; видео при этом уходит на сервер NVIDIA. Без ключа или при ошибке работает офлайн.')}</div></div>${btn(t('Видео: как получить и вставить ключ'), 'tutorial', { i: 'play', block: 1 })}`)}
  ${card(t('О программе'), `<div class="kv"><span>${t('Версия')}</span><b>${S.eng.version}</b></div>${btn(t('Наш Телеграм-канал'), 'tg', { i: 'send', block: 1 })}`)}</div></div>`;
}

function gemxCard() {
  const g = S.gemx;
  if (!g) return card(t('GEM-X: точная поза (необязательно)'), `<div class="note">${t('Проверяю компьютер…')}</div>`);
  const run = g.state === 'run', fast = g.cuda, okp = g.python, okd = g.free >= g.need;
  const stepName = { code: 'Скачиваю код', env: 'Ставлю PyTorch и библиотеки (несколько минут)', weights: 'Скачиваю веса нейросети', yolox: 'Скачиваю детектор человека', soma: 'Скачиваю модель тела' }[g.step] || 'Подготовка';
  const chipv = run ? chip(t('Скачиваю {p} %', { p: g.pct }), 'acc') : g.installed ? chip(t('Установлен'), 'ok') : g.error ? chip(t('Ошибка'), 'err') : chip(t('Не установлен'));
  const li = (ok, txt) => `<div style="display:flex;gap:8px;align-items:flex-start"><span style="color:var(--${ok ? 'ok' : 'warn'});flex:none">${ic(ok ? 'check' : 'alert').replace('<svg', '<svg width="14" height="14"')}</span><span class="note f1" style="color:var(--txt)">${txt}</span></div>`;
  const body = `<div class="note">${t('Нейросеть NVIDIA для позы тела из видео. Работает на вашем компьютере, ключ не нужен.')}</div>
  <div class="lab">${t('Требования')}</div>
  <div class="note" style="line-height:1.7">${t('Windows 10/11 (64 бит) и Python 3.10–3.14 в системе')}<br>${t('Свободного места: {n} ГБ (скачивается около 8 ГБ)', { n: g.need })}<br>${t('Оперативной памяти: от 16 ГБ')}<br>${t('Видеокарта NVIDIA от 8 ГБ памяти: быстро. Иначе считает на процессоре: около 4 минут на секунду видео')}</div>
  <div class="lab">${t('Ваш компьютер')}</div>
  ${li(okp, okp ? t('Python найден') : t('Python 3.10–3.14 не найден: установите его с python.org'))}
  ${li(okd, t('Свободно {a} ГБ, нужно {b} ГБ', { a: g.free, b: g.need }))}
  ${li(fast, g.gpu ? t('Видеокарта: {n}, {m} МБ памяти', { n: g.gpu, m: g.vram }) + (fast ? '' : ' · ' + t('будет медленно, на процессоре')) : t('Видеокарта NVIDIA не найдена: будет медленно, на процессоре'))}
  ${run ? `<div class="bar ${g.step === 'env' ? 'ind' : ''}"><i style="width:${g.pct}%"></i></div><div class="note">${t(stepName)}</div>` : ''}
  ${g.error && !run ? `<div class="banner warn">${ic('alert')}<div class="note" style="color:#E8D9A0">${esc(g.error)}</div></div>` : ''}
  <div class="banner warn">${ic('alert')}<div class="note" style="color:#E8D9A0">${t('Включается в «Новая работа» → «Продвинутые настройки» → «Нейросеть позы». Видео до 60 с, один человек.')}</div></div>
  <div class="row">${run ? btn(t('Остановить'), 'gemxstop', { d: 1 }) : g.installed ? btn(t('Открыть папку'), 'gemxdir', { i: 'folder' }) + btn(t('Удалить'), 'gemxrm', { d: 1, i: 'trash' }) : btn(t('Скачать'), 'gemxget', { p: 1, i: 'dl', dis: !okp || !okd })}</div>`;
  return card(t('GEM-X: точная поза (необязательно)'), body, chipv);
}

async function refreshGemx() {
  try {
    S.gemx = await api('/api/gemx');
    if (S.view === 'settings') render();
    if (S.gemx.state === 'run' && S.view === 'settings') setTimeout(refreshGemx, 1200);
  } catch (e) { }
}

function vModels() {
  const m = S.models || { items: [], failed: [], running: true }, tot = m.items.reduce((a, i) => a + i.mb, 0) || 1;
  const got = m.items.reduce((a, i) => a + (i.ok ? i.mb : i.state === 'download' ? i.mb * i.pct / 100 : 0), 0), fail = m.failed.length && !m.running;
  const st = i => i.ok ? [t('На месте'), 'ok', 'check'] : i.state === 'fail' ? [t('Не скачалось'), 'err', 'alert'] : i.state === 'download' ? [t('Скачиваю {p} %', { p: i.pct }), 'acc', 'dl'] : [t('Ожидает'), '', 'clock'];
  return `<div class="center"><div style="width:56px;height:56px;border-radius:14px;background:var(--acc);color:#0B1A06;font:700 28px Inter,sans-serif;display:grid;place-items:center">G</div><h1>Glo.Skel</h1><div class="sub">${fail ? t('Не все нейросети удалось скачать') : t('Проверяю нейросети. Скачивается один раз, потом всё работает без интернета')}</div>
  <div class="card models"><div class="row"><b>${fail ? t('Нужен интернет') : t('Общий прогресс')}</b><span class="sp"></span><span class="note">${t('Скачано {a} из {b} МБ', { a: Math.round(got), b: tot })}</span></div><div class="bar"><i style="width:${100 * got / tot}%;${fail ? 'background:var(--err)' : ''}"></i></div>
  ${m.items.map(i => { const s = st(i); return `<div class="mrow ${i.state === 'download' ? 'run' : ''}"><div class="f1"><div style="font-weight:500">${esc(i.name)}</div></div><span class="note">${i.mb} ${t('МБ')}</span><span class="st chip ${s[1]}">${ic(s[2]).replace('<svg', '<svg width="13" height="13"')}${s[0]}</span></div>`; }).join('')}
  <div class="row"><span class="note f1">${fail ? t('Без этих моделей часть функций не заработает.') : t('Можно закрыть окно: докачка продолжится при следующем запуске')}</span>${fail ? btn(t('Продолжить без них'), 'skipmodels') + btn(t('Повторить'), 'models', { p: 1, i: 'refresh' }) : ''}</div></div></div>`;
}

function vLang() {
  return `<div class="center"><div style="width:56px;height:56px;border-radius:14px;background:var(--acc);color:#0B1A06;font:700 28px Inter,sans-serif;display:grid;place-items:center">G</div><h1>Language / Язык / 语言</h1><div class="sub">Не удалось определить язык точно / Could not detect the language / 无法确定语言</div>
  <div class="card" style="width:420px;gap:8px">${[['ru', 'Русский', 'Russian'], ['en', 'English', 'Английский'], ['zh', '中文', 'Chinese']].map(l => `<div class="opt ${S.lang === l[0] ? 'on' : ''}" data-a="lang" data-v="${l[0]}"><span class="rd"></span><b>${l[1]}</b><span class="sp"></span><span class="note">${l[2]}</span></div>`).join('')}${btn('OK', 'langok', { p: 1, i: 'right', big: 1, block: 1 })}</div></div>`;
}

function vViewer() {
  const v = S.viewer, b = v && v.bvh;
  const tg = (k, n) => `<div class="tr"><div class="t"><b>${t(n)}</b></div>${tog('v_' + k, v ? v[k] : true)}</div>`;
  return `<div class="tool">${btn(t('Открыть'), 'vopen', { i: 'folder' })}<b>${S.vfile ? esc(base(S.vfile)) : ''}</b><span class="chip acc" title="${esc(t('Просмотр в разработке: возможны недочёты'))}">${t('БЕТА')}</span><span class="sp"></span>${seg('vmode', [t('Скелет'), t('Кости'), t('Манекен')], v ? v.mode : 0)}${btn(t('Сбросить вид'), 'vreset', { i: 'refresh' })}${btn(t('Снимок'), 'vshot', { i: 'camera' })}</div>
  <div style="display:flex;flex:1;min-height:0"><div class="vp"><canvas id="cv"></canvas>${b ? '' : `<div class="center" style="position:absolute;inset:0;color:var(--mut)">${t('Откройте .bvh')}</div>`}<div class="hint">${t('ЛКМ вращать · ПКМ сдвиг · колесо масштаб')}</div></div>
  <div class="rp"><h4>${t('ФАЙЛ')}</h4>${b ? [['Кадров', b.data.length], ['Частота', Math.round(b.fps) + ' fps'], ['Длина', (b.data.length / b.fps).toFixed(1) + ' ' + t('с')], ['Костей', b.joints.length]].map(r => `<div class="kv"><span>${t(r[0])}</span><b style="font-weight:500">${r[1]}</b></div>`).join('') : ''}
  <h4>${t('ПОКАЗЫВАТЬ')}</h4>${tg('grid', 'Сетка пола')}${tg('axes', 'Оси координат')}${tg('names', 'Названия костей')}<h4>${t('КАМЕРА')}</h4>${seg('vcam', [t('Перспектива'), t('Ортогональная')], v && v.ortho ? 1 : 0)}</div></div>
  <div class="tl"><div class="pl" data-a="vplay">${ic(v && v.playing ? 'stop' : 'play')}</div><b id="vfr" style="width:80px;font-weight:500">${b ? Math.floor(v.frame) + ' / ' + b.data.length : ''}</b><input type="range" id="vsl" min="0" max="${b ? b.data.length - 1 : 0}" value="${v ? Math.floor(v.frame) : 0}" style="flex:1">${seg('vspeed', ['0.5×', '1×', '2×'], v ? [0.5, 1, 2].indexOf(v.speed) : 1)}<div class="btn ${v && v.loop ? 'p' : ''}" data-a="vloop" style="padding:8px">${ic('repeat')}</div></div>`;
}

function render() {
  const el = document.getElementById('app');
  if (S.view === 'viewer') { /* keep canvas state */ }
  const views = { new: vNew, parts: vParts, prop: vProp, build: vBuild, people: vPeople, anim: vAnim, batch: vBatch, run: vRun, result: vResult, settings: vSettings, viewer: vViewer };
  if (S.view === 'models') { el.innerHTML = shell(vModels()).replace(/<div class="body">[\s\S]*<div class="status/, `<div class="body"><div class="main">${vModels()}</div></div><div class="status`); return; }
  if (S.view === 'lang') { el.innerHTML = `<div class="title"><div class="logo">G</div><b>Glo.Skel</b></div><div class="body"><div class="main">${vLang()}</div></div>`; return; }
  if (S.view === 'boot') { el.innerHTML = ''; return; }
  const view = S.view === 'buildDone' ? vBuildDone : views[S.view];
  const keep = S.view === 'viewer' && S.viewer;
  if (keep) S.viewer.stop();
  let html = view(), fx = false;
  const fi = html.indexOf('<div class="row foot"');
  if (fi > 0) { html = '<div class="sc">' + html.slice(0, fi) + '</div>' + html.slice(fi); fx = true; }
  const sel = '.main,.sc,.rp', old = [...el.querySelectorAll(sel)].map(n => n.scrollTop), same = render.last === S.view;
  render.last = S.view;
  el.innerHTML = shell(html, S.view === 'viewer', fx);
  if (same) el.querySelectorAll(sel).forEach((n, i) => { if (old[i]) n.scrollTop = old[i]; });
  if (!same) { el.classList.remove('enter'); void el.offsetWidth; el.classList.add('enter'); clearTimeout(render.t); render.t = setTimeout(() => el.classList.remove('enter'), 900); } else el.classList.remove('enter');
  if (S.view === 'viewer') mountViewer();
  const lg = $('#log'); if (lg) lg.scrollTop = lg.scrollHeight;
}

function mountViewer() {
  const cv = $('#cv');
  if (!S.viewer || !S.viewer.bvh) { S.viewer = null; return; }
  const old = S.viewer, v = Viewer.create(cv, old.bvh);
  ['yaw', 'pitch', 'zoom', 'frame', 'playing', 'speed', 'loop', 'ortho', 'grid', 'axes', 'names', 'mode', 'panx', 'pany'].forEach(k => (v[k] = old[k]));
  v.on = () => { const f = $('#vfr'); if (f) f.textContent = Math.floor(v.frame) + ' / ' + v.bvh.data.length; const s = $('#vsl'); if (s) s.value = Math.floor(v.frame); };
  S.viewer = v;
  const s = $('#vsl'); s.oninput = () => { v.frame = +s.value; v.playing = false; v.on(); };
}

async function openViewer(path) {
  try {
    const text = await gs.readText(path);
    const bvh = Viewer.parse(text);
    if (S.viewer) S.viewer.stop();
    S.viewer = { bvh, yaw: 0.6, pitch: 0.25, zoom: 1, frame: 0, playing: true, speed: 1, loop: true, ortho: false, grid: true, axes: true, names: false, mode: 0, panx: 0, pany: 0, stop() { } };
    S.vfile = path; S.view = 'viewer'; render();
  } catch (e) { say(t('Ошибка') + ': ' + e.message, 'err'); render(); }
}

async function chooseVideo(path) {
  say(t('Выбрано: {p}', { p: path }));
  try { S.vid = await api('/api/video-info', { path }); } catch (e) { S.vid = { path, name: base(path) }; }
  if (S.vid.photo && (S.who === 3 || S.who === 4)) S.who = 0;
  S.people = null; render();
}

function params() {
  const k = kind(), valid = S.eng.parts[k].map(p => p[0]);
  let prop = null;
  if (S.prop.type) prop = { type: S.eng.props[S.prop.type] ? S.prop.type : 'file', hand: S.prop.hand, size: S.prop.size, axis: S.prop.axis, frm: S.prop.frm, to: S.prop.to, file: S.prop.file };
  return { who: S.who, move: S.move, bob: S.bob, loop: S.loop, foot: S.foot, sigma: S.sigma, fps: S.fps, start: S.start, end: S.end, hands: S.hands, person: S.person, hq: S.hq, pmodel: S.pmodel,
    fmt: S.fmt, anims: S.anims, anim_k: S.anim_k, parts: S.parts[k].filter(x => valid.includes(x)), split: S.split, prop };
}

async function startJob(files) {
  if (!files.length && !who5()) { say(t('Положите видео в папку программы.'), 'err'); return; }
  if (S.end && S.end <= S.start && !who5()) { say(t('Конец должен быть больше начала.'), 'err'); render(); return; }
  S.saved = null; S.result = null; S.mode = 'job'; S.lastFiles = files;
  const r = await api('/api/run', Object.assign(params(), { files }));
  if (!r.ok) { say(t('Уже идёт обработка'), 'err'); return; }
  S.job = { state: 'running', log: [], elapsed: 0 }; S.view = 'run'; say(t('Работаю: {name} (на новом видео - минуты, потом мгновенно)', { name: files.length ? base(files[0]) : '' })); render(); poll();
}

let polling = false;
async function poll() {
  if (polling) return; polling = true;
  while (S.view === 'run' || (S.job && S.job.state === 'running')) {
    try { S.job = await api('/api/job'); } catch (e) { break; }
    if (S.view === 'run') { render(); }
    if (S.job.state !== 'running') break;
    await new Promise(r => setTimeout(r, 600));
  }
  polling = false;
  const j = S.job;
  if (!j) return;
  if (j.state === 'done') {
    if (S.mode === 'people') { S.peopleBusy = false; S.people = j.result; S.view = 'people'; say(t('Людей в кадре: {n}. Номера слева направо, зелёный: кого ведём.', { n: j.result.count }), 'ok'); }
    else if (S.mode === 'build') { S.buildDone = j.result.items; S.saved = null; S.view = 'buildDone'; say(t('√ Собрано разделов: {n}', { n: j.result.items.length }), 'ok'); }
    else { S.result = j.result; S.view = 'result'; say(t('√ Готово ({n} шт.)', { n: j.result.items.length }), 'ok'); }
    render();
  } else if (j.state === 'cancelled') { S.peopleBusy = false; S.view = S.mode === 'people' ? 'people' : 'new'; say(t('Отменено')); render(); }
  else if (j.state === 'error') { S.peopleBusy = false; if (S.mode === 'people') { S.view = 'people'; say(t('Ошибка') + ': ' + j.error, 'err'); } else { S.view = 'run'; say(t('Ошибка') + ': ' + j.error, 'err'); } render(); }
}

async function loadState() {
  S.eng = await api('/api/state'); S.cfg = S.eng.cfg;
}

async function checkModels() {
  S.models = await api('/api/models');
  if (S.models.items.every(i => i.ok)) return true;
  S.view = 'models'; render();
  await api('/api/models/ensure');
  while (true) {
    S.models = await api('/api/models'); if (S.view === 'models') render();
    if (!S.models.running) break;
    await new Promise(r => setTimeout(r, 500));
  }
  if (!S.models.failed.length) { await new Promise(r => setTimeout(r, 400)); return true; }
  return new Promise(res => { S.modelsDone = res; });
}

async function refreshPacks() {
  try {
    const was = S.packs && S.packs.some(p => p.state === 'download');
    S.packs = (await api('/api/packs')).packs;
    const dl = S.packs.some(p => p.state === 'download');
    if (was && !dl) { const keep = S.cfg; await loadState(); S.cfg = keep; }
    if (S.view === 'anim') render();
    if (dl) setTimeout(refreshPacks, 700); else if (S.packs.some(p => p.checking) && S.view === 'anim') setTimeout(refreshPacks, 1500);
  } catch (e) { }
}

const ACT = {
  noop() { }, win(el) { gs.win(el.dataset.v); },
  go(el) { const v = el.dataset.v; if (v === 'new') refreshGemx(); if (v === 'anim') refreshPacks(); if (v === 'settings') refreshGemx(); if (v === 'batch' && !S.batch.length) { } if (v === 'people') { } S.view = v; if (v === 'viewer' && !S.viewer && S.vfile) { } render(); },
  lang(el) { S.lang = el.dataset.v; S.cfg.lang = S.lang; api('/api/settings', { lang: S.lang }); render(); },
  langok() { S.view = 'new'; render(); },
  set(el) {
    const k = el.dataset.k, v = +el.dataset.v;
    if (k === 'pmodel' && v === 1 && !(S.gemx && S.gemx.installed)) { say(t('Сначала скачайте GEM-X в Настройках'), 'err'); return; }
    if (k === 'pmodel') S.pmodel = v; else if (k === 'fps') S.fps = FPS[v]; else if (k === 'hq') S.hq = !!v; else if (k === 'split') S.split = !!v; else if (k === 'fmt') S.fmt = v; else if (k === 'hands') S.hands = v;
    else if (k === 'phand') S.prop.hand = v ? 'L' : 'R'; else if (k === 'paxis') S.prop.axis = AXES[v][0];
    else if (S.viewer && k === 'vmode') S.viewer.mode = v; else if (S.viewer && k === 'vcam') S.viewer.ortho = !!v; else if (S.viewer && k === 'vspeed') S.viewer.speed = [0.5, 1, 2][v];
    save(); render();
  },
  tog(el) {
    const k = el.dataset.k;
    if (k === 'bobOff') S.bob = !S.bob; else if (k === 'loop') S.loop = !S.loop; else if (k === 'foot') S.foot = !S.foot;
    else if (k === 'nv') { if (!S.cfg.nv_on && !S.eng.nv.key) { say(t('Сначала введите ключ.'), 'err'); S.view = 'settings'; } else { S.cfg.nv_on = !S.cfg.nv_on; api('/api/settings', { nv_on: S.cfg.nv_on }); } }
    else if (k.startsWith('v_') && S.viewer) S.viewer[k.slice(2)] = !S.viewer[k.slice(2)];
    save(); render();
  },
  adv() { S.advOpen = !S.advOpen; render(); },
  who(el) { S.who = +el.dataset.v; save(); render(); },
  pick: async () => {
    const f = await gs.openFile({ title: t('Выберите видео'), properties: ['openFile'], filters: [{ name: t('Видео и фото'), extensions: ['mp4', 'mov', 'avi', 'mkv', 'webm', 'm4v', 'jpg', 'jpeg', 'png', 'webp', 'bmp'] }, { name: t('Все файлы'), extensions: ['*'] }] });
    if (f) chooseVideo(f[0]);
  },
  choose(el) { chooseVideo(S.eng.videos[+el.dataset.v].path); },
  part(el) { const k = kind(), key = el.dataset.v, ks = S.parts[k]; if ((key === 'hair' && S.who !== 2) || ((key === 'handL' || key === 'handR') && S.who !== 1 && S.who !== 2)) { say(t('Эта часть есть только у «Человек: улучшенный» (пальцы) или «+ кости волос».'), 'err'); render(); return; } const i = ks.indexOf(key); i < 0 ? ks.push(key) : ks.splice(i, 1); save(); render(); },
  partall() { const k = kind(); S.parts[k] = S.eng.parts[k].map(p => p[0]).filter(x => !(x === 'hair' && S.who !== 2) && !((x === 'handL' || x === 'handR') && S.who !== 1 && S.who !== 2)); save(); render(); },
  partnone() { S.parts[kind()] = []; S.split = false; save(); render(); },
  proptype: async el => {
    const v = el.dataset.v, p = S.prop;
    if (v === 'file') {
      const f = await gs.openFile({ title: t('Предмет: 3D-модель или файл параметров'), properties: ['openFile'], filters: [{ name: t('Предмет'), extensions: ['json'].concat(S.eng.propExt.map(e => e.slice(1))) }, { name: t('Все файлы'), extensions: ['*'] }] });
      if (!f) return;
      try { p.file = await api('/api/prop-load', { path: f[0], hand: p.hand }); p.type = 'file'; } catch (e) { say(t('Ошибка') + ': ' + e.message, 'err'); }
    } else if (!v) p.type = ''; else { p.type = v; const pr = S.eng.props[v]; p.size = pr[1].slice(); p.axis = pr[2]; }
    render();
  },
  propoff() { S.prop.type = ''; render(); },
  bpick: async el => { const f = await gs.openFile({ title: t('Выберите видео'), properties: ['openFile'], filters: [{ name: t('Видео и фото'), extensions: ['mp4', 'mov', 'avi', 'mkv', 'webm', 'jpg', 'png'] }] }); if (f) { S.build[el.dataset.v] = f[0]; render(); } },
  bclear(el) { S.build[el.dataset.v] = null; render(); },
  dobuild: async () => {
    if (!Object.values(S.build).some(Boolean)) { say(t('Выберите видео хотя бы для одного раздела.'), 'err'); render(); return; }
    S.mode = 'build'; await api('/api/build', Object.assign(params(), { sections: S.build }));
    S.job = { state: 'running', log: [], elapsed: 0 }; S.view = 'run'; render(); poll();
  },
  buildsave: async () => {
    const d = await gs.openFile({ title: t('Куда сохранить персонажа'), properties: ['openDirectory', 'createDirectory'] }); if (!d) return;
    try { const r = await api('/api/build-save', { dest: d[0], items: S.buildDone }); S.saved = r.path; say(t('√ Сохранено:') + ' ' + r.path, 'ok'); } catch (e) { say(t('Не удалось сохранить: {e}', { e: e.message }), 'err'); }
    render();
  },
  people: async () => {
    if (!S.vid) { say(t('Положите видео в папку программы.'), 'err'); render(); return; }
    S.mode = 'people'; S.peopleBusy = true; S.view = 'people'; render();
    await api('/api/people', { file: S.vid.path, person: S.person }); S.job = { state: 'running', log: [], elapsed: 0 }; poll();
  },
  person(el) { S.person = +el.dataset.v; save(); render(); },
  anim(el) { const i = S.anims.indexOf(el.dataset.v); i < 0 ? S.anims.push(el.dataset.v) : S.anims.splice(i, 1); save(); render(); },
  packget: async el => { await api('/api/packs/install', { id: el.dataset.v }); refreshPacks(); },
  packrm: async el => { await api('/api/packs/remove', { id: el.dataset.v }); S.anims = S.anims.filter(i => !i.startsWith('file:' + el.dataset.v + '/')); await loadState(); save(); refreshPacks(); },
  animoff() { S.anims = []; save(); render(); },
  gemxget: async () => { await api('/api/gemx/install', {}); refreshGemx(); },
  gemxstop: async () => { await api('/api/gemx/stop', {}); setTimeout(refreshGemx, 1500); },
  gemxrm: async () => { await api('/api/gemx/remove', {}); refreshGemx(); },
  gemxdir() { gs.openPath(S.gemx.dir); },
  animfolder: async () => { const r = await api('/api/anim-folder'); gs.openPath(r.path); },
  animtpl: async () => { const r = await api('/api/anim-template'); S.eng = Object.assign(S.eng, await api('/api/state')); say(t('Создан шаблон: {p}', { p: r.path }), 'ok'); render(); },
  run() { startJob(who5() ? [] : [S.vid.path]); },
  runbatch() { startJob(S.batch.filter(b => b.on).map(b => b.path)); },
  rerun() { startJob(S.lastFiles || []); },
  cancel: async () => { await api('/api/cancel'); },
  copylog() { navigator.clipboard.writeText(((S.job && S.job.log) || []).map(l => l[1]).join('\n')); say(t('Скопировано')); },
  bfiles: async () => { const f = await gs.openFile({ title: t('Выберите видео'), properties: ['openFile', 'multiSelections'], filters: [{ name: t('Видео и фото'), extensions: ['mp4', 'mov', 'avi', 'mkv', 'webm', 'm4v', 'jpg', 'jpeg', 'png', 'webp', 'bmp'] }] }); if (f) { f.forEach(p => { if (!S.batch.some(b => b.path === p)) S.batch.push({ path: p, on: true }); }); render(); } },
  ball() { S.eng.videos.forEach(v => { if (!S.batch.some(b => b.path === v.path)) S.batch.push({ path: v.path, on: true }); }); render(); },
  bclearall() { S.batch = []; render(); },
  btog(el) { const b = S.batch[+el.dataset.v]; b.on = !b.on; render(); },
  brm(el) { S.batch.splice(+el.dataset.v, 1); render(); },
  savefiles: async () => {
    const files = S.result.items.flatMap(i => i.files);
    let dest;
    if (files.length === 1) dest = await gs.saveFile({ title: t('Куда сохранить анимацию'), defaultPath: files[0], filters: [{ name: /\.bvh$/i.test(files[0]) ? 'BVH (Blender)' : 'GLB / glTF', extensions: [files[0].split('.').pop()] }] });
    else { const d = await gs.openFile({ title: t('Куда сохранить анимации'), properties: ['openDirectory', 'createDirectory'] }); dest = d && d[0]; }
    if (!dest) return;
    try { const r = await api('/api/save', { files, dest }); S.saved = r.saved; S.result.items = [{ files: r.saved, frames: S.result.items[S.result.items.length - 1].frames, fps: S.result.items[S.result.items.length - 1].fps }]; say(t('√ Сохранено:') + ' ' + r.saved[0], 'ok'); }
    catch (e) { say(t('Не удалось сохранить: {e}', { e: e.message }), 'err'); }
    render();
  },
  showsaved() { gs.showItem(S.saved[0]); }, showres() { gs.showItem(S.result.items[0].files[0]); },
  newjob() { S.view = 'new'; S.vid = null; S.result = null; S.saved = null; say(''); render(); },
  view3d(el) { openViewer(el.dataset.v); },
  vopen: async () => { const f = await gs.openFile({ title: t('Открыть'), properties: ['openFile'], filters: [{ name: 'BVH', extensions: ['bvh'] }] }); if (f) openViewer(f[0]); },
  vplay() { if (S.viewer) { S.viewer.playing = !S.viewer.playing; render(); } },
  vloop() { if (S.viewer) { S.viewer.loop = !S.viewer.loop; render(); } },
  vreset() { if (S.viewer) S.viewer.reset && S.viewer.reset(); },
  vshot: async () => { if (!S.viewer) return; const d = await gs.saveFile({ defaultPath: 'snapshot.png', filters: [{ name: 'PNG', extensions: ['png'] }] }); if (d) { say(d); const a = document.createElement('a'); a.href = S.viewer.snapshot(); a.download = base(d); a.click(); } },
  models: async () => { S.models = await api('/api/models'); await api('/api/models/ensure'); const tick = async () => { S.models = await api('/api/models'); if (S.view === 'settings' || S.view === 'models') render(); if (S.models.running) setTimeout(tick, 600); else { if (S.view === 'models' && S.models.failed.length === 0 && S.modelsDone) { S.modelsDone(true); } else if (S.view === 'models') render(); } }; if (S.view === 'models') { S.modelsFail = true; } tick(); },
  skipmodels() { if (S.modelsDone) S.modelsDone(false); },
  clearcache: async () => { const r = await api('/api/clear-cache'); await loadState(); say(t('Удалено файлов кэша: {n}', { n: r.removed })); render(); },
  savekey: async () => { const k = $('#nvkey').value.trim(), f = $('#nvfunc').value.trim(); const b = { nv_func: f }; if (k) b.nv_key = k; await api('/api/settings', b); await loadState(); say(t('Сохранено в settings.json на этом компьютере.'), 'ok'); render(); },
  delkey: async () => { await api('/api/settings', { nv_key: '', nv_func: '', nv_on: false }); await loadState(); say(t('Сохранено в settings.json на этом компьютере.'), 'ok'); render(); },
  tutorial: async () => { const p = S.eng.appDir + '\\help\\nvidia_tutorial.mp4'; const r = await gs.openPath(p); say(r ? t('Видео-инструкция не найдена: help/nvidia_tutorial.mp4') : t('Открываю видео-инструкцию в плеере по умолчанию.'), r ? 'err' : 'ok'); },
  report(el) {
    const id = el.dataset.v, a = S.eng.animations.find(x => x.id === id); if (!a) return;
    const repo = { '01_locomotion': 'locomotion', '02_gestures': 'gestures', '03_action_dance': 'action-dance' }[a.pack]; if (!repo) return;
    const q = new URLSearchParams({ title: t('Проблема с анимацией: {n}', { n: L3(a.name) }), body: t('Анимация: {n}\nФайл: {f}\n\nЧто не так:\n', { n: L3(a.name), f: id }) });
    gs.openUrl('https://github.com/dbFirG/GloSkel-pack-' + repo + '/issues/new?' + q); say(t('Открываю страницу заявки на GitHub'), 'ok');
  },
  tg() { gs.openUrl(S.eng.support); say(t('Открываю наш ТГК: ') + S.eng.support, 'ok'); },
  openapp() { gs.openPath(S.eng.appDir); },
};

document.addEventListener('click', e => { const el = e.target.closest('[data-a]'); if (!el || el.classList.contains('dis')) return; const f = ACT[el.dataset.a]; if (f) f(el); });
document.addEventListener('change', e => {
  const c = e.target.dataset.c;
  if (c === 'who') { S.who = +e.target.value; } else if (c === 'move') S.move = +e.target.value; else if (c === 'person') S.person = +e.target.value; else return;
  save(); render();
});
document.addEventListener('input', e => {
  const i = e.target.dataset.i; if (!i) return; const v = +e.target.value;
  if (i === 'sigma') { S.sigma = v; const b = e.target.previousElementSibling; if (b) b.querySelector('b').textContent = v.toFixed(1); } else if (i === 'anim_k') { S.anim_k = v; e.target.previousElementSibling.querySelector('b').textContent = v.toFixed(2); }
  else if (i === 'start') S.start = Math.max(0, v || 0); else if (i === 'end') S.end = Math.max(0, v || 0);
  else if (i.startsWith('psize')) S.prop.size[+i.slice(5)] = Math.max(1, v || 1); else if (i === 'pfrm') S.prop.frm = Math.max(0, v || 0); else if (i === 'pto') S.prop.to = Math.max(0, v || 0);
  save();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && ['parts', 'prop', 'build', 'people'].includes(S.view)) { S.view = 'new'; render(); } });
window.addEventListener('dragover', e => { e.preventDefault(); if (S.view === 'new' && !S.hot) { S.hot = true; const d = $('.drop'); if (d) d.classList.add('hot'); } });
window.addEventListener('dragleave', e => { if (!e.relatedTarget) { S.hot = false; const d = $('.drop'); if (d) d.classList.remove('hot'); } });
window.addEventListener('drop', e => {
  e.preventDefault(); S.hot = false;
  const fs = [...e.dataTransfer.files].map(f => gs.pathOf(f)).filter(Boolean);
  if (!fs.length) return;
  if (S.view === 'batch') { fs.forEach(p => { if (!S.batch.some(b => b.path === p)) S.batch.push({ path: p, on: true }); }); render(); } else { S.view = 'new'; chooseVideo(fs[0]); }
});

(async () => {
  await loadState();
  load(S.cfg.last);
  if (!FPS.includes(S.fps)) S.fps = 0;
  const loc = await gs.locale(), lc = (loc || 'en').split('-'), lang = lc[0].toLowerCase(), cty = (lc[1] || '').toUpperCase();
  let sure = true;
  if (S.cfg.lang) S.lang = S.cfg.lang;
  else if (lang === 'zh') S.lang = 'zh';
  else if (['ru', 'be', 'uk', 'kk'].includes(lang) || ['RU', 'BY', 'UA', 'KZ'].includes(cty)) S.lang = 'ru';
  else if (CIS.includes(cty)) { S.lang = 'ru'; sure = false; } else S.lang = 'en';
  if (!S.cfg.lang && !sure) { S.view = 'lang'; render(); await new Promise(r => { ACT.langok = () => { S.cfg.lang = S.lang; api('/api/settings', { lang: S.lang }); r(); }; }); }
  const ok = await checkModels();
  S.view = 'new'; if (!ok) say(t('Не скачалось: {names}. Нужен интернет; без этих моделей часть функций не заработает.', { names: S.models.failed.join(', ') }), 'err');
  render();
})();

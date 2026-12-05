const Viewer = (() => {
  function parse(text) {
    const lines = text.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    const joints = [], stack = [];
    let i = 1;
    while (lines[i] !== 'MOTION') {
      const p = lines[i].split(/\s+/);
      if (p[0] === 'ROOT' || p[0] === 'JOINT') { joints.push({ name: p[1], parent: stack.length ? stack[stack.length - 1] : -1, off: [0, 0, 0], ch: [] }); stack.push(joints.length - 1); }
      else if (p[0] === 'End') stack.push(null);
      else if (p[0] === 'OFFSET' && stack[stack.length - 1] !== null) joints[stack[stack.length - 1]].off = p.slice(1, 4).map(Number);
      else if (p[0] === 'CHANNELS' && stack[stack.length - 1] !== null) joints[stack[stack.length - 1]].ch = p.slice(2);
      else if (p[0] === '}') stack.pop();
      i++;
    }
    const n = parseInt(lines[i + 1].split(/\s+/)[1]);
    const dt = parseFloat(lines[i + 2].split(/\s+/)[2]);
    const data = [];
    for (let k = 0; k < n; k++) data.push(lines[i + 3 + k].split(/\s+/).map(Number));
    return { joints, data, dt, fps: 1 / dt };
  }
  const mm = (a, b) => { const r = new Array(9); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) r[i * 3 + j] = a[i * 3] * b[j] + a[i * 3 + 1] * b[3 + j] + a[i * 3 + 2] * b[6 + j]; return r; };
  const rot = (ax, d) => { const a = d * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return ax === 'X' ? [1, 0, 0, 0, c, -s, 0, s, c] : ax === 'Y' ? [c, 0, s, 0, 1, 0, -s, 0, c] : [c, -s, 0, s, c, 0, 0, 0, 1]; };
  function pose(bvh, f) {
    const row = bvh.data[f], pos = [], R = [];
    let k = 0;
    bvh.joints.forEach((j, idx) => {
      let t = j.off.slice(), r = [1, 0, 0, 0, 1, 0, 0, 0, 1];
      j.ch.forEach(c => { const v = row[k++]; if (c.endsWith('position')) t['XYZ'.indexOf(c[0])] += v; else r = mm(r, rot(c[0], v)); });
      if (j.parent < 0) { pos[idx] = t; R[idx] = r; }
      else { const P = R[j.parent], pp = pos[j.parent]; pos[idx] = [pp[0] + P[0] * t[0] + P[1] * t[1] + P[2] * t[2], pp[1] + P[3] * t[0] + P[4] * t[1] + P[5] * t[2], pp[2] + P[6] * t[0] + P[7] * t[1] + P[8] * t[2]]; R[idx] = mm(P, r); }
    });
    return pos;
  }
  function create(canvas, bvh, opt) {
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    const s = { yaw: 0.6, pitch: 0.25, zoom: 1, frame: 0, playing: false, speed: 1, loop: true, ortho: false, grid: true, axes: true, names: false, mode: 0, panx: 0, pany: 0, sel: -1, on: null };
    const p0 = pose(bvh, 0);
    let lo = 1e9, hi = -1e9, cx = 0, cz = 0;
    p0.forEach(p => { lo = Math.min(lo, p[1]); hi = Math.max(hi, p[1]); cx += p[0] / p0.length; cz += p[2] / p0.length; });
    const unit = 1.8 / Math.max(1e-6, hi - lo), base = lo;
    let last = performance.now(), raf = 0, acc = 0;
    function proj(p, W, H) {
      let x = (p[0] - cx) * unit, y = (p[1] - base) * unit - 0.9, z = (p[2] - cz) * unit;
      const cy = Math.cos(s.yaw), sy = Math.sin(s.yaw), cp = Math.cos(s.pitch), sp = Math.sin(s.pitch);
      let x1 = x * cy - z * sy, z1 = x * sy + z * cy;
      let y1 = y * cp - z1 * sp, z2 = y * sp + z1 * cp;
      const sc = Math.min(W, H) * 0.42 * s.zoom, d = s.ortho ? 1 : 4 / (4 + z2 * 0.9);
      return [W / 2 + s.panx + x1 * sc * d, H * 0.52 + s.pany - y1 * sc * d, z2];
    }

    function draw() {
      const r = canvas.getBoundingClientRect(), dpr = devicePixelRatio || 1;
      if (canvas.width !== Math.round(r.width * dpr)) { canvas.width = Math.round(r.width * dpr); canvas.height = Math.round(r.height * dpr); }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const W = r.width, H = r.height;
      ctx.clearRect(0, 0, W, H);
      const line = (a, b, c, w) => { const A = proj(a, W, H), B = proj(b, W, H); ctx.strokeStyle = c; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.stroke(); };
      const g0 = [cx, base, cz];
      const gp = (x, z) => [cx + x / unit, base, cz + z / unit];
      if (s.grid) for (let i = -8; i <= 8; i++) { line(gp(i * .5, -4), gp(i * .5, 4), '#232B3D', 1); line(gp(-4, i * .5), gp(4, i * .5), '#232B3D', 1); }
      if (s.axes) { line(g0, gp(1, 0), '#F87171', 2); line(g0, [cx, base + 1 / unit, cz], '#4ADE80', 2); line(g0, gp(0, 1), '#60A5FA', 2); }
      const P = pose(bvh, Math.max(0, Math.min(bvh.data.length - 1, Math.floor(s.frame))));
      if (s.mode === 2) {
        const k = Math.min(W, H) / 700 * s.zoom, pr = P.map(p => proj(p, W, H));
        const wOf = n => /finger|thumb|index|middle|ring|pinky|hand_|toe/i.test(n) ? 4 : /chest|spine|hips|pelvis|torso/i.test(n) ? 34 : /neck|head/i.test(n) ? 12 : /upleg|thigh|leg(?!roll)/i.test(n) ? 20 : 15;
        const bones = [];
        bvh.joints.forEach((j, i) => { if (j.parent >= 0) bones.push([i, j.parent, (pr[i][2] + pr[j.parent][2]) / 2]); });
        bones.sort((a, b) => b[2] - a[2]);
        ctx.lineCap = 'round';
        bones.forEach(([i, q]) => {
          const w = wOf(bvh.joints[q].name + ' ' + bvh.joints[i].name) * k, A = pr[q], B = pr[i];
          ctx.strokeStyle = '#25324A'; ctx.lineWidth = w + 3 * k; ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.stroke();
          ctx.strokeStyle = '#46618F'; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.stroke();
          ctx.strokeStyle = '#6D8CBF'; ctx.lineWidth = w * 0.35; ctx.beginPath(); ctx.moveTo(A[0] - w * 0.15, A[1] - w * 0.15); ctx.lineTo(B[0] - w * 0.15, B[1] - w * 0.15); ctx.stroke();
        });
        ctx.lineCap = 'butt';
        const hi = bvh.joints.findIndex(j => /head/i.test(j.name));
        if (hi > 0) {
          const A = pr[hi], B = pr[bvh.joints[hi].parent], dx = A[0] - B[0], dy = A[1] - B[1], r = Math.max(10 * k, Math.hypot(dx, dy) * 0.42);
          const cx2 = A[0] + dx * 0.35, cy2 = A[1] + dy * 0.35, g = ctx.createRadialGradient(cx2 - r * 0.3, cy2 - r * 0.3, r * 0.1, cx2, cy2, r);
          g.addColorStop(0, '#9DB8E4'); g.addColorStop(1, '#3E5784');
          ctx.fillStyle = g; ctx.strokeStyle = '#25324A'; ctx.lineWidth = 2 * k; ctx.beginPath(); ctx.arc(cx2, cy2, r, 0, 7); ctx.fill(); ctx.stroke();
        }
      } else bvh.joints.forEach((j, i) => {
        if (j.parent >= 0) line(P[j.parent], P[i], '#7DD3FC', s.mode === 1 ? 5 : 3);
      });
      bvh.joints.forEach((j, i) => {
        const A = proj(P[i], W, H);
        const big = /head/i.test(j.name);
        if (s.mode >= 2 && !s.names) return;
        ctx.fillStyle = i === s.sel ? '#FBBF24' : '#E8ECF4';
        ctx.beginPath(); ctx.arc(A[0], A[1], big ? 7 : s.mode === 1 ? 4.5 : 3, 0, 7); ctx.fill();
        if (s.names) { ctx.fillStyle = '#8E98AD'; ctx.font = '10px sans-serif'; ctx.fillText(j.name, A[0] + 6, A[1] - 4); }
      });
    }
    function tick(t) {
      const dt = Math.max(0, (t - last) / 1000); last = t;
      if (s.playing) {
        s.frame += dt * bvh.fps * s.speed;
        if (s.frame >= bvh.data.length) { if (s.loop) s.frame %= bvh.data.length; else { s.frame = bvh.data.length - 1; s.playing = false; } }
        if (s.on) s.on();
      }
      draw();
      raf = requestAnimationFrame(tick);
    }
    let drag = null;
    canvas.onmousedown = e => { drag = { x: e.clientX, y: e.clientY, b: e.button }; };
    window.addEventListener('mouseup', () => (drag = null));
    canvas.onmousemove = e => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY;
      if (drag.b === 0) { s.yaw += dx * 0.01; s.pitch = Math.max(-1.4, Math.min(1.4, s.pitch + dy * 0.01)); } else { s.panx += dx; s.pany += dy; }
    };
    canvas.oncontextmenu = e => e.preventDefault();
    canvas.onwheel = e => { s.zoom = Math.max(0.3, Math.min(4, s.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); };
    raf = requestAnimationFrame(tick);
    s.reset = () => { s.yaw = 0.6; s.pitch = 0.25; s.zoom = 1; s.panx = s.pany = 0; };
    s.stop = () => cancelAnimationFrame(raf);
    s.snapshot = () => { draw(); return canvas.toDataURL('image/png'); };
    s.bvh = bvh; s.draw = draw;
    return s;
  }
  return { parse, create };
})();

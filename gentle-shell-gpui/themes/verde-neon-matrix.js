// Matrix rain for the Verde Neon Matrix theme: neon columns of glyphs falling
// over the theme's background, a cyan column here and there and a magenta one
// rarely. ASCII cells, so the grid keeps its size on any window and the scene
// stays cheap: one hash per lit cell, tables rebuilt only when the grid or the
// frame changes. Every name is prefixed so nothing clashes with the kit.
const VN_SET = 'ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789ABCDEF<>/\\=+*';
const VN_GREEN = '#39FF14', VN_CYAN = '#00F0FF', VN_MAGENTA = '#FF00E5';
const VN_HEAD = '#D7FFE8', VN_LIT = '#B6FFA6', VN_MID = '#2A8A3A', VN_TAIL = '#1E4D35';

let vnCols = { cols: -1, rows: -1, items: null };
const vnColumnData = (cols, rows) => {
  if (vnCols.cols === cols && vnCols.rows === rows) return vnCols.items;
  const items = [];
  for (let x = 0; x < cols; x++) {
    const near = hash(x, 1) > 0.55;
    const k = hash(x, 6);
    items.push({
      // Rows per second: near columns fall faster and run longer trails.
      speed: (near ? 5.5 : 2.4) + hash(x, 2) * (near ? 4.5 : 2.2),
      phase: hash(x, 3) * 1000,
      trail: Math.max(4, Math.round(rows * ((near ? 0.34 : 0.19) + hash(x, 4) * (near ? 0.26 : 0.14)))),
      alpha: near ? 1 : 0.5,
      color: k < 0.9 ? VN_GREEN : (k < 0.985 ? VN_CYAN : VN_MAGENTA),
      glitch: hash(x, 7) > 0.9,
    });
  }
  vnCols = { cols, rows, items };
  return items;
};

let vnFrame = { t: -1, cols: -1, rows: -1, head: null, trail: null, color: null, alpha: null, glitch: null };
const vnFrameData = (cols, rows, t) => {
  if (vnFrame.t === t && vnFrame.cols === cols && vnFrame.rows === rows) return vnFrame;
  const items = vnColumnData(cols, rows);
  const head = [], trail = [], color = [], alpha = [], glitch = [];
  for (let x = 0; x < cols; x++) {
    const c = items[x];
    const cycle = rows + c.trail;
    // Head row of the drop this frame: it enters above the grid and leaves
    // below it, so columns never start or stop in lockstep.
    head.push((c.phase + t * c.speed) % cycle - c.trail);
    trail.push(c.trail);
    color.push(c.color);
    alpha.push(c.alpha);
    glitch.push(c.glitch);
  }
  vnFrame = { t, cols, rows, head, trail, color, alpha, glitch };
  return vnFrame;
};

SCENES['verde-neon-matrix'] = {
  cell(x, y, cols, rows, t) {
    const f = vnFrameData(cols, rows, t);
    const trail = f.trail[x];
    const d = f.head[x] - y;
    if (d < 0 || d >= trail) return;
    const k = 1 - d / trail;
    const a = Math.pow(k, 1.35) * f.alpha[x];
    if (a < 0.04) return;
    const tick = Math.floor(t * 4);
    const gl = f.glitch[x] ? (tick + d) % 7 : 0;
    const ch = VN_SET[Math.floor(hash(x + y * 3.1, y * 0.7 + tick * 0.13 + gl) * VN_SET.length)];
    const color = f.color[x];
    if (d < 1) return { fg: VN_HEAD, a: 0.65 + a * 0.35, ch };
    if (d < 3) return { fg: color === VN_GREEN ? VN_LIT : color, a, ch };
    if (d < 8) return { fg: color, a, ch };
    return { fg: k > 0.25 ? VN_MID : VN_TAIL, a, ch };
  },
};

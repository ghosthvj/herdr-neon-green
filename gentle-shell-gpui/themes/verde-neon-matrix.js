// Matrix rain for the Verde Neon Matrix theme, as a pixel scene.
//
// It draws the same glyphs, in the same order, every frame — one per slot of
// each column, faded with alpha 0 instead of dropped — so the app sees the
// frame following the last one and moves the glyphs between computed frames
// itself (smooth at 20 or 60 fps) while this script runs at its calm rate.
// A slot reaching the bottom leaves through a fade margin and comes back in
// from the top already invisible, so the jump never flies across the window.
const VN_SET = 'ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789ABCDEF<>/\\=+*';
const VN_GREEN = '#39FF14', VN_CYAN = '#00F0FF', VN_MAGENTA = '#FF00E5';
const VN_HEAD = '#D7FFE8', VN_LIT = '#B6FFA6', VN_MID = '#2A8A3A', VN_TAIL = '#1E4D35';

let vnLayout = { w: -1, h: -1, margin: 0, cols: null };
const vnLayoutFor = (W, H) => {
  if (vnLayout.w === W && vnLayout.h === H) return vnLayout;
  const count = Math.max(22, Math.min(70, Math.round(W / 24)));
  const step = W / count;
  const margin = Math.max(70, H * 0.16);
  const cols = [];
  for (let c = 0; c < count; c++) {
    const near = hash(c, 1) > 0.55;
    const k = hash(c, 6);
    const slots = near ? 22 + Math.floor(hash(c, 4) * 8) : 10 + Math.floor(hash(c, 4) * 5);
    const size = Math.max(12, Math.min(24, step * (near ? 0.78 : 0.62)));
    const line = size * 1.16;
    const color = k < 0.9 ? VN_GREEN : (k < 0.985 ? VN_CYAN : VN_MAGENTA);
    // Rows per second, in pixels: near columns fall faster and carry longer
    // trails; far ones are dim and slow.
    const speed = ((near ? 1.5 : 0.6) + hash(c, 2) * (near ? 1.4 : 0.65)) * line;
    const trail = [], tint = [];
    for (let s = 0; s < slots; s++) {
      trail.push(Math.pow(1 - s / slots, 1.35) * (near ? 1 : 0.55));
      tint.push(
        s === 0 ? VN_HEAD
          : s < 3 ? (color === VN_GREEN ? VN_LIT : color)
            : s < 9 ? color
              : s < slots * 0.75 ? VN_MID : VN_TAIL
      );
    }
    cols.push({
      x: step * (c + 0.5),
      size,
      line,
      slots,
      speed,
      phase: hash(c, 3) * 1000,
      // Glyph shimmer: calm, and each slot on its own phase so a column
      // never flips all its characters at once.
      rate: 0.35 + hash(c, 8) * 0.4,
      trail,
      tint,
    });
  }
  vnLayout = { w: W, h: H, margin, cols };
  return vnLayout;
};

SCENES['verde-neon-matrix'] = {
  draw(g, t) {
    const W = g.width, H = g.height;
    const L = vnLayoutFor(W, H), M = L.margin;
    const travel = H + 2 * M;
    const cols = L.cols;
    for (let c = 0; c < cols.length; c++) {
      const col = cols[c];
      for (let s = 0; s < col.slots; s++) {
        // Falling: the head (s = 0) is lowest, the tail trails above it.
        let y = (col.phase - s * col.line + t * col.speed) % travel;
        if (y < 0) y += travel;
        y -= M;
        // Both margins fade to 0, so the wrap at the top and the exit at the
        // bottom are invisible and the tween never drags a glyph across.
        let a = col.trail[s] * smoothstep(0, 1, (y + M) / M) * smoothstep(0, 1, (H + M - y) / M);
        if (a < 0.004) {
          // Still drawn (alpha 0) so the shape count and order never change.
          g.text(col.x, y, VN_SET[0], col.tint[s], 0, col.size, s === 0);
          continue;
        }
        const tick = Math.floor(t * col.rate + hash(c * 31 + s, 9) * 10);
        const ch = VN_SET[Math.floor(hash(c * 31 + s, tick, 7) * VN_SET.length)];
        g.text(col.x, y, ch, col.tint[s], a, col.size, s === 0);
      }
    }
  },
};

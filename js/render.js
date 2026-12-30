// nouPix · js/render.js
// Rendering: the GPU mixer that composites zones and layers, looks and fades between them, sampling the
// composition at every pixel of the fixtures, and the highlight and test patterns. Uses util, model, geometry, sources.

/* ---------- mixer: composites zones and layers on the GPU ---------- */
// Its own WebGL context, separate from the shaders'. Each zone's layers are blended at the zone's size,
// crossfaded if the zone is fading, then laid onto the output canvas at the zone's place with its opacity.
// That canvas is what the stage shows and what the pixels are sampled from.
const mixer = (() => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 16;
  let g = null;
  // WebGL2 where there is one (nearly everywhere), for reading the previews back without waiting; the shaders are
  // WebGL1's, which WebGL2 runs the same
  const opts = { preserveDrawingBuffer: true, alpha: false, antialias: false, depth: false };
  try { g = canvas.getContext('webgl2', opts) || canvas.getContext('webgl', opts); } catch (e) { g = null; }
  const gl2 = typeof WebGL2RenderingContext !== 'undefined' && g instanceof WebGL2RenderingContext;
  if (!g) return { ok: false, canvas };
  const VS = 'attribute vec2 p; varying vec2 uv; void main() { uv = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }';
  const BLEND = `precision mediump float; varying vec2 uv; uniform sampler2D base, top, topA; uniform vec2 scale; uniform float opacity; uniform int mode, useA;
vec3 blend(vec3 b, vec3 t) {
  if (mode == 1) return b + t;
  if (mode == 2) return 1.0 - (1.0 - b) * (1.0 - t);
  if (mode == 3) return b * t;
  if (mode == 4) return b - t;
  if (mode == 5) return max(b, t);
  if (mode == 6) return min(b, t);
  if (mode == 7) return abs(b - t);
  return t;
}
void main() {
  vec4 b = texture2D(base, uv * scale), t = texture2D(top, uv * scale);
  // an effect with see-through colours: how see-through each point is, drawn with its colours as their alpha
  float a = useA == 1 ? t.a * texture2D(topA, uv * scale).r : t.a;
  // its colour as before (over black: the zone's light, already multiplied by how see-through it is), and how
  // much of the zone is covered so far, for zones that show the ones below where they are see-through
  gl_FragColor = vec4(mix(b.rgb, clamp(blend(b.rgb, t.rgb), 0.0, 1.0), a * opacity), b.a + a * opacity * (1.0 - b.a));
}`;
  // keepA: the zone's coverage kept (its fades), everything scaled by k (laid over the zones below); else solid
  const MIX = 'precision mediump float; varying vec2 uv; uniform sampler2D a, b; uniform vec2 sa, sb; uniform float t, k; uniform int keepA;\nvoid main() { vec4 c = mix(texture2D(a, uv * sa), texture2D(b, uv * sb), t); gl_FragColor = keepA == 1 ? c * k : vec4(c.rgb, 1.0); }';
  // Sampling: every fixture pixel is one point of a small target that reads the output at the pixel's position,
  // so only the pixels come back from the GPU, not the whole area the fixtures cover
  const SAMPLE_VS = 'attribute vec4 p; uniform vec2 dsz; varying highp vec2 uv;\nvoid main() { uv = p.zw; gl_Position = vec4((p.xy + 0.5) / dsz * 2.0 - 1.0, 0.0, 1.0); gl_PointSize = 1.0; }';
  const SAMPLE_FS = 'precision highp float; varying highp vec2 uv; uniform sampler2D frame;\nvoid main() { gl_FragColor = texture2D(frame, uv); }';
  // the same from a zone's picture, laid over the zones below as MIX does; out of the picture (uv under 0) it is dark
  const LED_FS = 'precision highp float; varying highp vec2 uv; uniform sampler2D frame; uniform float k; uniform int keepA;\nvoid main() { vec4 c = uv.x < 0.0 ? vec4(0.0) : texture2D(frame, uv); gl_FragColor = keepA == 1 ? c * k : vec4(c.rgb, 1.0); }';
  const program = (vs, fs) => {
    const p = g.createProgram();
    for (const [type, code] of [[g.VERTEX_SHADER, vs], [g.FRAGMENT_SHADER, fs]]) { const s = g.createShader(type); g.shaderSource(s, code); g.compileShader(s); g.attachShader(p, s); }
    g.bindAttribLocation(p, 0, 'p');
    g.linkProgram(p);
    const u = {};
    for (const n of ['base', 'top', 'topA', 'useA', 'scale', 'opacity', 'mode', 'a', 'b', 'sa', 'sb', 't', 'k', 'keepA', 'dsz', 'frame']) u[n] = g.getUniformLocation(p, n);
    return { p, u, ok: !!g.getProgramParameter(p, g.LINK_STATUS) };
  };
  const texture = () => {
    const t = g.createTexture();
    g.bindTexture(g.TEXTURE_2D, t);
    for (const k of [g.TEXTURE_MIN_FILTER, g.TEXTURE_MAG_FILTER]) g.texParameteri(g.TEXTURE_2D, k, g.NEAREST);
    for (const k of [g.TEXTURE_WRAP_S, g.TEXTURE_WRAP_T]) g.texParameteri(g.TEXTURE_2D, k, g.CLAMP_TO_EDGE);
    return t;
  };
  const target = () => ({ tex: texture(), fb: g.createFramebuffer(), w: 0, h: 0 });
  const size = (t, w, h) => {
    if (t.w === w && t.h === h) return;
    t.w = w; t.h = h;
    g.bindTexture(g.TEXTURE_2D, t.tex);
    g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, w, h, 0, g.RGBA, g.UNSIGNED_BYTE, null);
    g.bindFramebuffer(g.FRAMEBUFFER, t.fb);
    g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, t.tex, 0);
  };
  // GPU resources. They are made again when the browser restores the context after losing it (a GPU reset).
  let blendP, mixP, quad, slots, cur, area, upload, uploadA, zones, TW, TH, CW, CH, smp, small, smallBuf;
  const reads = new Map();   // preview canvas -> its read under way: { buf, fence, w, h }
  // A zone's last picture drawn at w × hh into the small target, to be read back (a preview, a scene's picture)
  function drawSmall(Z, w, hh) {
    if (!small) small = target();
    size(small, w, hh);
    pass(small.fb, 0, 0, w, hh, mixP, u => { bindTex(0, Z.out.tex, u.a); bindTex(1, Z.out.tex, u.b); g.uniform2f(u.sa, 1, 1); g.uniform2f(u.sb, 1, 1); g.uniform1f(u.t, 1); g.uniform1i(u.keepA, 0); });
  }
  function init() {
    reads.clear();
    blendP = program(VS, BLEND); mixP = program(VS, MIX);
    quad = g.createBuffer();
    g.bindBuffer(g.ARRAY_BUFFER, quad);
    g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]), g.STATIC_DRAW);
    g.enableVertexAttribArray(0);
    g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
    g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, true); // textures upright in GL terms, like the canvas that is read back
    g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, g.NONE);
    slots = [0, 1, 2].map(() => [target(), target()]);      // ping-pong pairs: 0 = a zone's current look, 1 = what it fades from, 2 = one more look of that (fold)
    cur = [0, 0, 0]; area = [[1, 1], [1, 1], [1, 1]];       // area = the zone size accumulated in each slot
    upload = texture(); uploadA = texture();
    zones = new Map();                                      // zone id -> { out: its picture }
    TW = 1; TH = 1; CW = 0; CH = 0;
    small = null;                                           // a zone's picture made small, for a preview (thumb)
    // Exact sampling needs full float precision in fragment shaders; without it the area is read back instead.
    smp = null;
    const hp = g.getShaderPrecisionFormat(g.FRAGMENT_SHADER, g.HIGH_FLOAT);
    if (hp && hp.precision >= 23) {
      const prog = program(SAMPLE_VS, SAMPLE_FS), led = program(SAMPLE_VS, LED_FS), maxT = g.getParameter(g.MAX_TEXTURE_SIZE), maxV = g.getParameter(g.MAX_VIEWPORT_DIMS);
      if (prog.ok && led.ok) smp = { prog, led, buf: g.createBuffer(), frame: texture(), fw: 0, fh: 0, dst: target(), W: Math.min(1024, maxT, maxV[0]), maxRows: Math.min(maxT, maxV[1]), rows: 0, count: 0, n: -1, version: -1, out: null };
    }
  }
  init();
  canvas.addEventListener('webglcontextlost', e => e.preventDefault()); // so the browser restores it
  canvas.addEventListener('webglcontextrestored', init);
  const buf = (w, hh) => { if (!smallBuf || smallBuf.length !== w * hh * 4) smallBuf = new Uint8ClampedArray(w * hh * 4); return new Uint8Array(smallBuf.buffer); };
  // GL's rows go up from the bottom: the 2D canvas's go down
  const show = (c, raw, w, hh) => {
    const img = c.getContext('2d').createImageData(w, hh), row = w * 4;
    for (let y = 0; y < hh; y++) img.data.set(raw.subarray((hh - 1 - y) * row, (hh - y) * row), y * row);
    c.getContext('2d').putImageData(img, 0, 0);
  };
  const bindTex = (unit, t, loc) => { g.activeTexture(g.TEXTURE0 + unit); g.bindTexture(g.TEXTURE_2D, t); g.uniform1i(loc, unit); };
  const pass = (fb, x, y, w, h, prog, set) => { g.bindFramebuffer(g.FRAMEBUFFER, fb); g.viewport(x, y, w, h); g.useProgram(prog.p); set(prog.u); g.drawArrays(g.TRIANGLES, 0, 6); };
  // A zone laid over the ones below at its level: as a solid picture (black where its content is see-through), or, set to show
  // the zones below (z.through), as see-through as its content is
  const over = (z, opacity, draw) => {
    g.enable(g.BLEND); g.colorMask(true, true, true, false);
    if (z.through) g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA);
    else { g.blendColor(0, 0, 0, opacity); g.blendFunc(g.CONSTANT_ALPHA, g.ONE_MINUS_CONSTANT_ALPHA); }
    draw();
    g.disable(g.BLEND); g.colorMask(true, true, true, true);
  };
  // the small target of the LEDs' colours, made for n of them from their points; false when it would be too large
  const ledTarget = (S, n, version, order, pts, count) => {
    const rows = Math.max(1, Math.ceil(n / S.W)), size4 = S.W * rows * 4;
    if (rows > S.maxRows) return false;
    g.bindBuffer(g.ARRAY_BUFFER, S.buf); g.bufferData(g.ARRAY_BUFFER, pts, g.STATIC_DRAW); g.bindBuffer(g.ARRAY_BUFFER, quad);
    Object.assign(S, { count, rows, n, version, order, out: S.out && S.out.length === size4 ? S.out : new Uint8Array(size4) });
    size(S.dst, S.W, rows);
    return true;
  };
  const ledPoints = (S, prog, first, count) => {
    g.useProgram(prog.p);
    g.uniform1i(prog.u.frame, 0); g.uniform2f(prog.u.dsz, S.W, S.rows);
    g.bindBuffer(g.ARRAY_BUFFER, S.buf); g.vertexAttribPointer(0, 4, g.FLOAT, false, 0, 0);
    g.drawArrays(g.POINTS, first, count);
    g.bindBuffer(g.ARRAY_BUFFER, quad); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
  };
  const ledClear = S => { g.bindFramebuffer(g.FRAMEBUFFER, S.dst.fb); g.viewport(0, 0, S.W, S.rows); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT); };
  // With WebGL2 the colours are read into a buffer on the GPU, and picked up on the next frame: by then the GPU has
  // long finished that frame, so the page doesn't wait for this one. Waiting for this frame meant waiting for all
  // the GPU's work queued with it (the stage, the panels, the previews), and every move in the interface delayed
  // the output. The lights are a frame behind the picture (25 ms at 40 a second). Just after the layout changes the
  // colours are read at once, so they always belong to the fixtures as they are; but not at each step of a drag, or
  // on the way from one mapping to another, where the same pixels only move: that would wait for the GPU on every one. (No fences: Chrome updates them
  // only now and then for a canvas that isn't on screen.)
  const ledRead = S => {
    g.bindFramebuffer(g.FRAMEBUFFER, S.dst.fb);
    const layout = (drag || moving3() || gliding() ? 'drag|' + S.order : S.version) + '|' + S.n;
    if (!gl2) { g.readPixels(0, 0, S.W, S.rows, g.RGBA, g.UNSIGNED_BYTE, S.out); return S.out; }
    if (!S.pbo) S.pbo = g.createBuffer();
    g.bindBuffer(g.PIXEL_PACK_BUFFER, S.pbo);
    const ready = S.pend === layout && S.have === layout;
    if (ready) g.getBufferSubData(g.PIXEL_PACK_BUFFER, 0, S.out);
    else { g.bindBuffer(g.PIXEL_PACK_BUFFER, null); g.readPixels(0, 0, S.W, S.rows, g.RGBA, g.UNSIGNED_BYTE, S.out); g.bindBuffer(g.PIXEL_PACK_BUFFER, S.pbo); S.have = layout; }
    if (S.pboSize !== S.out.length) { S.pboSize = S.out.length; g.bufferData(g.PIXEL_PACK_BUFFER, S.out.length, g.STREAM_READ); }
    g.readPixels(0, 0, S.W, S.rows, g.RGBA, g.UNSIGNED_BYTE, 0);
    g.bindBuffer(g.PIXEL_PACK_BUFFER, null);
    S.pend = layout;
    g.flush();
    return S.out;
  };
  return {
    ok: true, canvas,
    lost: () => g.isContextLost(),
    sampling: () => !!smp,
    // textures match the source canvases (tw × th); the output canvas is the composition (cw × ch)
    resize(tw, th, cw, ch) {
      TW = tw; TH = th;
      if (cw !== CW || ch !== CH) { CW = canvas.width = cw; CH = canvas.height = ch; }
    },
    clear() { g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, CW, CH); g.clearColor(0, 0, 0, 1); g.clear(g.COLOR_BUFFER_BIT); },
    begin(slot, w, h) {
      cur[slot] = 0; area[slot] = [w, h];
      for (const t of slots[slot]) size(t, TW, TH);
      g.bindFramebuffer(g.FRAMEBUFFER, slots[slot][0].fb);
      g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT);   // black, and nothing covered yet
    },
    // alpha: drawing an effect's see-through colours as greys (sources.js, alphaDraw), after its colours are taken
    layer(slot, image, mode, opacity, alpha) {
      g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, upload);
      g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, image);
      const ai = alpha ? alpha() : null;
      if (ai) { g.activeTexture(g.TEXTURE2); g.bindTexture(g.TEXTURE_2D, uploadA); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, ai); }
      const from = slots[slot][cur[slot]], to = slots[slot][1 - cur[slot]], [w, h] = area[slot];
      pass(to.fb, 0, 0, w, h, blendP, u => { bindTex(0, from.tex, u.base); bindTex(1, upload, u.top); bindTex(2, uploadA, u.topA); g.uniform1i(u.useA, ai ? 1 : 0); g.uniform2f(u.scale, w / TW, h / TH); g.uniform1f(u.opacity, opacity); g.uniform1i(u.mode, mode); });
      cur[slot] = 1 - cur[slot];
    },
    // The look in slot 2 laid over what is in slot 1, by t
    fold(t) {
      const a = slots[1][cur[1]], b = slots[2][cur[2]], to = slots[1][1 - cur[1]], [w, h] = area[1];
      pass(to.fb, 0, 0, w, h, mixP, u => { bindTex(0, a.tex, u.a); bindTex(1, b.tex, u.b); g.uniform2f(u.sa, w / TW, h / TH); g.uniform2f(u.sb, w / TW, h / TH); g.uniform1f(u.t, t); g.uniform1i(u.keepA, 1); g.uniform1f(u.k, 1); });
      cur[1] = 1 - cur[1];
    },
    // The zone's picture: its current look, crossfaded by t over what it fades from, in slot 1 (t 1: no fade)
    zone(z, t = 1) {
      let Z = zones.get(z.id);
      if (!Z) zones.set(z.id, Z = { out: target() });
      size(Z.out, z.w, z.h);
      const [[a, aw, ah], [b, bw, bh]] = [t < 1 ? 1 : 0, 0].map(k => [slots[k][cur[k]].tex, area[k][0] / TW, area[k][1] / TH]);
      pass(Z.out.fb, 0, 0, z.w, z.h, mixP, u => { bindTex(0, a, u.a); bindTex(1, b, u.b); g.uniform2f(u.sa, aw, ah); g.uniform2f(u.sb, bw, bh); g.uniform1f(u.t, t); g.uniform1i(u.keepA, 1); g.uniform1f(u.k, 1); });
    },
    // Lay the zone's picture onto the output at its place, over what is there, by its opacity; only inside r
    // (composition pixels, y down) when given. The output stays solid.
    composite(z, opacity, r) {
      const Z = zones.get(z.id);
      if (r) { g.enable(g.SCISSOR_TEST); g.scissor(r.x, CH - r.y - r.h, r.w, r.h); }
      over(z, opacity, () => pass(null, z.x, CH - z.y - z.h, z.w, z.h, mixP, u => { bindTex(0, Z.out.tex, u.a); bindTex(1, Z.out.tex, u.b); g.uniform2f(u.sa, 1, 1); g.uniform2f(u.sb, 1, 1); g.uniform1f(u.t, 1); g.uniform1i(u.keepA, z.through ? 1 : 0); g.uniform1f(u.k, opacity); }));
      g.disable(g.SCISSOR_TEST);
    },
    // The LEDs' colours zone by zone, when a zone is mapped from space: each zone's picture is laid over the LEDs drawn in it
    // just as composite lays it over the canvas, but read where the zone's mapping puts each LED, so what a zone plays
    // reaches only what is drawn in it. leds: how many there are, a key of their layout, and what makes their points when it
    // changed (zonePoints); then ledsZone for each zone, from the bottom (both: only those also in the crossfader's upper
    // zone); then ledsRead: 4 bytes for each. False when this GPU can't read exactly
    leds(n, key, make) {
      const S = smp;
      if (!S) return false;
      if (S.version !== key || S.n !== n) {
        const { pts, at, order } = make(S.W);
        if (!ledTarget(S, n, key, order, pts, pts.length / 4)) return false;
        S.at = at;
      }
      ledClear(S);
      return true;
    },
    ledsZone(z, opacity, both) {
      const S = smp, Z = zones.get(z.id), [first, two, end] = S.at.get(z.id) || [0, 0, 0], from = both ? two : first;
      if (!Z || end <= from) return;
      g.bindFramebuffer(g.FRAMEBUFFER, S.dst.fb); g.viewport(0, 0, S.W, S.rows);
      g.useProgram(S.led.p); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, Z.out.tex);
      g.uniform1i(S.led.u.keepA, z.through ? 1 : 0); g.uniform1f(S.led.u.k, opacity);
      over(z, opacity, () => ledPoints(S, S.led, from, end - from));
    },
    ledsRead: () => ledRead(smp),
    // The zone's last picture, small, into a 2D canvas (a preview): drawn at the canvas's size and read back, which
    // is little data. False when the zone has no picture yet.
    thumb(z, c) {
      const Z = zones.get(z.id), w = c.width, hh = c.height;
      if (!Z || !Z.out.w || !w || !hh) return false;
      // With WebGL2 the picture is read into a buffer on the GPU and shown a frame or two later, once the GPU is done:
      // reading it at once (readPixels) would make the page wait for all the GPU's work, and the output frame with it
      let R = gl2 && reads.get(c);
      if (R && R.fence) {
        const st = g.clientWaitSync(R.fence, 0, 0);
        if (st === g.TIMEOUT_EXPIRED) return true;   // not ready yet: the last picture stays
        g.deleteSync(R.fence); R.fence = null;
        if (st !== g.WAIT_FAILED && c.width === R.w && c.height === R.h) {
          const raw = buf(R.w, R.h);
          g.bindBuffer(g.PIXEL_PACK_BUFFER, R.buf); g.getBufferSubData(g.PIXEL_PACK_BUFFER, 0, raw); g.bindBuffer(g.PIXEL_PACK_BUFFER, null);
          show(c, raw, R.w, R.h);
        }
      }
      drawSmall(Z, w, hh);
      if (gl2) {
        if (!R) reads.set(c, R = { buf: g.createBuffer(), fence: null, w: 0, h: 0 });
        g.bindBuffer(g.PIXEL_PACK_BUFFER, R.buf);
        if (R.w !== w || R.h !== hh) { R.w = w; R.h = hh; g.bufferData(g.PIXEL_PACK_BUFFER, w * hh * 4, g.STREAM_READ); }
        g.readPixels(0, 0, w, hh, g.RGBA, g.UNSIGNED_BYTE, 0);
        g.bindBuffer(g.PIXEL_PACK_BUFFER, null);
        R.fence = g.fenceSync(g.SYNC_GPU_COMMANDS_COMPLETE, 0);
        g.flush();
        return true;
      }
      const raw = buf(w, hh);
      g.readPixels(0, 0, w, hh, g.RGBA, g.UNSIGNED_BYTE, raw);
      show(c, raw, w, hh);
      return true;
    },
    // The zone's picture now, w × hh, in a new 2D canvas: read at once (the page waits for the GPU this once), for a
    // scene's picture. Null when the zone has no picture yet.
    grab(z, w, hh) {
      const Z = zones.get(z.id);
      if (!Z || !Z.out.w) return null;
      drawSmall(Z, w, hh);
      const raw = new Uint8Array(w * hh * 4);
      g.readPixels(0, 0, w, hh, g.RGBA, g.UNSIGNED_BYTE, raw);
      const c = document.createElement('canvas');
      c.width = w; c.height = hh;
      show(c, raw, w, hh);
      return c;
    },
    // Preview canvases that are gone from the page (the panel drawn anew): their buffers go too
    forgetGone() {
      for (const [c, R] of [...reads]) if (!c.isConnected) { if (R.fence) g.deleteSync(R.fence); g.deleteBuffer(R.buf); reads.delete(c); }
    },
    prune(ids) {
      for (const [id, Z] of zones) {
        if (ids.has(id)) continue;
        g.deleteTexture(Z.out.tex); g.deleteFramebuffer(Z.out.fb);
        zones.delete(id);
      }
    },
    // The output's colour at every fixture pixel: 4 bytes per pixel, in fixture order, 0 for pixels outside the
    // area bb (in composition pixels, y down). The layout of points is rebuilt when the geometry version changes.
    // Returns null if this GPU can't sample exactly; the caller then reads the area back with read().
    sample(bb, list, version) {
      const S = smp;
      if (!S) return null;
      let n = 0;
      for (const f of list) n += f._n;
      const rw = bb.x1 - bb.x0 + 1, rh = bb.y1 - bb.y0 + 1;
      if (S.version !== version || S.n !== n) {
        const pts = new Float32Array(n * 4);
        let q = 0, c = 0;
        for (const f of list) {
          const P = f._pts;
          for (let i = 0; i < f._n; i++, q++) {
            const x = Math.floor(P[2 * i]), y = Math.floor(P[2 * i + 1]);
            if (!(x >= bb.x0 && x <= bb.x1 && y >= bb.y0 && y <= bb.y1)) continue;
            pts[c++] = q % S.W; pts[c++] = Math.floor(q / S.W); pts[c++] = (x - bb.x0 + 0.5) / rw; pts[c++] = (bb.y1 - y + 0.5) / rh;
          }
        }
        if (!ledTarget(S, n, version, list.map(f => f.id + ':' + f._n).join(), pts.subarray(0, c), c / 4)) return null;
      }
      // copy the area out of the output canvas, then read it at each pixel
      g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, S.frame);
      if (S.fw !== rw || S.fh !== rh) { S.fw = rw; S.fh = rh; g.texImage2D(g.TEXTURE_2D, 0, g.RGB, rw, rh, 0, g.RGB, g.UNSIGNED_BYTE, null); }
      g.bindFramebuffer(g.FRAMEBUFFER, null);
      g.copyTexSubImage2D(g.TEXTURE_2D, 0, 0, 0, bb.x0, CH - 1 - bb.y1, rw, rh);
      ledClear(S);
      if (S.count) ledPoints(S, S.prog, 0, S.count);
      return ledRead(S);
    },
    read(x, y, w, h, buf) { g.bindFramebuffer(g.FRAMEBUFFER, null); g.readPixels(x, y, w, h, g.RGBA, g.UNSIGNED_BYTE, buf); },
  };
})();

/* ---------- zones, looks and fades ---------- */
// Crossfade a zone from what it shows now to whatever its layers become next. What goes out keeps moving as it did: its layers as
// they were, with clocks of their own, following the macros or not, each from as much as it showed (share) down to nothing on its own
// time (start, dur); what comes in takes the light they leave. So one picked while the fade before is still on its way stops nothing:
// what was going goes on going, and what was coming goes out from where it had got to
// How much more or less of the picture what goes out is, when it had another light than what comes in (z._fade.r)
const outShare = z => (z._fade.r === 1 ? 1 : z._fade.r / Math.max(1e-9, 1 - (1 - z._fade.r) * goingLeft(z._fade.from)));
const LOOKS_OUT = 3;   // how many are drawn going out at once; of more, the one that shows the least goes sooner
function startFade(z, dur, scene = null) {
  // what a stop on its way, or another's master, had taken of its light (r, of what goes out: turnLeft) isn't back at once
  const left = turnLeft(z) * stopLeft(z);
  if (z._fade) { const k = outShare(z); for (const o of z._fade.from) o.share *= k; }
  z._stopping = z._turn = null;
  if (!(dur > 0.01) || !mixer.ok) { z._fade = null; return; }
  const from = (z._fade ? z._fade.from : []).filter(o => stillOut(o) > 0), now = 1 - goingLeft(from);
  const within = (o, s) => { if (o.start + o.dur > clockT + s) Object.assign(o, { share: stillOut(o), start: clockT, dur: s }); };
  for (const o of from) within(o, dur);
  if (now > 0.004) from.push({ layers: cloneLayers(z.layers), clocks: clocksNow(z), follows: zoneFollows(z), share: now, start: clockT, dur });
  const SOON = 0.3, least = from.filter(o => o.start + o.dur > clockT + SOON).sort((a, b) => stillOut(a) - stillOut(b));
  for (const o of least.slice(0, Math.max(0, least.length - LOOKS_OUT))) within(o, SOON);
  while (from.length > 2 * LOOKS_OUT) from.splice(from.indexOf(from.reduce((a, o) => (stillOut(o) < stillOut(a) ? o : a))), 1);
  z._fade = { from, start: clockT, dur, scene, r: Math.abs(left - 1) > 1e-3 ? left : 1, own: byFixture(z) };   // (own: what it fades from has points of its own)
}
// Change a zone to one of its scenes, crossfading over fade seconds (0 cuts)
function recallScene(z, sc, fade) {
  startFade(z, fade, sc.id);
  takeSpace(z, sc.space, z._fade ? fade : 0);   // its mapping, the LEDs travelling there meanwhile
  z.layers = cloneLayers(sc.layers).map(L => Object.assign(L, { src: srcById(L.src) ? L.src : null }));
  z.scene = sc.id;
}
// The same by itself, not by hand: a playlist's, a cue's or the timeline's (autoOf)
function autoScene(z, sc, fade) { recallScene(z, sc, fade); Object.assign(autoOf(z), { scene: sc.id, sceneAt: ++moment, by: z._by, moved: null, look: sc }); }
// Play a source in a layer of the selected zone (the selected layer by default), crossfading over the transition time
function loadSource(id, L = selLayer()) {
  const z = selZone();
  if (!z) return;
  if (!L) { L = newLayer(); z.layers.push(L); }
  ui.layer = L.id;
  if (L.src !== id || z._stopping) { startFade(z, project.settings.transition); L.src = id; }
  syncMedia();
  refreshScenes();
}
// Zones fully covered by an opaque zone above them, or at zero opacity, cannot be seen and are not drawn
function hiddenZone(i) {
  const zs = project.zones, z = zs[i];
  if (!(zoneLevel(z) > 0)) return true;
  for (let j = i + 1; j < zs.length; j++) {
    const o = zs[j];
    if (!o.through && zoneLevel(o) >= 1 && o.x <= z.x && o.y <= z.y && o.x + o.w >= z.x + z.w && o.y + o.h >= z.y + z.h) return true;
  }
  return false;
}
let preview = null; // { layer, canvas }: the Content tab's live picture of the selected layer
function renderLook(layers, slot, z) {
  mixer.begin(slot, z.w, z.h);
  const level = (goingOut ? goingOut.follows : zoneFollows(z)) ? macrosOf(z).intensity.v : 1;   // the zone's Intensity macro, on scenes
  for (const L of layers) {
    if (!L.on || !(L.opacity > 0)) continue;
    const src = srcById(L.src), mine = slot === 0 && preview && preview.layer === L, apart = mine && zoneRoom.has(z.id) && src && BY_FIXTURE.has(src.kind);
    if (apart && viewFrame()) largeDots(() => drawPreview(renderSource(src, L, z.w, z.h, z), z));
    const c = renderSource(src, L, z.w, z.h, z);
    if (!c) continue;
    // the layer's see-through colours drawn once, for the mixer and for its preview
    const shows = mine && !apart && drawPreview(c, z), A = alphaDraw;
    let a = null;
    mixer.layer(slot, c, BLEND_IDX[L.blend] || 0, L.opacity * level, A && (() => (a = A())));
    if (shows && a) previewAlpha(a, z);
  }
}
// What a zone fades out (startFade), into slot 1, each as much as it still shows. Gives how much what comes in shows
function renderOut(from, z) {
  const more = outShare(z);
  let sum = 0;
  try {
    for (const o of from) {
      const k = stillOut(o) * more;
      if (!(k > 0)) continue;
      goingOut = o; renderLook(o.layers, sum ? 2 : 1, z);
      if (sum) mixer.fold(k / (sum + k));
      sum += k;
    }
  } finally { goingOut = null; }
  return 1 - sum;
}
// Everything that only shows the picture (the stage, a layer's preview, the source under the mouse, the X-Fader's
// previews) is drawn on the same output frames, the view frames: every one up to 60 a second (as many as a screen
// shows), every second one above that. So a strobe or a fast line looks the same in all of them and as the LEDs get
// it, frame for frame, where each drawing at a rate of its own beat against the output in its own way.
// Performance mode (ui.perf) draws them 20 times a second.
const viewEvery = () => Math.max(1, Math.ceil(1000 / tickPeriod / (ui.perf ? 20 : 60) - 1e-6));
const viewFrame = () => frameIndex % viewEvery() === 0;
function drawPreview(c, z) {
  const p = preview.canvas;
  if (!p.isConnected) { preview = null; return false; }
  if (!viewFrame()) return false;
  // cleared first: where the layer is see-through (a painting wiped, a fixture without a colour) the last picture
  // would stay under it
  const g = p.getContext('2d');
  g.clearRect(0, 0, p.width, p.height);
  g.drawImage(c, 0, c.height - z.h, z.w, z.h, 0, 0, p.width, p.height);
  return true;
}
// The preview of a layer whose colours are see-through: each point as see-through as the mixer takes it (the same
// moment drawn with each colour as its alpha, a grey), over the preview's checkerboard
let previewMask = null;
function previewAlpha(a, z) {
  const p = preview.canvas, w = p.width, hh = p.height;
  if (!previewMask) previewMask = document.createElement('canvas');
  if (previewMask.width !== w || previewMask.height !== hh) { previewMask.width = w; previewMask.height = hh; }
  const m = previewMask.getContext('2d', { willReadFrequently: true }), g = p.getContext('2d', { willReadFrequently: true });
  m.clearRect(0, 0, w, hh);
  m.drawImage(a, 0, a.height - z.h, z.w, z.h, 0, 0, w, hh);
  const img = g.getImageData(0, 0, w, hh), d = img.data, k = m.getImageData(0, 0, w, hh).data;
  for (let i = 3; i < d.length; i += 4) d[i] = d[i] * k[i - 3] / 255;
  g.putImageData(img, 0, 0);
}
// A zone's picture now, w × hh, in a 2D canvas (a scene's picture). A zone the output doesn't draw (hidden under
// another, or at level 0) is drawn first, its layers as they are.
function zonePicture(z, w, hh, fresh) {
  if (!mixer.ok || mixer.lost()) return null;
  const i = project.zones.indexOf(z);
  // (drawn now: a zone the output leaves out, or other layers than it shows, as a scene's own, or its fixtures' dots as large as
  // they go; the next frame draws it again)
  if (fresh || zoneRoom.has(z.id) || (i >= 0 && hiddenZone(i))) { largeDots(() => renderLook(z.layers, 0, z)); mixer.zone(z); }
  return mixer.grab(z, w, hh);
}
function renderContent() {
  if (!mixer.ok) { for (const f of project.fixtures) f._col.fill(0); return; }
  if (mixer.lost() || (gl && gl.isContextLost())) return; // GPU reset: hold the last colours until the browser restores it
  const s = project.settings, sel = selZone(), pv = !!preview && preview.canvas.isConnected && !document.hidden;
  mixer.resize(glCanvas.width, glCanvas.height, s.compW, s.compH);
  mixer.clear();
  // The crossfader's zones: the lower one is laid on whole where the upper one covers it, so the upper one's level
  // (x) alone mixes the two there, and the light stays even across the fade (not darker in the middle)
  const xf = xfZones(), zs = project.zones, lo = xf && (zs.indexOf(xf[0]) < zs.indexOf(xf[1]) ? xf[0] : xf[1]), up = xf && (lo === xf[0] ? xf[1] : xf[0]);
  // a zone mapped from space, or with points of its own: the LEDs take their colours zone by zone, not off the canvas (mixer.leds)
  const byZone = zoneMaps.size > 0 && mixer.leds(project.fixtures.reduce((n, f) => n + f._n, 0), `${geomVersion}.${mapVersion}${lo ? `|${lo.id}|${up.id}` : ''}`, W => zonePoints(W, lo, up));
  zs.forEach((z, i) => {
    if (z._fade && fadeAt(z._fade) >= 1) { z._fade = null; syncMedia(); }
    const show = !hiddenZone(i);
    // Hidden zones are not drawn. The selected one still is while its layer preview is on screen, and while it
    // fades, so a fade interrupted by another scene continues from its current picture; the crossfader's two are
    // always, for their previews and so the one faded out is ready.
    if (!show && !(z === sel && (pv || z._fade)) && !(xf && xf.includes(z))) return;
    renderLook(z.layers, 0, z);
    mixer.zone(z, z._fade ? renderOut(z._fade.from, z) : 1);
    if (!show) return;
    mixer.composite(z, zoneLevel(z));
    if (byZone) mixer.ledsZone(z, zoneLevel(z));
    if (z === lo && zoneLevel(up) > 0) {
      if (byZone) mixer.ledsZone(z, 1, true);
      const x0 = Math.max(z.x, up.x), y0 = Math.max(z.y, up.y), x1 = Math.min(z.x + z.w, up.x + up.w), y1 = Math.min(z.y + z.h, up.y + up.h);
      if (x1 > x0 && y1 > y0) mixer.composite(z, 1, { x: x0, y: y0, w: x1 - x0, h: y1 - y0 });
    }
  });
  if (byZone) takeColors(mixer.ledsRead()); else sampleMix();
}
// The LEDs of each zone for mixer.leds: where each stands in the small target (W wide) and where it takes its colour in the
// zone's picture (under 0: out of it, a mapping scaled down); by zone, its first, the first of those that are also in the
// crossfader's upper zone (of the lower one, lo), and its end
function zonePoints(W, lo, up) {
  const zs = project.zones, list = project.fixtures, n = list.reduce((a, f) => a + f._n, 0), pts = new Float32Array(4 * n * zs.length), two = new Float32Array(lo ? 4 * n : 0), at = new Map();
  let c = 0;
  for (const z of zs) {
    const first = c / 4;
    let q = 0, t = 0;   // the LED's number among all of them; how many are in both
    for (const f of list) {
      const P = placesIn(z, f), U = z === lo ? placesIn(up, f) : null;
      for (let i = 0; i < f._n; i++, q++) {
        if (!ledIn(z, P, i)) continue;
        const x = Math.floor(P[2 * i]) - z.x, y = Math.floor(P[2 * i + 1]) - z.y, out = x < 0 || y < 0 || x >= z.w || y >= z.h;
        const both = U && ledIn(up, U, i), A = both ? two : pts, k = both ? t : c;
        A[k] = q % W; A[k + 1] = Math.floor(q / W); A[k + 2] = out ? -1 : (x + 0.5) / z.w; A[k + 3] = out ? -1 : 1 - (y + 0.5) / z.h;
        if (both) t += 4; else c += 4;
      }
    }
    const mid = c / 4;
    pts.set(two.subarray(0, t), c); c += t;
    at.set(z.id, [first, mid, c / 4]);
  }
  return { pts: pts.subarray(0, c), at, order: list.map(f => f.id + ':' + f._n).join() };
}

/* ---------- sampling, highlight and test patterns ---------- */
// Read the mixed frame at every fixture pixel and store the pixel's colour in f._col.
// There are two ways, with the same result: draw each pixel as a point into a small target and read that
// back (little data to transfer), or read back the whole area the fixtures cover. Which is faster depends
// on the GPU (software rendering draws points slowly), so they are timed against each other after the
// layout changes, at most every few seconds, and never during a drag (timing them stalls the output).
const samplePick = { gpu: true, version: -1, at: -1e9 };
function sampleMix() {
  const bb = fixtureBB;
  if (!bb) { for (const f of project.fixtures) f._col.fill(0); return; }
  if (mixer.sampling() && samplePick.version !== geomVersion && !drag && !moving3() && performance.now() - samplePick.at > 3000) pickSampling(bb);
  if (!(samplePick.gpu && sampleGpu(bb))) sampleArea(bb);
}
function sampleGpu(bb) {
  const got = mixer.sample(bb, project.fixtures, geomVersion);
  if (got) takeColors(got);
  return !!got;
}
// The colours read back, 4 bytes for each LED in the fixtures' order, into the fixtures
function takeColors(got) {
  let k = 0;
  for (const f of project.fixtures) {
    const out = f._col, n = f._n;
    for (let i = 0, j = 0; i < n; i++, j += 3, k += 4) { out[j] = got[k]; out[j + 1] = got[k + 1]; out[j + 2] = got[k + 2]; }
  }
}
function sampleArea(bb) {
  const H = project.settings.compH;
  const rw = bb.x1 - bb.x0 + 1, rh = bb.y1 - bb.y0 + 1;
  if (readBuf.length < rw * rh * 4) readBuf = new Uint8Array(rw * rh * 4);
  mixer.read(bb.x0, H - 1 - bb.y1, rw, rh, readBuf);
  for (const f of project.fixtures) {
    const out = f._col, P = f._pts, n = f._n;
    for (let i = 0; i < n; i++) {
      const x = Math.floor(P[2 * i]), y = Math.floor(P[2 * i + 1]);
      const j = 3 * i;
      if (x < bb.x0 || x > bb.x1 || y < bb.y0 || y > bb.y1) { out[j] = out[j + 1] = out[j + 2] = 0; continue; }
      const k = ((bb.y1 - y) * rw + (x - bb.x0)) * 4;
      out[j] = readBuf[k]; out[j + 1] = readBuf[k + 1]; out[j + 2] = readBuf[k + 2];
    }
  }
}
function pickSampling(bb) {
  samplePick.version = geomVersion; samplePick.at = performance.now();
  if (!sampleGpu(bb)) { samplePick.gpu = false; return; } // lays out the points; not timed
  const time = fn => { mixer.read(0, 0, 1, 1, readBuf); const t = performance.now(); fn(bb); return performance.now() - t; }; // after the frame's own work
  const gpu = Math.min(time(sampleGpu), time(sampleGpu)), area = Math.min(time(sampleArea), time(sampleArea));
  samplePick.gpu = gpu < area;
}
// Highlight: what the LEDs show instead of the content while it is on. Trace, Flood and Color check light the
// selected fixtures, or all of them when none is selected.
const HL_MODES = [
  ['trace', 'Trace', 'wiring: first red, last blue, a green runner'],
  ['run', 'Output run', 'a dot runs along each output, fixture after fixture'],
  ['flood', 'Flood', 'full white'],
  ['color', 'Color check', 'red, green, blue, white in turn'],
  ['spot', 'Spotlight', 'selected yellow, the rest blue'],
  ['pixel', 'Pixel finder', 'click a pixel on the stage'],
];
function testPattern(mode) {
  if (mode === 'white' || mode === 'black') { for (const f of project.fixtures) f._col.fill(mode === 'white' ? 255 : 0); return; }   // used by the tests
  if (mode === 'identify') mode = 'trace';   // its name before Highlight
  const all = !ui.sel.size, phase = Math.floor(clockT) % 4;
  const rgbw = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 255]][phase];
  const pick = ui.pickPx && fxById(ui.pickPx.fid) ? ui.pickPx : null;
  if (mode === 'run') { outputRun(); return; }
  for (const f of project.fixtures) {
    const c = f._col, n = f._n;
    if (mode === 'spot') { const k = ui.sel.has(f.id) ? [255, 190, 0] : [0, 40, 255]; for (let i = 0; i < n; i++) c.set(k, 3 * i); continue; }
    if (mode === 'pixel') { c.fill(0); if (pick && pick.fid === f.id && pick.i < n) c.set([255, 255, 255], 3 * pick.i); continue; }
    if (!all && !ui.sel.has(f.id)) { c.fill(0); continue; }
    if (mode === 'flood') { c.fill(255); continue; }
    if (mode === 'color') { for (let i = 0; i < n; i++) c.set(rgbw, 3 * i); continue; }
    // trace: dim white, first pixel red, last pixel blue, a green runner shows the wiring direction
    c.fill(40);
    const run = Math.floor(clockT * 12) % n;
    c.set([0, 255, 0], 3 * run);
    c.set([0, 0, 255], 3 * (n - 1));
    c.set([255, 0, 0], 0);
  }
}
// Output run: along each controller output, a white dot with a red tail runs from its first pixel through every
// fixture on it in order, once every 4 s, so the order on the real rig can be checked against the patch
function outputRun() {
  for (const f of project.fixtures) f._col.fill(0);
  const t = (clockT / 4) % 1;
  for (const c of project.controllers) for (const chain of c.chains) {
    const list = chain.map(fxById).filter(f => f && f._col), total = list.reduce((a, f) => a + f._n, 0);
    if (!total) continue;
    const at = Math.floor(t * total);
    for (let k = 0; k < 6; k++) {
      let p = at - k;
      if (p < 0) continue;
      for (const f of list) { if (p < f._n) { f._col.set(k ? [Math.round(255 * (1 - k / 6)), 0, 0] : [255, 255, 255], 3 * p); break; } p -= f._n; }
    }
  }
}
function setHighlight(on, mode = ui.hlMode) {
  ui.hlMode = mode;
  ui.outputMode = on ? mode : 'content';
  if ((!on || mode !== 'pixel') && !(ui.pickPx && ui.pxOpen.has(ui.pickPx.fid))) ui.pickPx = null;   // (one picked in the list stays)
  updateHighlightUI(); savePrefs();
  if (ui.rightTab === 'inspector') renderRight();
  if (on && mode === 'pixel') toast('Pixel finder: click a pixel on the stage to light just that one. ← → step to the next pixel.');
}
const toggleHighlight = () => setHighlight(ui.outputMode === 'content');

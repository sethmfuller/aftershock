// WebGL shockwave over the world map. The map is drawn once to a texture; the fragment shader then
// bends it around expanding rings (with a small colour split at the wavefront) and fades countries up
// as the first ring reaches them. Colours are never changed once the wave has passed, so the data stays
// readable. Returns null when WebGL is not available, and the caller falls back to the CSS ripple.

export const RING_SECONDS = 1.8; // time for the first ring to cross one map width
export const SHOCK_SECONDS = 3.0; // whole animation

export interface ShockOptions {
  canvas: HTMLCanvasElement;
  source: HTMLCanvasElement; // the map as drawn without the animation
  origin: [number, number]; // 0 to 1 across and down the map
  heightOverWidth: number; // map height / width, so the rings are round
  amp: number; // bend strength in map widths
  background: [number, number, number];
  onDone: () => void;
}

const VERT = `attribute vec2 a; varying vec2 v; void main() { v = a * 0.5 + 0.5; gl_Position = vec4(a, 0.0, 1.0); }`;
const FRAG = `
precision highp float;
uniform sampler2D tex; uniform vec2 origin; uniform float t; uniform float hw; uniform float amp; uniform vec3 bg;
varying vec2 v;
const float SPEED = ${(1 / RING_SECONDS).toFixed(5)};
vec3 over(vec4 s) { return mix(bg, s.rgb, s.a); }
void main() {
  vec2 p = (v - origin) * vec2(1.0, hw);
  float d = length(p);
  vec2 dir = d > 0.0001 ? p / d : vec2(0.0);
  float wsum = 0.0;
  for (int i = 0; i < 3; i++) {
    float rr = (t - 0.45 * float(i)) * SPEED;
    float w = exp(-pow((d - rr) / 0.022, 2.0)) * smoothstep(1.1, 0.3, rr) * step(0.0, rr);
    wsum += w * (i == 0 ? 1.0 : 0.7);
  }
  vec2 bend = dir / vec2(1.0, hw) * wsum * amp;
  float r = over(texture2D(tex, v - bend * 1.25)).r;
  float g = over(texture2D(tex, v - bend)).g;
  float b = over(texture2D(tex, v - bend * 0.75)).b;
  vec3 col = vec3(r, g, b);
  float ahead = smoothstep(t * SPEED - 0.04, t * SPEED + 0.02, d);
  col = mix(col, bg, 0.85 * ahead);
  col += vec3(wsum * 0.05);
  gl_FragColor = vec4(col, 1.0);
}`;

function compile(gl: WebGLRenderingContext, type: number, src: string): WebGLShader | null {
  const s = gl.createShader(type);
  if (!s) return null;
  gl.shaderSource(s, src);
  gl.compileShader(s);
  return gl.getShaderParameter(s, gl.COMPILE_STATUS) ? s : null;
}

export function playShockwave(o: ShockOptions): (() => void) | null {
  const gl = (o.canvas.getContext('webgl', { alpha: false, antialias: false }) as WebGLRenderingContext | null);
  if (!gl) return null;
  const vs = compile(gl, gl.VERTEX_SHADER, VERT);
  const fs = compile(gl, gl.FRAGMENT_SHADER, FRAG);
  const prog = gl.createProgram();
  if (!vs || !fs || !prog) return null;
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return null;
  gl.useProgram(prog);

  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, 'a');
  gl.enableVertexAttribArray(loc);
  gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, o.source);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  gl.viewport(0, 0, o.canvas.width, o.canvas.height);
  gl.uniform1i(gl.getUniformLocation(prog, 'tex'), 0);
  gl.uniform2f(gl.getUniformLocation(prog, 'origin'), o.origin[0], 1 - o.origin[1]); // texture y is flipped
  gl.uniform1f(gl.getUniformLocation(prog, 'hw'), o.heightOverWidth);
  gl.uniform1f(gl.getUniformLocation(prog, 'amp'), o.amp);
  gl.uniform3f(gl.getUniformLocation(prog, 'bg'), ...o.background);
  const tLoc = gl.getUniformLocation(prog, 't');

  let raf = 0;
  let dead = false;
  const start = performance.now();
  const frame = (now: number) => {
    if (dead) return;
    const t = (now - start) / 1000;
    gl.uniform1f(tLoc, t);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    if (t >= SHOCK_SECONDS) { stop(); o.onDone(); } else raf = requestAnimationFrame(frame);
  };
  const stop = () => {
    dead = true;
    cancelAnimationFrame(raf);
    gl.deleteTexture(tex);
    gl.deleteBuffer(buf);
    gl.deleteProgram(prog);
  };
  // Draw the first frame now so the canvas is never shown empty.
  gl.uniform1f(tLoc, 0);
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  raf = requestAnimationFrame(frame);
  return () => { if (!dead) stop(); };
}

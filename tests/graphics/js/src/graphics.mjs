export function createScene(canvas) {
  const gl = canvas.getContext("webgl2", { alpha: false });
  if (!gl) throw Error("WebGL 2 unavailable");
  const program = gl.createProgram();
  function attach(kind, source) {
    const shader = gl.createShader(kind);
    gl.shaderSource(shader, "#version 300 es\n" + source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
    gl.deleteShader(shader);
  }
  attach(gl.VERTEX_SHADER, `
    out vec2 uv;
    void main() {
      uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2.0 - 1.0;
      gl_Position = vec4(uv, 0, 1);
    }`);
  attach(gl.FRAGMENT_SHADER, `
    precision highp float;
    uniform vec2 phase;
    in vec2 uv;
    out vec4 pixel;
    mat2 spin(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }
    float distanceToShape(vec3 p) {
      p.yz = spin(-0.54) * p.yz;
      p.xz = spin(-phase.x - 0.65) * p.xz;
      vec3 q = abs(p) - 0.54 * (1.0 - phase.y);
      return length(max(q,0.0)) + min(max(q.x,max(q.y,q.z)),0.0) - 0.70 * phase.y;
    }
    void main() {
      vec3 p = vec3(uv, 1.1);
      pixel = vec4(0.082, 0.118, 0.196, 1);
      for (int step = 0; step < 48; ++step) {
        float d = distanceToShape(p);
        if (d < 0.0007) {
          vec2 e = vec2(0.001,0);
          vec3 n = normalize(vec3(distanceToShape(p+e.xyy), distanceToShape(p+e.yxy),
                                  distanceToShape(p+e.yyx)) - d);
          vec3 light = normalize(vec3(-0.55,0.92,0.48));
          float gloss = pow(max(dot(n,normalize(light + vec3(0,0,1))),0.0),24.0);
          vec3 tint = mix(vec3(0.45,0.25,0.97),vec3(0.13,0.96,0.82),smoothstep(-0.7,0.7,p.y-p.x*0.4));
          pixel = vec4(tint * (0.54+0.55*max(0.0,dot(n,light))) + 0.38*gloss,1);
          break;
        }
        p.z -= d;
        if (p.z < -1.1) break;
      }
    }`);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const phase = gl.getUniformLocation(program, "phase");
  const debug = gl.getExtension("WEBGL_debug_renderer_info");
  const name = gl.getParameter(debug?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
  // Keep the ray march responsive when the graphics driver runs on the CPU.
  const software = /llvmpipe|swiftshader|software|softpipe/i.test(name);
  return {
    name, software,
    draw({ angle, morph }) {
      if (gl.isContextLost()) throw Error("WebGL context lost");
      const requested = Math.round(canvas.clientWidth * devicePixelRatio);
      const size = software ? Math.min(256, requested) : requested;
      if (size !== canvas.width) canvas.width = canvas.height = size;
      gl.viewport(0, 0, size, size);
      gl.uniform2f(phase, angle, morph);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    read() {
      const row = new Uint8Array(canvas.width * 4);
      gl.readPixels(0, canvas.height >> 1, canvas.width, 1, gl.RGBA, gl.UNSIGNED_BYTE, row);
      return row;
    },
  };
}

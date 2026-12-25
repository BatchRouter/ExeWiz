/** Grid triangles on the six cube faces supply a continuous surface for the vertex shader. */
function cube(divisions: number) {
  const points: number[] = [];
  for (let axis = 0; axis < 3; axis++) {
    for (const sign of [-1, 1]) {
      for (let i = 0; i < divisions; i++) {
        for (let j = 0; j < divisions; j++) {
          for (const [u, v] of [[0, 0], [1, 0], [1, 1], [1, 1], [0, 1], [0, 0]]) {
            const point = [(i + u) * 2 / divisions - 1, (j + v) * 2 / divisions - 1];
            point.splice(axis, 0, sign);
            points.push(...point);
          }
        }
      }
    }
  }
  return new Float32Array(points);
}

export class Shape {
  private readonly gl: WebGL2RenderingContext;
  private readonly phase: WebGLUniformLocation;
  private readonly count: number;
  readonly renderer: string;

  constructor(canvas: HTMLCanvasElement) {
    const gl = canvas.getContext("webgl2", { alpha: false });
    if (!gl) throw new Error("WebGL 2 is unavailable");
    this.gl = gl;
    const debug = gl.getExtension("WEBGL_debug_renderer_info");
    this.renderer = gl.getParameter(debug?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
    const program = gl.createProgram()!;
    const stage = (kind: number, source: string) => {
      const shader = gl.createShader(kind)!;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(String(gl.getShaderInfoLog(shader)));
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    };
    stage(gl.VERTEX_SHADER, `#version 300 es
      layout(location=0) in vec3 point;
      uniform vec2 phase;
      out vec3 world;
      mat2 rotate(float a) { return mat2(cos(a),sin(a),-sin(a),cos(a)); }
      void main() {
        world = mix(point, normalize(point)*1.24, phase.y);
        world.xz = rotate(phase.x+0.57)*world.xz;
        world.yz = rotate(0.49)*world.yz;
        gl_Position = vec4(world.xy*0.55,-world.z*0.3,1);
      }`);
    stage(gl.FRAGMENT_SHADER, `#version 300 es
      precision highp float;
      in vec3 world;
      out vec4 color;
      void main() {
        vec3 n = normalize(cross(dFdx(world), dFdy(world)));
        float strength = max(0.0, dot(n, normalize(vec3(-1,2,1))));
        vec3 violet = vec3(0.46,0.3,0.92);
        vec3 teal = vec3(0.16,0.94,0.87);
        vec3 base = mix(violet,teal,smoothstep(-1.3,1.3,world.y+0.35*world.x));
        color = vec4(base*(0.6+0.55*strength),1);
      }`);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(String(gl.getProgramInfoLog(program)));
    gl.useProgram(program);
    this.phase = gl.getUniformLocation(program, "phase")!;
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    const geometry = cube(30);
    this.count = geometry.length / 3;
    gl.bufferData(gl.ARRAY_BUFFER, geometry, gl.STATIC_DRAW);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.enableVertexAttribArray(0);
    gl.enable(gl.DEPTH_TEST);
    gl.clearColor(21 / 255, 30 / 255, 50 / 255, 1);
  }

  draw(size: number, angle: number, mix: number) {
    const gl = this.gl;
    if (gl.isContextLost()) throw Error("WebGL context lost");
    if (gl.canvas.width !== size) gl.canvas.width = gl.canvas.height = size;
    gl.viewport(0, 0, size, size);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniform2f(this.phase, angle, mix);
    gl.drawArrays(gl.TRIANGLES, 0, this.count);
  }

  snapshot() {
    const gl = this.gl;
    const size = gl.drawingBufferWidth;
    const pixels = new Uint8Array(size * size * 4);
    gl.readPixels(0, 0, size, size, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    return pixels;
  }
}

package main

/*
#cgo LDFLAGS: -lraylib -lm
#include <stdlib.h>
#include <raylib.h>
#include <rlgl.h>
static const char *renderer(void) {
    typedef const char *(*GetString)(unsigned);
    GetString get = (GetString)rlGetProcAddress("glGetString");
    return get ? get(0x1F01) : "Unknown driver";
}
*/
import "C"

import (
	_ "embed"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"
	"unsafe"
)

//go:embed assets/planet.png
var planet []byte

//go:embed assets/orbit.fs
var fragment string

var (
	ink    = C.Color{245, 242, 250, 255}
	muted  = C.Color{186, 179, 206, 255}
	base   = C.Color{21, 17, 34, 255}
	tile   = C.Color{42, 34, 60, 255}
	accent = C.Color{255, 192, 132, 255}
)

func label(text string, x, y, size int, color C.Color) {
	s := C.CString(text)
	defer C.free(unsafe.Pointer(s))
	C.DrawText(s, C.int(x), C.int(y), C.int(size), color)
}

func rect(x, y, w, h int) C.Rectangle {
	return C.Rectangle{C.float(x), C.float(y), C.float(w), C.float(h)}
}

func button(x, y, w int, name string, key C.int, primary bool) bool {
	r := rect(x, y, w, 46)
	over := bool(C.CheckCollisionPointRec(C.GetMousePosition(), r))
	fg, bg := ink, C.Color{76, 61, 97, 255}
	if primary {
		fg, bg = base, accent
	}
	if over {
		bg = C.ColorBrightness(bg, .16)
	}
	C.DrawRectangleRounded(r, .3, 6, bg)
	s := C.CString(name)
	defer C.free(unsafe.Pointer(s))
	C.DrawText(s, C.int(x+(w-int(C.MeasureText(s, 20)))/2), C.int(y+13), 20, fg)
	return bool(C.IsKeyPressed(key)) || over && bool(C.IsMouseButtonPressed(C.MOUSE_BUTTON_LEFT))
}

func uniform(shader C.Shader, name string) C.int {
	s := C.CString(name)
	defer C.free(unsafe.Pointer(s))
	return C.GetShaderLocation(shader, s)
}

// Compare the rendered panels without counting labels, the timer or the FPS display.
func sample(shape, track C.Rectangle) [2]uint64 {
	C.rlDrawRenderBatchActive()
	screen := C.LoadImageFromScreen()
	defer C.UnloadImage(screen)
	var result [2]uint64
	for i, area := range []C.Rectangle{shape, track} {
		for y := C.int(area.y); y < C.int(area.y+area.height); y += 5 {
			for x := C.int(area.x); x < C.int(area.x+area.width); x += 5 {
				p := C.GetImageColor(screen, x*screen.width/C.GetScreenWidth(), y*screen.height/C.GetScreenHeight())
				if p.r > 100 || p.g > 100 {
					result[i] += uint64(x+4096*y) * uint64(p.r)
				}
			}
		}
	}
	return result
}

type trial struct {
	start, last float64
	frames      []float64
	before      [2]uint64
	passed      int
	done        bool
	summary     string
}

func (t *trial) measure(now float64, shape, track C.Rectangle) {
	if t.start == 0 || t.done {
		return
	}
	if now > t.last {
		t.frames = append(t.frames, (now-t.last)*1000)
	}
	if now == t.start {
		t.before = sample(shape, track)
	} else if t.last-t.start < 2.8 && now-t.start >= 2.8 {
		for i, v := range sample(shape, track) {
			if v != 0 && t.before[i] != 0 && v != t.before[i] {
				t.passed++
			}
		}
	}
	t.last = now
	n := len(t.frames)
	if now-t.start < 6 || n == 0 {
		return
	}
	slices.Sort(t.frames)
	median, p95 := t.frames[(n-1)/2], t.frames[(95*n-1)/100]
	if n > 1 && median > 0 && p95 >= median {
		t.passed++
	}
	if verify() {
		t.passed++
	}
	t.summary = fmt.Sprintf("%.1f FPS    Median %.2f ms    p95 %.2f ms", float64(n)/(now-t.start), median, p95)
	t.done = true
	fmt.Printf("Go native | %.3f s | %d frames | %s | %d/4 passed\n", now-t.start, n, t.summary, t.passed)
}

func run(t *tally, check bool) error {
	C.SetConfigFlags(C.FLAG_WINDOW_RESIZABLE)
	title := C.CString("Orbit Lab - Go")
	defer C.free(unsafe.Pointer(title))
	C.InitWindow(1120, 760, title)
	if !bool(C.IsWindowReady()) {
		return errors.New("could not open window")
	}
	defer C.CloseWindow()
	C.SetWindowMinSize(920, 660)
	C.SetTargetFPS(60)
	extension := C.CString(".png")
	defer C.free(unsafe.Pointer(extension))
	img := C.LoadImageFromMemory(extension, (*C.uchar)(&planet[0]), C.int(len(planet)))
	if img.width != 64 || img.height != 64 {
		return errors.New("invalid planet PNG")
	}
	texture := C.LoadTextureFromImage(img)
	C.UnloadImage(img)
	if !bool(C.IsTextureValid(texture)) {
		return errors.New("texture upload failed")
	}
	defer C.UnloadTexture(texture)
	source := C.CString(fragment)
	defer C.free(unsafe.Pointer(source))
	shader := C.LoadShaderFromMemory(nil, source)
	viewport, movement := uniform(shader, "viewport"), uniform(shader, "motion")
	if shader.id == C.rlGetShaderIdDefault() || viewport < 0 || movement < 0 {
		return errors.New("shader compilation failed")
	}
	defer C.UnloadShader(shader)
	driver := C.GoString(C.renderer())
	if strings.Contains(driver, "llvmpipe") || strings.Contains(driver, "softpipe") {
		driver += " (software)"
	}
	ready := time.Now()
	var test trial
	for !bool(C.WindowShouldClose()) {
		elapsed := time.Since(ready).Seconds()
		w, h := int(C.GetScreenWidth()), int(C.GetScreenHeight())
		right := w - 398
		shape, track := rect(32, 92, right-52, h-194), rect(right+16, 350, 334, h-474)
		C.BeginDrawing()
		C.ClearBackground(base)
		label("Orbit Lab", 32, 24, 40, ink)
		label("GO   /   NATIVE", 246, 38, 18, accent)
		action := "Run all tests"
		if test.start > 0 && !test.done {
			action = "Measuring..."
		}
		if button(w-226, 24, 194, action, C.KEY_T, true) || check && test.start == 0 && elapsed > .3 {
			if test.start == 0 || test.done {
				test = trial{start: elapsed, last: elapsed}
			}
		}
		C.DrawRectangleRounded(shape, .05, 8, tile)
		C.DrawRectangleRounded(rect(right, 92, 366, 180), .12, 8, tile)
		C.DrawRectangleRounded(rect(right, 292, 366, h-394), .09, 8, tile)
		label("TALLY", right+20, 112, 18, muted)
		label(fmt.Sprintf("%d / %d", t.count, t.limit), right+20, 140, 44, ink)
		if button(right+20, 204, 102, "Add", C.KEY_RIGHT, false) {
			t.add()
		}
		if button(right+132, 204, 102, "Undo", C.KEY_LEFT, false) {
			t.undo()
		}
		if button(right+244, 204, 102, "Reset", C.KEY_R, false) {
			t.reset()
		}
		label("MOTION", right+20, 314, 18, muted)
		p := motion(elapsed)
		C.DrawTexture(texture, C.int(track.x+(track.width-64)*C.float(p.x)), C.int(track.y+(track.height-64)*C.float(p.y)), C.Color{255, 255, 255, 255})
		scale := float32(C.GetRenderWidth()) / float32(w)
		view := [3]float32{float32(shape.x+shape.width/2) * scale, (float32(h) - float32(shape.y+shape.height/2)) * scale,
			min(float32(shape.width), float32(shape.height)) * .27 * scale}
		pose := [2]float32{p.angle, p.morph}
		C.SetShaderValue(shader, viewport, unsafe.Pointer(&view[0]), C.SHADER_UNIFORM_VEC3)
		C.SetShaderValue(shader, movement, unsafe.Pointer(&pose[0]), C.SHADER_UNIFORM_VEC2)
		C.BeginShaderMode(shader)
		C.DrawRectangleRec(shape, ink)
		C.EndShaderMode()
		test.measure(elapsed, shape, track)
		label(fmt.Sprintf("MORPH   %.0f%%", 100*p.morph), 52, 114, 18, accent)
		label(fmt.Sprintf("%.1f s   /   %d FPS", elapsed, int(C.GetFPS())), 52, h-146, 20, muted)
		label("OpenGL    "+driver, 32, h-76, 18, muted)
		if test.done {
			label(test.summary, 32, h-43, 20, ink)
			label(fmt.Sprintf("%d passed   %d failed   0 untested", test.passed, 4-test.passed), right, h-43, 20, accent)
		} else {
			label("Right to add    Left to undo    R to reset    T to test", 32, h-43, 20, ink)
			label("0 passed   0 failed   4 untested", right, h-43, 20, muted)
		}
		C.EndDrawing()
		if check && test.done {
			break
		}
	}
	if check && (!test.done || test.passed != 4) {
		return errors.New("graphics checks failed or interrupted")
	}
	return nil
}

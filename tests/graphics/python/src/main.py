"""Orbit Lab desktop entry point."""

from collections import deque
from time import perf_counter

import pygame as pg

from graphics import Renderer
from model import load_limit, motion, timing, update


def checks(limit, planet, start, middle):
    shape, image = start
    next_shape, next_image = middle
    return {
        "tally": update(0, "undo", limit) == 0 and update(limit, "add", limit) == limit
        and update(update(0, "add", limit), "reset", limit) == 0,
        "image decode": planet.get_size() == (72, 56) and planet.get_at((36, 28)).a > 0,
        "geometry": shape != next_shape and len(set(shape)) > 32,
        "image motion": image != next_image and len(set(image)) > 32,
    }


def main():
    before = perf_counter()
    limit = load_limit()
    pg.display.init()
    pg.font.init()
    pg.display.gl_set_attribute(pg.GL_CONTEXT_MAJOR_VERSION, 3)
    pg.display.gl_set_attribute(pg.GL_CONTEXT_MINOR_VERSION, 3)
    pg.display.gl_set_attribute(pg.GL_CONTEXT_PROFILE_MASK, pg.GL_CONTEXT_PROFILE_CORE)
    pg.display.gl_set_attribute(pg.GL_DEPTH_SIZE, 24)
    pg.display.set_mode((1120, 760), pg.OPENGL | pg.DOUBLEBUF | pg.RESIZABLE)
    window = pg.Window.from_display_module()
    window.minimum_size = (800, 600)
    pg.display.set_caption("Orbit Lab")
    renderer = Renderer()
    renderer.layout(window.size)
    count = 0
    clock = pg.time.Clock()
    recent = deque(maxlen=150)
    samples = []
    testing = None
    status = "Ready    /    Right to add, Left to undo, R to reset"
    passed = True
    stats = None
    keys = {pg.K_RIGHT: "add", pg.K_LEFT: "undo", pg.K_r: "reset", pg.K_RETURN: "run"}
    start = previous = perf_counter()
    print(f"Python / OpenGL / {renderer.name} / setup {(start - before) * 1000:.1f} ms", flush=True)

    while True:
        now = perf_counter()
        if window.size != renderer.ui.get_size():
            renderer.layout(window.size)
            if testing is not None:
                testing = now
                samples.clear()
        for event in pg.event.get():
            if event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
                return
            action = None
            if event.type == pg.KEYDOWN:
                action = keys.get(event.key)
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                action = next((name for name, rect in renderer.buttons.items() if rect.collidepoint(event.pos)), None)
            if action == "run":
                testing = now
                samples.clear()
                stats = None
                passed = True
            elif action:
                count = update(count, action, limit)

        interval = 1000 * (now - previous)
        previous = now
        if interval > 0:
            recent.append(interval)
        if testing is not None:
            duration = now - testing
            status = f"Testing animation    /    {duration:.1f} of 6 seconds"
            if duration > 0:
                samples.append(interval)
        renderer.draw(motion(now - start), count, now - start, stats or timing(recent), status, passed)

        if testing is not None:
            if duration == 0:
                first = renderer.capture()
                middle = None
            elif duration >= 1.5 and middle is None:
                middle = renderer.capture()
            if duration >= 6:
                answers = checks(limit, renderer.planet, first, middle)
                failures = [name for name, ok in answers.items() if not ok]
                passed = not failures
                stats = timing(samples)
                status = f"{sum(answers.values())} passed    {len(failures)} failed    2 untested"
                status += "    /    " + (", ".join(failures) if failures else "Physical GPU and audio untested")
                print(status, answers, f"{len(samples)} frames / {stats[0]:.1f} FPS / "
                      f"median {stats[1]:.1f} ms / p95 {stats[2]:.1f} ms", flush=True)
                testing = None

        pg.display.flip()
        clock.tick(120)


if __name__ == "__main__":
    try:
        main()
    finally:
        pg.quit()

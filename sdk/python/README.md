# Python

Shared renderer.

[Standalone test project](../../tests/apps/python/README.md) · [EWZ instructions](../conformance/README.md)

ExeWiz currently supplies the window and draws the scene. The language project handles the counter, network request and media transform.

Graphics trial to investigate with [raylib](https://github.com/electronstudio/raylib-python-cffi). The binding and target support still need verification.

The app must own the draw loop, update the cube-to-sphere shader, move a texture, handle input and report frame times. Check audio, a local HTTP response, saved state and a missing asset after moving the EWZ to a clean directory.

[SDK inventory and criteria](../README.md)

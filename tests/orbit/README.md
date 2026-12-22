# Orbit Lab

Orbit Lab uses one C++17 model to drive a rotating cube that rounds into a sphere, a moving image and a counter. Select **Run all tests** to measure a six-second cycle. Desktop and Android also run local checks for calculations, storage, loopback networking and other parts of the 83-case catalog. Review the blocked and pending rows before interpreting the result. The iOS project still runs the four smoke checks for the model, timing, shape and moving image.

Keep this directory together. Build from a clean copy with the normal tools for your platform.

| Platform | Build instructions | Native graphics |
| --- | --- | --- |
| Linux, macOS, Windows | [CMake project](desktop/README.md) | OpenGL via raylib |
| Android | [Gradle and NDK project](android/README.md) | OpenGL ES |
| iOS | [Xcode project](ios/README.md) | Metal |

The three front ends use the same files in `core/`. These handle settings, tally bounds, animation, frame measurements and the decision for each check. Platform code owns the window or activity, input, asset access and pixel readback. A software graphics driver can validate drawing behavior. Use real hardware to compare performance.

Run the portable model tests from this directory with a C++17 compiler.

```sh
c++ -std=c++17 -Wall -Wextra core/model.cpp core/test.cpp -o orbit-test
./orbit-test
```

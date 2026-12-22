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

## Local HTTPS

Desktop and Android build [Mbed TLS 3.6.8](https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-3.6.8) from its hash-checked release archive. The N07 check creates temporary certificate authorities and server keys in memory. It connects only to IPv4 loopback, with the intended DNS name or IP literal set on the TLS client. Both valid peers must return the expected HTTP response. Expired leaves, unknown roots and mismatched names must each produce the specific verification error for both identities. The system trust store stays unchanged. These fixed time fixtures require a device clock between 2021 and 2049.

## Streaming and local messages

Run N10 to check a fragmented WebSocket message, a server event split inside a UTF-8 character and a local binary frame. Windows uses a local named pipe. Linux, macOS and Android use a Unix socket pair. The reader checks the message length, the embedded zero byte, the final byte and the end of the stream.

For a separate desktop test, run `ctest --test-dir build -C Release -V -R '^orbit_ipc_test$'` from the directory where you created the build folder. Four workers open independent channels. The test rejects all five incomplete prefixes, a reversed length, a changed payload and an extra byte, then sends a valid frame again.

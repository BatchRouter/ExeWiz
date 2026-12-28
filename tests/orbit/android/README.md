# Orbit Lab for Android

The Android activity provides touch controls and a GLSurfaceView. Native C++ loads settings, updates the tally, moves the planet, renders the shape with OpenGL ES 3 and measures frame intervals. Android decodes the bundled PNG. The manifest requests INTERNET for local network tests. These connect to loopback addresses on the device.

## Build and launch

Use JDK 17, Gradle 8.9 and Android SDK 35. These commands assume the SDK command-line tools, platform tools and Gradle are on PATH and a device or emulator is connected. The debug APK includes arm64-v8a and x86_64.

```sh
sdkmanager "platforms;android-35" "build-tools;34.0.0" "ndk;27.0.12077973" "cmake;3.22.1"
gradle --no-daemon :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n org.orbitlab.android/.MainActivity
```

Tap Add, Undo or Reset. Changes are stored in the activity's private preferences and restored at launch. Right, Left and R do the same on a keyboard. Edit `app/src/main/assets/limit.txt` before rebuilding to change the maximum (1–999). Back or Escape closes the app.

The Android build downloads [LodePNG](https://github.com/lvandeve/lodepng/tree/95678a980e3f3d5633fa4a58a8d3e7b3854d64ee) by Lode Vandevenne through CMake. CMake verifies the pinned archive digest. G06 uses it to retain RGB values at every alpha level, including zero. The normal scene uses Android’s bitmap decoder.

G09 uses the same PNG, BMP, GIF and QOI fixtures as the desktop app. CMake downloads two headers from raylib 6.2 and verifies each SHA-256 digest. The native test checks the raw RGBA samples before Android can premultiply alpha. The scene still uses BitmapFactory, with a dimension check before decoding. The decoder notices ship in `assets/image-licenses.txt`.

## Test

Run the portable C++ model tests on a development machine.

```sh
c++ -std=c++17 ../core/test.cpp ../core/model.cpp -o /tmp/orbit-model
/tmp/orbit-model
```

Tap Run all tests, press T or start the same check from a terminal.

```sh
adb shell am start -S -W -n org.orbitlab.android/.MainActivity --ez selfTest true
adb logcat -s OrbitLab:I
```

Wait for a new `ORBIT_LAB_RESULT status=PASS` or `status=FAIL` entry from the current launch. The window stays open. The four checks cover the model, rotating shape, moving image and frame intervals. The app samples three frames over a run of at least six seconds and reports median and p95 intervals in milliseconds. Use a physical device for hardware results. This log entry covers the four smoke checks. Tap Results to inspect or export the separate 83-case report. Pending or blocked cases still need more work. For a debug build, collect the last report with the following command.

```sh
adb exec-out run-as org.orbitlab.android cat files/orbit-results.json > catalog.json
```

For a serial comparison, save the first report, then run a fresh process with one worker.

```sh
adb shell am start -S -W -n org.orbitlab.android/.MainActivity --ez selfTest true --ei jobs 1
```

Wait for the new process to log `ORBIT_SUITE_EXPORTED` before copying its report as `serial.json`. The app accepts limits from 1 to 8. Omit the extra for automatic scheduling. Compare the 83 case IDs and statuses, then inspect `parallel` and `graphics` for the worker counters, GL driver, frame intervals in milliseconds and three pairs of pixel signatures. The slow-frame count uses a reference budget of 1/60 second, independent of the display refresh rate.

G10 draws two different 7 × 5 textures through the planet shader into an RGBA8 framebuffer. It checks all four channels against the expected flipped rows. The second image must differ from the contents before the second draw. A software renderer can verify the GLES calls. Physical GPU qualification remains separate.

## Exercise touch, keyboard and reopening

Use an empty emulator. The first phase changes the saved tally, checks focus, starts a measurement and cancels it. The second phase checks that a new process restores 2. The test APK is separate from the application.

```sh
gradle --no-daemon :app:assembleDebug :app:assembleDebugAndroidTest
adb install app/build/outputs/apk/debug/app-debug.apk
adb install app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell am instrument -w -e phase controls org.orbitlab.android.test/org.orbitlab.android.OrbitInteraction
adb shell am force-stop org.orbitlab.android
adb shell am instrument -w -e phase reopen org.orbitlab.android.test/org.orbitlab.android.OrbitInteraction
```

Check for an explicit pass for each phase, different process IDs and `INSTRUMENTATION_CODE: -1`. The two screenshots are stored as `files/controls.png` and `files/reopen.png` in the debug application. Pull them with `adb exec-out run-as org.orbitlab.android cat files/controls.png > controls.png` and the equivalent command for reopen.

The native build also compiles SQLite 3.55.0 from the archive pinned in `core/sqlite.cmake`. S10 tests archive compression and corruption, two simultaneous database connections, migration, rollback, locking and partial reads in app-private storage. It does not kill a process on Android.


## Native library checks

The APK includes `liborbit.so` and `liborbit_extension.so` for each configured architecture. B09 loads the C extension from the app's native library namespace, calls between C and C++ and checks a retained callback on a joined worker. B10 tests exception cleanup, retry, generated templates, dynamic types and asynchronous ownership. Both run in the full catalog. Check the exported rows on the device ABI you actually ran.

## Independent HTTPS tests

The debug variant provides a JNI entry point for the instrumentation APK. Its `https` phase calls the same C++ TLS client as the catalog. The controller supplies an ephemeral loopback port, the name or IP to verify and a public test CA certificate. It never supplies a private key. The host server records whether an HTTP request arrived after the handshake. The response includes the ABI compiled into the loaded native library.

Use a disposable emulator for these checks. Only the debug probe connects to the emulator’s fixed host-loopback alias at `10.0.2.2`. ADB starts the trial and returns its result. The host server listens only on `127.0.0.1`. The instrumentation leaves the activity closed during the exchange. No launch intent, device trust changes or public listener are required. The release variant excludes the JNI entry point and Java wrapper.

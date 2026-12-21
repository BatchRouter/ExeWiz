# Orbit Lab for Android

The Android activity provides touch controls and a GLSurfaceView. Native C++ loads settings, updates the tally, moves the planet, renders the shape with OpenGL ES 3 and measures frame intervals. Android decodes the bundled PNG. The app needs no permissions or network access.

## Build and launch

Use JDK 17, Gradle 8.9 and Android SDK 35. These commands assume the SDK command-line tools, platform tools and Gradle are on PATH and a device or emulator is connected. The debug APK includes arm64-v8a and x86_64.

```sh
sdkmanager "platforms;android-35" "build-tools;34.0.0" "ndk;27.0.12077973" "cmake;3.22.1"
gradle --no-daemon :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n org.orbitlab.android/.MainActivity
```

Tap Add, Undo or Reset. Right, Left and R do the same on a keyboard. Edit `app/src/main/assets/limit.txt` before rebuilding to change the maximum (1–999). Back or Escape closes the app.

## Test

Run the portable C++ model tests on a development machine.

```sh
c++ -std=c++17 -Iapp/src/main/cpp tests/model.cpp app/src/main/cpp/model.cpp -o /tmp/orbit-model
/tmp/orbit-model
```

Tap Run all tests, press T or start the same check from a terminal.

```sh
adb shell am start -S -W -n org.orbitlab.android/.MainActivity --ez selfTest true
adb logcat -s OrbitLab:I
```

Wait for a new `ORBIT_LAB_RESULT status=PASS` or `status=FAIL` entry from the current launch. The window stays open. The four checks cover the model, rotating shape, moving image and frame intervals. The app samples three frames over a run of at least six seconds and reports median and p95 intervals in milliseconds. Use a physical device for hardware results. These checks do not test sound, networking or installation.

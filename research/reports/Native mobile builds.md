# Can one EWZ install natively on Android and iOS?

An EWZ can carry the source for both applications. Build each application ahead of time, then give the operating system its normal signed package. There is no single ARM64 executable that either phone can install just by changing the extension. Android and iOS use different binary layouts, system APIs, signatures and distribution mechanisms. A successful simulator run also leaves device-specific questions open.

## What runs on each device

* **Android** runs the Orbit Lab renderer, animation, measurements and model as C++ machine code in an ELF shared library built by the NDK. Android framework code hosts the activity and touch UI. The ARM64 build targets phones. The x86-64 build allows testing on a separate emulator. See [NDK concepts](https://developer.android.com/ndk/guides/concepts) and [Android ABIs](https://developer.android.com/ndk/guides/abis).
* **iOS** uses Swift, UIKit and Metal. Xcode builds an ARM64 Mach-O executable for iPhone and a separate simulator app. The simulator binary has a different platform marker even on an ARM64 Mac. The unsigned device build is useful for inspection. Installation requires the appropriate signing and provisioning through Xcode or a distribution channel. See [Apple code signing](https://support.apple.com/guide/security/app-code-signing-process-sec7c917bf14/web) and [Xcode distribution](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).

Each application is an ordinary development project. Both contain their own shaders, model, input handling and assets. Their only shared contract is observable behavior. No web view, WebAssembly module, desktop executable or external rendering process participates in these two builds.

## Installation and updates

Android requires a [signed APK](https://developer.android.com/studio/publish/app-signing). A developer can install a debug APK on a test device. Public releases need a separate release signing process. Google Play's [device and network abuse policy](https://support.google.com/googleplay/android-developer/answer/16559646?hl=en) restricts downloading executable code outside Play. On iOS [App Review guideline 2.5.2](https://developer.apple.com/app-store/review/guidelines/#software-requirements) restricts downloading or executing code that changes app functionality. The design assumes ordinary app distribution without special entitlements or an educational exception.

For a future tap-to-open experience, use an authenticated catalog to link a reviewed EWZ identity to an existing store listing or a signed test build. Show publisher, application identity, version and destination before leaving the viewer. Keep developer keys outside the source archive. A viewer may read inert metadata or documents. It must never treat an imported command or library as trusted executable code. That viewer and catalog are proposals.

## Reproduce the comparison

Use a clean checkout, Python 3.10 or later and the development CLI. Read the [Android project](../../tests/mobile/android/README.md) or [iOS project](../../tests/mobile/ios/README.md) for ordinary toolchain requirements. Treat all build scripts as code with your account's permissions. Review sources and dependencies before running them.

```sh
cargo build --locked --no-default-features --bin ewiz
python3 scripts/mobile.py android tests/build/Android --ewiz "$PWD/target/debug/ewiz"
python3 scripts/mobile.py ios tests/build/iOS --ewiz "$PWD/target/debug/ewiz"
```

Run Android on a host with Gradle, a JDK, the Android SDK, NDK, CMake and apksigner. Run iOS on a Mac with Xcode and Metal tools. Each command needs a new output directory. Add `--device emulator-5554` or `--device <simulator-UDID>` to test an empty, running virtual device. This installs the test application and removes it between attempts. The script refuses to replace an existing copy. Both builds use the same commands and the source inventory must match byte for byte.

To rebuild just the package, add `--package /path/to/OrbitMobile.ewz --sha256 <reviewed-digest>`. The runner checks the digest and source inventory before invoking a separate local recipe. A digest only identifies bytes. It does not establish who wrote them or make a project safe. The experiment has no sandbox.

## What counts as evidence

1. Build directly from a relocated, clean copy. Inspect the APK signature and both ELF machine types, or the iPhone Mach-O platform and CPU. Keep the unsigned iPhone app separate from simulator products.
2. Launch on a fresh virtual device. Record the six-second in-app test, measured frames, counter behavior, shader and moving image, timing percentiles and a screenshot. A missing, failed or stale report cannot pass.
3. Build the unchanged source package, repeat the same checks and compare the file digests and in-app results. Compare package hashes across hosts. Keep screenshots for visual review. Never infer physical GPU performance from virtual graphics.
4. Before a phone release, sign and install on real ARM64 devices. Verify first launch, relaunch after force quit, touch accuracy, safe areas, orientation, background and resume, surface recreation, interruptions, accessibility, offline use, upgrade and removal. Repeat under thermal and memory pressure and record model, OS, graphics driver and refresh rate. Audio, networking and the rest of the [platform catalog](EWZ%20platform%20qualification.md) need their own evidence.

The [mobile workflow](../../.github/workflows/mobile.yml) produces per-host build and virtual-device evidence. These projects do not imply that the other desktop apps or all SDK languages already run on phones.

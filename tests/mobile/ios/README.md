# Orbit Lab for iOS

Open OrbitLab.xcodeproj in Xcode and run the OrbitLab scheme on a Metal-capable iPhone or iPad simulator running iOS 16 or newer. Xcode must have its Metal compiler and a simulator runtime installed. Device builds require your own development team and signing setup.

The upper panel uses a Metal fragment shader to shade a rotating cube as its corners round into a sphere. The lower panel samples a PNG loaded from the app bundle. Tap Add, Undo or Reset to change the tally. The maximum comes from limit.txt in the bundle.

**Run all tests** checks the tally, settings, animation formulas and changes in two regions of the rendered Metal texture. The app reads back two frames and records at least six seconds of draw intervals. These five checks exclude device audio and installation tests. Simulator timings describe that simulator session.

## Simulator run

Start one simulator, then run these commands from this folder. Omit the final argument on the launch command to open the app without starting the checks.

    xcodebuild -project OrbitLab.xcodeproj -scheme OrbitLab -configuration Debug \
      -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
      -derivedDataPath "$PWD/build" CODE_SIGNING_ALLOWED=NO build
    xcrun simctl install booted build/Build/Products/Debug-iphonesimulator/OrbitLab.app
    xcrun simctl launch --terminate-running-process booted org.orbitlab.ios --self-test

Once the on-screen results appear, read the report from the app's data container.

    data=$(xcrun simctl get_app_container booted org.orbitlab.ios data)
    cat "$data/Documents/orbit-results.json"

A complete pass has five true checks, zero failures, zero untested checks and at least six seconds of samples. Results include the Metal device name, execution environment, FPS, median, p95 and raw intervals in milliseconds. Startup clears any previous report. An error on screen or a missing report requires investigation.

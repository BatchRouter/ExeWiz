# Orbit Lab for iOS

Keep this directory next to [the C++17 core](../core/model.hpp). Open OrbitLab.xcodeproj and run the OrbitLab scheme on a Metal-capable iPhone or iPad simulator running iOS 16 or newer. Xcode needs its Metal compiler and a simulator runtime. Device builds require your own development team and signing setup.

The C++ model parses the bundled tally limit, responds to Add, Undo and Reset, and computes the pose and image position. An Objective-C++ bridge passes those values to UIKit and Metal. The upper panel shows the rotating shape. The lower panel displays the bundled PNG.

**Run all tests** starts the shared six-second C++ trial. It checks the model and frame timing, then compares three Metal readbacks in each panel to detect a frozen shape or image. Simulator timings describe that simulator session. These four checks exclude device audio and installation tests.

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

A complete pass has four true checks, zero failures, zero untested checks and at least six seconds of samples. The report includes the Metal device name, execution environment, FPS, frame count, median, p95 and sorted intervals in milliseconds. Startup clears any previous report. An error on screen or a missing report requires investigation.

## Bridge test

This test exercises the bridge and core with synthetic BGRA data, including padded rows and a deliberately frozen image. It runs without a simulator and does not check the Metal shader.

    mkdir -p build
    c++ -std=c++17 -x c++ OrbitLab/OrbitBridge.mm ../core/model.cpp tests/bridge.cpp -o build/bridge
    ./build/bridge

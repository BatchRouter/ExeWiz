package org.orbitlab.android;

// Debug-only entry point for the separate instrumentation APK. The production
// activity never accepts a peer, port or trust anchor from launch arguments.
public final class HttpsProbe {
    static { System.loadLibrary("orbit"); }
    private HttpsProbe() {}
    public static native String exchange(int port, String identity, byte[] authority);
}

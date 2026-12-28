#include "tls.hpp"
#include <jni.h>
#include <exception>

extern "C" JNIEXPORT jstring JNICALL
Java_org_orbitlab_android_HttpsProbe_exchange(JNIEnv* env, jclass, jint port,
                                              jstring identity, jbyteArray authority) {
    if (!identity || !authority || port < 1 || port > 65535) return nullptr;
    const auto n = env->GetArrayLength(authority);
    if (n < 1 || n > 4096 || env->GetStringUTFLength(identity) > 253) return nullptr;
    jbyte ca[4096];
    env->GetByteArrayRegion(authority, 0, n, ca);
    if (env->ExceptionCheck()) return nullptr;
    const auto* host = env->GetStringUTFChars(identity, nullptr);
    if (!host) return nullptr;
    jstring reply = nullptr;
    try {
        const auto verdict = orbit::probeHttps(static_cast<std::uint16_t>(port), host,
                std::string_view(reinterpret_cast<const char*>(ca), n));
#if defined(__x86_64__)
        const char* abi = "x86_64";
#elif defined(__aarch64__)
        const char* abi = "arm64-v8a";
#else
#error "Add the new ABI to the native HTTPS evidence contract"
#endif
        reply = env->NewStringUTF((abi + std::string("/") + verdict).c_str());
    } catch (const std::exception& error) {
        env->ThrowNew(env->FindClass("java/io/IOException"), error.what());
    }
    env->ReleaseStringUTFChars(identity, host);
    return reply;
}

# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

# Minification is disabled in the release build type; these rules keep the
# kotlinx.serialization reflective-free pipeline intact if R8 is ever enabled.

# ---- kotlinx.serialization (official rules) ----
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt

-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}

-keep,includedescriptorclasses class com.canforge.app.**$$serializer { *; }
-keepclassmembers class com.canforge.app.** {
    *** Companion;
}
-keepclasseswithmembers class com.canforge.app.** {
    kotlinx.serialization.KSerializer serializer(...);
}

# ---- Retrofit / OkHttp ----
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn retrofit2.**

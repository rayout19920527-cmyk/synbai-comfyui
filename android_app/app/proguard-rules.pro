# kotlinx.serialization + Retrofit 用の R8 保持ルール
-keepattributes *Annotation*, InnerClasses, Signature, EnclosingMethod
-dontnote kotlinx.serialization.AnnotationsKt

-keep,includedescriptorclasses class jp.synbai.h3.api.**$$serializer { *; }
-keepclassmembers class jp.synbai.h3.api.** {
    *** Companion;
}
-keepclasseswithmembers class jp.synbai.h3.api.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep class jp.synbai.h3.api.** { *; }
-keep class jp.synbai.h3.ServerProfile { *; }
-keep class jp.synbai.h3.ServerProfile$$serializer { *; }

# Retrofit
-keepattributes RuntimeVisibleAnnotations, RuntimeVisibleParameterAnnotations
-keepclassmembers,allowshrinking,allowobfuscation interface * {
    @retrofit2.http.* <methods>;
}
-dontwarn org.codehaus.mojo.animal_sniffer.IgnoreJRERequirement
-dontwarn javax.annotation.**
-dontwarn kotlin.Unit
-dontwarn retrofit2.KotlinExtensions
-dontwarn retrofit2.KotlinExtensions$*
-if interface * { @retrofit2.http.* <methods>; }
-keep,allowobfuscation interface <1>
-if interface * { @retrofit2.http.* <methods>; }
-keep,allowobfuscation interface * extends <1>
-keep,allowobfuscation,allowshrinking class kotlin.coroutines.Continuation
-if interface * { @retrofit2.http.* public *** *(...); }
-keep,allowoptimization,allowshrinking,allowobfuscation class <3>
-keep,allowobfuscation,allowshrinking class retrofit2.Response

# OkHttp
-dontwarn okhttp3.**
-dontwarn okio.**

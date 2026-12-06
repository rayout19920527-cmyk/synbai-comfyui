package jp.synbai.h3.api

import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalSerializationApi::class)
val H3Json: Json = Json {
    ignoreUnknownKeys = true
    encodeDefaults = true
    explicitNulls = false
}

/**
 * サーバー 1 接続ぶんの HTTP クライアント。
 * 16MP PNG のダウンロードや参照画像アップロードが Colab トンネル越しに完了するよう
 * read/write タイムアウトを 180 秒確保している。
 */
class H3Client(rawBaseUrl: String, val token: String) {
    val baseUrl: String = rawBaseUrl.trim().trimEnd('/')

    init {
        require(baseUrl.startsWith("http://") || baseUrl.startsWith("https://")) {
            "URL は http:// または https:// で始めてください: $rawBaseUrl"
        }
    }

    val okHttp: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(180, TimeUnit.SECONDS)
        .writeTimeout(180, TimeUnit.SECONDS)
        .addInterceptor { chain ->
            val req = chain.request().newBuilder().apply {
                if (token.isNotBlank()) {
                    header("Authorization", "Bearer $token")
                }
            }.build()
            chain.proceed(req)
        }
        .build()

    val api: H3Api = Retrofit.Builder()
        .baseUrl("$baseUrl/")
        .client(okHttp)
        .addConverterFactory(H3Json.asConverterFactory("application/json; charset=UTF8".toMediaType()))
        .build()
        .create(H3Api::class.java)

    /** サーバー相対パスを絶対 URL へ変換する。すでに絶対 URL ならそのまま返す。 */
    fun absolute(path: String): String {
        if (path.startsWith("http://") || path.startsWith("https://")) return path
        return "$baseUrl/${path.trimStart('/')}"
    }

    companion object {
        fun parseError(raw: String?): ApiError {
            if (raw.isNullOrBlank()) return ApiError(error = "エラー詳細なし")
            return try {
                H3Json.decodeFromString(ApiError.serializer(), raw)
            } catch (_: Exception) {
                ApiError(error = raw.take(240))
            }
        }

        fun filePart(name: String, bytes: ByteArray, mime: String): MultipartBody.Part {
            val mt = mime.toMediaTypeOrNull() ?: "application/octet-stream".toMediaType()
            val body = bytes.toRequestBody(mt)
            return MultipartBody.Part.createFormData("file", name, body)
        }
    }
}

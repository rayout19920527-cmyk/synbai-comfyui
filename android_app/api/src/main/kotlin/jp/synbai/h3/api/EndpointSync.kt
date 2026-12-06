package jp.synbai.h3.api

import kotlinx.serialization.Serializable
import okhttp3.OkHttpClient
import okhttp3.Request
import java.security.MessageDigest
import java.util.Base64
import java.util.concurrent.TimeUnit
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/**
 * Google Drive 暗号化ポインタ (`endpoint.enc`) を取得・復号して
 * Colab トンネルの最新 URL を自動追従するためのユーティリティ。
 *
 * - ポインタ中身は既存 H3_APP_TOKEN 由来の鍵で AES-256-GCM 暗号化されている
 * - トークン自体はポインタに含めない（復号鍵・認証専用）
 */
object EndpointSync {
    const val DEFAULT_COLAB_SYNC_URL: String =
        "https://drive.google.com/uc?export=download&id=1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy"

    private const val DOMAIN_PREFIX = "synbai-endpoint-v1:"
    private val AAD_BYTES = "synbai-endpoint-v1".toByteArray(Charsets.UTF_8)

    private val DRIVE_FILE_D_RE = Regex("""https?://drive\.google\.com/file/d/([A-Za-z0-9_-]{15,80})""")
    private val DRIVE_ID_PARAM_RE = Regex("""[?&]id=([A-Za-z0-9_-]{15,80})""")
    private val RAW_DRIVE_ID_RE = Regex("""^[A-Za-z0-9_-]{20,80}$""")

    @Serializable
    data class EncryptedEnvelope(
        val v: Int = 1,
        val alg: String = "",
        val nonce: String = "",
        val ct: String = "",
        val status: String = "",
    )

    @Serializable
    data class SyncedEndpoint(
        val v: Int = 1,
        val url: String,
        val fp: String = "",
        val updated_at: Long = 0L,
        val backend: String = "",
    )

    /** Google Drive 共有リンク / File ID / 生 URL をダウンロード可能 URL へ正規化する。 */
    fun normalizeSyncUrl(raw: String): String {
        val s = raw.trim().replace("\n", "").replace("\r", "")
        if (s.isEmpty()) return ""
        if (RAW_DRIVE_ID_RE.matches(s)) {
            return "https://drive.google.com/uc?export=download&id=$s"
        }
        DRIVE_FILE_D_RE.find(s)?.groupValues?.getOrNull(1)?.let { id ->
            return "https://drive.google.com/uc?export=download&id=$id"
        }
        if ("drive.google.com" in s) {
            DRIVE_ID_PARAM_RE.find(s)?.groupValues?.getOrNull(1)?.let { id ->
                return "https://drive.google.com/uc?export=download&id=$id"
            }
        }
        return s
    }

    fun tokenFingerprint(token: String): String {
        val t = token.trim()
        if (t.isEmpty()) return ""
        val digest = MessageDigest.getInstance("SHA-256").digest(t.toByteArray(Charsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }.take(10)
    }

    private fun deriveKey(token: String): SecretKeySpec {
        val t = token.trim()
        require(t.isNotEmpty()) { "トークンが未設定のため復号できません" }
        val hash = MessageDigest.getInstance("SHA-256")
            .digest((DOMAIN_PREFIX + t).toByteArray(Charsets.UTF_8))
        return SecretKeySpec(hash, "AES")
    }

    /** Python `encrypt_endpoint_payload()` の出力 JSON を復号・検証する。 */
    fun decryptEndpoint(token: String, rawJson: String): SyncedEndpoint {
        val trimmed = rawJson.trim()
        require(trimmed.startsWith("{")) {
            "同期ポインタが JSON ではありません（Drive 共有設定を確認してください）"
        }
        val env = H3Json.decodeFromString(EncryptedEnvelope.serializer(), trimmed)
        if (env.status == "init" && env.ct.isBlank()) {
            throw IllegalStateException("Colab 起動セルがまだ 1 回も URL を書き込んでいません（セル 3 を実行してください）")
        }
        require(env.alg == "AES-256-GCM" && env.nonce.isNotBlank() && env.ct.isNotBlank()) {
            "暗号化エンドポイント形式ではありません"
        }
        val nonce = Base64.getDecoder().decode(env.nonce)
        val ct = Base64.getDecoder().decode(env.ct)
        require(nonce.size == 12 && ct.size > 16) { "暗号化データが破損しています" }

        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, deriveKey(token), GCMParameterSpec(128, nonce))
        cipher.updateAAD(AAD_BYTES)
        val plainBytes = try {
            cipher.doFinal(ct)
        } catch (e: Exception) {
            throw IllegalStateException("復号失敗（トークン不一致またはデータ改ざん）", e)
        }
        val payload = H3Json.decodeFromString(SyncedEndpoint.serializer(), String(plainBytes, Charsets.UTF_8))
        val cleanUrl = payload.url.trim().trimEnd('/')
        require(cleanUrl.startsWith("https://") || cleanUrl.startsWith("http://")) {
            "復号された URL が不正です"
        }
        if (payload.fp.isNotBlank()) {
            val expected = tokenFingerprint(token)
            require(payload.fp == expected) { "トークン指紋が一致しません" }
        }
        return payload.copy(url = cleanUrl)
    }

    /** Drive 等から最新の暗号化ポインタを取得して復号する（ブロッキング、IO スレッドで呼ぶこと）。 */
    fun fetchSyncedEndpoint(rawSyncUrl: String, token: String): SyncedEndpoint {
        val base = normalizeSyncUrl(rawSyncUrl)
        require(base.startsWith("https://") || base.startsWith("http://")) {
            "同期 URL が不正です"
        }
        val sep = if ("?" in base) "&" else "?"
        val reqUrl = "$base${sep}_t=${System.currentTimeMillis()}"
        val client = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .followRedirects(true)
            .followSslRedirects(true)
            .build()
        val req = Request.Builder()
            .url(reqUrl)
            .header("Cache-Control", "no-cache")
            .header("User-Agent", "SYNBAI-H3-Colab/2.5")
            .build()
        client.newCall(req).execute().use { resp ->
            if (!resp.isSuccessful) {
                throw IllegalStateException("同期ポインタ取得失敗 (HTTP ${resp.code})")
            }
            val body = resp.body?.string() ?: throw IllegalStateException("同期ポインタが空です")
            return decryptEndpoint(token, body)
        }
    }
}

package jp.synbai.h3

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import jp.synbai.h3.api.EndpointSync
import jp.synbai.h3.api.H3Json
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

private val Context.h3DataStore by preferencesDataStore(name = "synbai_h3_prefs")

@Serializable
data class ServerProfile(
    val name: String,
    val baseUrl: String,
    val kind: String,
    val token: String,
    val syncUrl: String = "",
    val autoSync: Boolean = true,
) {
    /** 自動同期に使う実効 URL。Colab 枠は未入力でも既定 Drive ポインタを自動適用する。 */
    fun effectiveSyncUrl(): String {
        val custom = EndpointSync.normalizeSyncUrl(syncUrl)
        if (custom.isNotBlank()) return custom
        return if (kind == "colab" || name == "Colab") EndpointSync.DEFAULT_COLAB_SYNC_URL else ""
    }
}

/**
 * AndroidKeyStore (AES-256-GCM) でトークンを暗号化・復号する。
 * 端末固有の KeyStore 不具合が起きてもアプリを落とさずフォールバックする。
 */
private object TokenVault {
    private const val ALIAS = "synbai_h3_token_key_v1"
    private const val PREFIX = "enc1:"

    private fun secretKey(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(
                ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return gen.generateKey()
    }

    fun encrypt(plain: String): String {
        if (plain.isBlank()) return ""
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, secretKey())
            val iv = cipher.iv
            val ct = cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
            val combined = ByteArray(iv.size + ct.size)
            System.arraycopy(iv, 0, combined, 0, iv.size)
            System.arraycopy(ct, 0, combined, iv.size, ct.size)
            PREFIX + Base64.encodeToString(combined, Base64.NO_WRAP)
        } catch (_: Exception) {
            plain
        }
    }

    fun decrypt(stored: String): String {
        if (stored.isBlank()) return ""
        if (!stored.startsWith(PREFIX)) return stored
        return try {
            val combined = Base64.decode(stored.removePrefix(PREFIX), Base64.NO_WRAP)
            if (combined.size <= 12) return ""
            val iv = combined.copyOfRange(0, 12)
            val ct = combined.copyOfRange(12, combined.size)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, secretKey(), GCMParameterSpec(128, iv))
            String(cipher.doFinal(ct), Charsets.UTF_8)
        } catch (_: Exception) {
            ""
        }
    }
}

/** サーバープロファイル一覧・選択中サーバー・効果音設定を永続化する。 */
class SettingsStore(private val context: Context) {
    private val keyProfiles = stringPreferencesKey("profiles_json")
    private val keyActive = stringPreferencesKey("active_name")
    private val keySfx = booleanPreferencesKey("sfx_enabled")

    val profiles: Flow<List<ServerProfile>> = context.h3DataStore.data.map { prefs ->
        val raw = prefs[keyProfiles] ?: return@map emptyList()
        try {
            H3Json.decodeFromString(ListSerializer(ServerProfile.serializer()), raw)
                .map { it.copy(token = TokenVault.decrypt(it.token)) }
        } catch (_: Exception) {
            emptyList()
        }
    }

    val activeName: Flow<String> = context.h3DataStore.data.map { prefs ->
        prefs[keyActive] ?: ""
    }

    val activeProfile: Flow<ServerProfile?> = context.h3DataStore.data.map { prefs ->
        val act = prefs[keyActive] ?: return@map null
        val raw = prefs[keyProfiles] ?: return@map null
        try {
            val list = H3Json.decodeFromString(ListSerializer(ServerProfile.serializer()), raw)
            list.firstOrNull { it.name == act }?.let { it.copy(token = TokenVault.decrypt(it.token)) }
        } catch (_: Exception) {
            null
        }
    }

    val sfxEnabled: Flow<Boolean> = context.h3DataStore.data.map { prefs ->
        prefs[keySfx] ?: true
    }

    suspend fun saveProfiles(list: List<ServerProfile>, active: String) {
        val encrypted = list.map { it.copy(token = TokenVault.encrypt(it.token)) }
        val encoded = H3Json.encodeToString(ListSerializer(ServerProfile.serializer()), encrypted)
        context.h3DataStore.edit { prefs ->
            prefs[keyProfiles] = encoded
            prefs[keyActive] = active
        }
    }

    /** 指定プロファイルの baseUrl のみを原子的に差し替える（トークンや他プロファイルは保持）。 */
    suspend fun updateProfileBaseUrl(profileName: String, newBaseUrl: String): ServerProfile? {
        var updatedProfile: ServerProfile? = null
        context.h3DataStore.edit { prefs ->
            val raw = prefs[keyProfiles] ?: return@edit
            val list = try {
                H3Json.decodeFromString(ListSerializer(ServerProfile.serializer()), raw)
                    .map { it.copy(token = TokenVault.decrypt(it.token)) }
            } catch (_: Exception) {
                return@edit
            }
            val next = list.map { p ->
                if (p.name == profileName) {
                    p.copy(baseUrl = newBaseUrl.trim().trimEnd('/')).also { updatedProfile = it }
                } else {
                    p
                }
            }
            if (updatedProfile != null) {
                val encrypted = next.map { it.copy(token = TokenVault.encrypt(it.token)) }
                prefs[keyProfiles] = H3Json.encodeToString(ListSerializer(ServerProfile.serializer()), encrypted)
            }
        }
        return updatedProfile
    }

    suspend fun setSfx(on: Boolean) {
        context.h3DataStore.edit { prefs ->
            prefs[keySfx] = on
        }
    }
}

package jp.synbai.h3

import android.app.Application
import coil.ImageLoader
import jp.synbai.h3.api.EndpointSync
import jp.synbai.h3.api.H3Client
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

data class SyncResult(
    val updated: Boolean,
    val url: String? = null,
    val message: String,
    val error: Boolean = false,
)

/**
 * アプリ共通の接続クライアント・設定ストア・認証付き ImageLoader を保持する。
 * DI フレームワークは使わず Application 経由で単純に共有する。
 */
class H3App : Application() {
    lateinit var settings: SettingsStore
        private set

    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val lock = Any()
    private val syncMutex = Mutex()
    private val initialLoaded = CompletableDeferred<Unit>()
    @Volatile private var lastAutoSyncMs: Long = 0L
    @Volatile private var cachedProfile: ServerProfile? = null
    @Volatile private var cachedClient: H3Client? = null
    @Volatile private var cachedLoaderClient: H3Client? = null
    @Volatile private var cachedLoader: ImageLoader? = null

    override fun onCreate() {
        super.onCreate()
        settings = SettingsStore(this)
        appScope.launch {
            var didBootSync = false
            settings.activeProfile.collect { prof ->
                clientFor(prof)
                if (!initialLoaded.isCompleted) initialLoaded.complete(Unit)
                if (!didBootSync && prof != null && prof.autoSync && prof.token.isNotBlank() && prof.effectiveSyncUrl().isNotBlank()) {
                    didBootSync = true
                    launch { runCatching { tryAutoSyncEndpoint(force = false) } }
                }
            }
        }
    }

    /**
     * Google Drive の暗号化ポインタ (`endpoint.enc`) から最新 Colab URL を自動同期する。
     * - `!force` の場合は 15 秒クールダウンで連続通信を抑止
     * - URL が変わったときだけ保存・クライアント再構築を行う
     */
    suspend fun tryAutoSyncEndpoint(
        force: Boolean = false,
        overrideProfile: ServerProfile? = null,
    ): SyncResult = syncMutex.withLock {
        val now = System.currentTimeMillis()
        if (!force && now - lastAutoSyncMs < 15_000L) {
            return SyncResult(false, null, "クールダウン中")
        }
        val prof = overrideProfile ?: runCatching { settings.activeProfile.first() }.getOrNull()
            ?: return SyncResult(false, null, "サーバー未設定", error = true)
        if (!force && !prof.autoSync) {
            return SyncResult(false, null, "自動同期は OFF です")
        }
        if (prof.token.isBlank()) {
            return SyncResult(false, null, "初回のみペアリング URL でトークンを取り込んでください", error = true)
        }
        val syncUrl = prof.effectiveSyncUrl()
        if (syncUrl.isBlank()) {
            return SyncResult(false, null, "同期 URL が未設定です", error = true)
        }
        lastAutoSyncMs = now
        return try {
            val ep = withContext(Dispatchers.IO) {
                EndpointSync.fetchSyncedEndpoint(syncUrl, prof.token)
            }
            val cur = prof.baseUrl.trim().trimEnd('/')
            if (ep.url == cur) {
                SyncResult(false, ep.url, "すでに最新 URL です (${ep.url})")
            } else {
                val saved = settings.updateProfileBaseUrl(prof.name, ep.url) ?: prof.copy(baseUrl = ep.url)
                synchronized(lock) {
                    cachedLoaderClient = null
                    cachedLoader = null
                }
                clientFor(saved)
                SyncResult(true, ep.url, "最新 URL へ自動同期しました (${ep.url})")
            }
        } catch (e: Exception) {
            SyncResult(false, null, "URL 同期失敗: ${e.message?.take(140)}", error = true)
        }
    }

    fun client(): H3Client? = cachedClient

    /** 初回 DataStore 読み込み完了を待ってから現在クライアントを返す（起動直後の偽未設定エラー防止）。 */
    suspend fun ensureClient(): H3Client? {
        if (!initialLoaded.isCompleted) {
            runCatching {
                val prof = settings.activeProfile.first()
                clientFor(prof)
            }
            if (!initialLoaded.isCompleted) initialLoaded.complete(Unit)
        }
        return cachedClient
    }

    fun clientFor(profile: ServerProfile?): H3Client? {
        if (profile == null || profile.baseUrl.isBlank()) {
            synchronized(lock) {
                cachedProfile = null
                cachedClient = null
            }
            return null
        }
        synchronized(lock) {
            if (cachedProfile == profile && cachedClient != null) {
                return cachedClient
            }
            val next = try {
                H3Client(profile.baseUrl, profile.token)
            } catch (_: Exception) {
                null
            }
            cachedProfile = profile
            cachedClient = next
            return next
        }
    }

    fun invalidateClient() {
        synchronized(lock) {
            cachedProfile = null
            cachedClient = null
            cachedLoaderClient = null
            cachedLoader = null
        }
    }

    /** Authorization ヘッダ付きの OkHttpClient を使う Coil ImageLoader を返す。 */
    fun imageLoader(client: H3Client): ImageLoader {
        synchronized(lock) {
            if (cachedLoaderClient === client && cachedLoader != null) {
                return cachedLoader!!
            }
            val loader = ImageLoader.Builder(this)
                .okHttpClient(client.okHttp)
                .crossfade(false)
                .build()
            cachedLoaderClient = client
            cachedLoader = loader
            return loader
        }
    }

    companion object {
        fun of(app: Application): H3App = app as H3App
    }
}

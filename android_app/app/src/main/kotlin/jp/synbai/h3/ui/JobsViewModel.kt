package jp.synbai.h3.ui

import android.app.Application
import android.content.ContentValues
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import jp.synbai.h3.H3App
import jp.synbai.h3.ServerProfile
import jp.synbai.h3.api.Asset
import jp.synbai.h3.api.Capabilities
import jp.synbai.h3.api.H3Client
import jp.synbai.h3.api.Health
import jp.synbai.h3.api.Job
import jp.synbai.h3.api.JobCreate
import jp.synbai.h3.api.PreviewRequest
import jp.synbai.h3.api.PreviewResponse
import jp.synbai.h3.ui.theme.Sfx
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Request

/**
 * ジョブ一覧・サーバー状態・投入。Phase 1 はポーリング（実行中ジョブがあれば 3 秒、無ければ 15 秒）。
 * WebSocket はトンネル越しで落ちやすいので、ポーリングが常に土台。WS は Phase 6 で上乗せする。
 */
class JobsViewModel(app: Application) : AndroidViewModel(app) {
    val app: H3App = H3App.of(app)
    private val h3: H3App get() = this.app
    val settings get() = h3.settings

    private val _jobs = MutableStateFlow<List<Job>>(emptyList())
    val jobs: StateFlow<List<Job>> = _jobs.asStateFlow()
    private val _health = MutableStateFlow<Health?>(null)
    val health: StateFlow<Health?> = _health.asStateFlow()
    private val _caps = MutableStateFlow<Capabilities?>(null)
    val caps: StateFlow<Capabilities?> = _caps.asStateFlow()
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()
    private val _profile = MutableStateFlow<ServerProfile?>(null)
    val profile: StateFlow<ServerProfile?> = _profile.asStateFlow()

    fun client(): H3Client? = h3.client()

    /** 前回見た状態（遷移検出用: done→CLEAR 音 / failed→GAME OVER 音を 1 回だけ鳴らす） */
    private val lastState = HashMap<String, String>()

    private fun detectTransitions(list: List<Job>) {
        for (j in list) {
            val prev = lastState[j.id]
            if (prev != null && prev != j.state) {
                when (j.state) {
                    "done" -> Sfx.clear()
                    "failed" -> Sfx.gameover()
                }
            }
            lastState[j.id] = j.state
        }
    }

    init {
        viewModelScope.launch {
            settings.sfxEnabled.collect { Sfx.enabled = it }
        }
        viewModelScope.launch {
            while (true) {
                try { refresh() } catch (e: Exception) { _error.value = "更新に失敗: ${e.message?.take(120)}" }
                val active = _jobs.value.any { it.isActive }
                delay(if (active) 3_000 else 15_000)
            }
        }
    }

    suspend fun refresh() {
        // ここで例外を出すとポーリングのループごと死ぬので、設定読みも含めて必ず握る
        val prof = try { settings.activeProfile.first() } catch (e: Exception) { null }
        _profile.value = prof
        var c = h3.clientFor(prof) ?: run { _error.value = "サーバー未設定（設定タブで URL とトークンを入れてください）"; return }
        try {
            _health.value = c.api.health()
            if (_caps.value == null) _caps.value = c.api.capabilities()
            val list = c.api.jobs(limit = 100)
            detectTransitions(list)
            _jobs.value = list
            _error.value = null
        } catch (e: Exception) {
            // Colab 再起動等で URL が変わっていた場合、Drive ポインタから自動追従して即リトライ
            val sr = runCatching { h3.tryAutoSyncEndpoint(force = false) }.getOrNull()
            if (sr != null && sr.updated) {
                val updatedProf = runCatching { settings.activeProfile.first() }.getOrNull()
                _profile.value = updatedProf
                val nextClient = h3.clientFor(updatedProf)
                if (nextClient != null) {
                    try {
                        _health.value = nextClient.api.health()
                        _caps.value = nextClient.api.capabilities()
                        val list = nextClient.api.jobs(limit = 100)
                        detectTransitions(list)
                        _jobs.value = list
                        _error.value = null
                        return
                    } catch (e2: Exception) {
                        _error.value = "自動同期後の接続に失敗: ${e2.message?.take(120)}"
                        return
                    }
                }
            }
            _error.value = "接続できません: ${e.message?.take(120)}"
        }
    }

    fun refreshNow() = viewModelScope.launch { refresh() }

    fun job(id: String): Job? = _jobs.value.firstOrNull { it.id == id }

    suspend fun uploadAsset(name: String, bytes: ByteArray, mime: String): Asset {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        return c.api.uploadAsset(H3Client.filePart(name, bytes, mime))
    }

    suspend fun preview(req: PreviewRequest): PreviewResponse {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        return c.api.preview(req)
    }

    /** 投入。サーバーの 400/501 は本文のエラー文をそのまま投げる（黙って失敗にしない）。 */
    suspend fun submit(req: JobCreate): Job {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        val r = c.api.createJob(req)
        if (!r.isSuccessful) {
            val err = H3Client.parseError(r.errorBody()?.string())
            throw IllegalStateException("HTTP ${r.code()}: ${err.message()}")
        }
        val job = r.body()!!
        lastState[job.id] = job.state
        _jobs.value = listOf(job) + _jobs.value
        return job
    }

    fun cancel(id: String) = viewModelScope.launch {
        runCatching { client()?.api?.cancel(id) }
        refresh()
    }

    fun delete(id: String) = viewModelScope.launch {
        runCatching { client()?.api?.delete(id) }
        refresh()
    }

    /** 動画を Movies/SynbaiH3 に保存する（MediaStore・ストレージ権限不要）。戻り値は保存先 Uri。 */
    suspend fun saveVideoToGallery(job: Job): Uri = withContext(Dispatchers.IO) {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        val url = c.absolute(job.result?.video_url ?: throw IllegalStateException("動画がありません"))
        val resolver = getApplication<Application>().contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Video.Media.DISPLAY_NAME, "h3_${job.id}.mp4")
            put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
            put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/SynbaiH3")
            put(MediaStore.Video.Media.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values)
            ?: throw IllegalStateException("MediaStore に作れません")
        try {
            c.okHttp.newCall(Request.Builder().url(url).build()).execute().use { resp ->
                if (!resp.isSuccessful) throw IllegalStateException("HTTP ${resp.code}")
                resolver.openOutputStream(uri)!!.use { out -> resp.body!!.byteStream().copyTo(out) }
            }
            values.clear(); values.put(MediaStore.Video.Media.IS_PENDING, 0)
            resolver.update(uri, values, null, null)
        } catch (e: Exception) {
            resolver.delete(uri, null, null)
            throw e
        }
        return@withContext uri
    }

    /** 画像ジョブの原寸 PNG 列を Pictures/SynbaiH3 にまとめて保存する。 */
    suspend fun saveImagesToGallery(paths: List<String>, prefix: String): Pair<Int, Int> = withContext(Dispatchers.IO) {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        val resolver = getApplication<Application>().contentResolver
        val ts = java.text.SimpleDateFormat("yyyyMMdd_HHmmss", java.util.Locale.US).format(java.util.Date())
        var ok = 0
        var ng = 0
        paths.forEachIndexed { idx, p ->
            val url = c.absolute(p)
            val values = ContentValues().apply {
                put(MediaStore.Images.Media.DISPLAY_NAME, "${prefix}_${ts}_%03d.png".format(idx + 1))
                put(MediaStore.Images.Media.MIME_TYPE, "image/png")
                put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/SynbaiH3")
                put(MediaStore.Images.Media.IS_PENDING, 1)
            }
            val uri = resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
            if (uri == null) {
                ng++; return@forEachIndexed
            }
            try {
                c.okHttp.newCall(Request.Builder().url(url).build()).execute().use { resp ->
                    if (!resp.isSuccessful) throw IllegalStateException("HTTP ${resp.code}")
                    resolver.openOutputStream(uri)!!.use { out -> resp.body!!.byteStream().copyTo(out) }
                }
                values.clear(); values.put(MediaStore.Images.Media.IS_PENDING, 0)
                resolver.update(uri, values, null, null)
                ok++
            } catch (_: Exception) {
                resolver.delete(uri, null, null)
                ng++
            }
        }
        ok to ng
    }
}

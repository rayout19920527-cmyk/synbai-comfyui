package jp.synbai.h3.ui

import android.app.Application
import android.content.ContentValues
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import jp.synbai.h3.H3App
import jp.synbai.h3.api.Asset
import jp.synbai.h3.api.H3Client
import jp.synbai.h3.api.ImageCaps
import jp.synbai.h3.api.Job
import jp.synbai.h3.api.JobCreate
import jp.synbai.h3.api.JobImages
import jp.synbai.h3.api.Krea2AlbumRequest
import jp.synbai.h3.api.Krea2ChatHistory
import jp.synbai.h3.api.Krea2ChatMessage
import jp.synbai.h3.api.Krea2ChatRequest
import jp.synbai.h3.api.Krea2Checkpoint
import jp.synbai.h3.api.Krea2CheckpointPut
import jp.synbai.h3.api.Krea2EnginePut
import jp.synbai.h3.api.Krea2FinalizeResult
import jp.synbai.h3.api.Krea2Llm
import jp.synbai.h3.api.Krea2LlmPut
import jp.synbai.h3.api.Krea2LoraItem
import jp.synbai.h3.api.Krea2Loras
import jp.synbai.h3.api.Krea2LorasPut
import jp.synbai.h3.api.Krea2Review
import jp.synbai.h3.api.Krea2Scenes
import jp.synbai.h3.api.Krea2ScenesPost
import jp.synbai.h3.api.Krea2Tuning
import jp.synbai.h3.api.Krea2TuningPut
import jp.synbai.h3.api.Krea2VerdictRequest
import jp.synbai.h3.ui.theme.Sfx
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Request
import retrofit2.Response

/**
 * IMAGE タブ（H3-Image / Krea2 画像レーン）。会話 / 検品 / 設定の 3 画面が共有して使う。
 *
 * ポーリングは会話画面が開いている間だけ（watchChat / stopWatchChat）。
 * WebSocket の chat.message も同じ内容を流すが、トンネル越しで落ちやすいのでポーリングを土台にする。
 */
class ImageViewModel(app: Application) : AndroidViewModel(app) {
    val app: H3App = H3App.of(app)

    fun client(): H3Client? = app.client()

    private val _caps = MutableStateFlow<ImageCaps?>(null)
    val caps: StateFlow<ImageCaps?> = _caps.asStateFlow()
    private val _messages = MutableStateFlow<List<Krea2ChatMessage>>(emptyList())
    val messages: StateFlow<List<Krea2ChatMessage>> = _messages.asStateFlow()
    /** 会話ターン（＝生成を含む）が動いているか。サーバーの busy をそのまま持つ。 */
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy.asStateFlow()
    private val _review = MutableStateFlow<Krea2Review?>(null)
    val review: StateFlow<Krea2Review?> = _review.asStateFlow()
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()
    /** 操作結果の 1 行（適用したチューニング値・保存枚数など）。成功も失敗もここに出す。 */
    private val _note = MutableStateFlow<String?>(null)
    val note: StateFlow<String?> = _note.asStateFlow()
    private val _sending = MutableStateFlow(false)
    val sending: StateFlow<Boolean> = _sending.asStateFlow()

    // フォームから投げたバッチジョブ（会話レーンとは別。こちらは検品キューに入らない）
    private val _job = MutableStateFlow<Job?>(null)
    val job: StateFlow<Job?> = _job.asStateFlow()
    private val _jobImages = MutableStateFlow<JobImages?>(null)
    val jobImages: StateFlow<JobImages?> = _jobImages.asStateFlow()

    // 設定画面
    private val _tuning = MutableStateFlow<Krea2Tuning?>(null)
    val tuning: StateFlow<Krea2Tuning?> = _tuning.asStateFlow()
    private val _ckpt = MutableStateFlow<Krea2Checkpoint?>(null)
    val ckpt: StateFlow<Krea2Checkpoint?> = _ckpt.asStateFlow()
    private val _loras = MutableStateFlow<Krea2Loras?>(null)
    val loras: StateFlow<Krea2Loras?> = _loras.asStateFlow()
    private val _scenes = MutableStateFlow<Krea2Scenes?>(null)
    val scenes: StateFlow<Krea2Scenes?> = _scenes.asStateFlow()
    private val _llm = MutableStateFlow<Krea2Llm?>(null)
    val llm: StateFlow<Krea2Llm?> = _llm.asStateFlow()

    fun clearNote() { _note.value = null }

    /** 接続先サーバーを切り替えた際にキャッシュをリセットする。 */
    fun onProfileChanged() {
        _caps.value = null
        _messages.value = emptyList()
        _review.value = null
        _tuning.value = null
        _ckpt.value = null
        _loras.value = null
        _scenes.value = null
        _llm.value = null
        _error.value = null
        _note.value = null
    }

    private fun fail(prefix: String, e: Exception) {
        _error.value = "$prefix: ${e.message?.take(140)}"
    }

    /** POST/PUT の Response をほどく。サーバーの 400/409 は本文のエラー文をそのまま投げる。 */
    private fun <T> unwrap(r: Response<T>): T {
        if (!r.isSuccessful) {
            val e = H3Client.parseError(r.errorBody()?.string())
            throw IllegalStateException("HTTP ${r.code()}: ${e.message()}")
        }
        return r.body()!!
    }

    // ---- 会話 ----------------------------------------------------------------------
    private var watchJob: kotlinx.coroutines.Job? = null

    /** 会話画面が開いている間だけ回す。ターン実行中は 2 秒・待機中は 10 秒。 */
    fun watchChat() {
        if (watchJob?.isActive == true) return
        watchJob = viewModelScope.launch {
            while (true) {
                val c = app.ensureClient()
                if (c == null) {
                    _error.value = "サーバー未設定（設定タブで Colab ペアリング URL を入れてください）"
                    delay(5_000); continue
                }
                try {
                    if (_caps.value == null) _caps.value = c.api.capabilities().image
                    if (_llm.value == null) runCatching { c.api.krea2Llm() }.getOrNull()?.let { _llm.value = it }
                    val h: Krea2ChatHistory = c.api.krea2ChatHistory(60)
                    // 送信直後の楽観表示より、サーバーの履歴が正
                    _messages.value = h.messages
                    val wasBusy = _busy.value
                    _busy.value = h.busy
                    if (wasBusy && !h.busy) Sfx.clear()
                    _review.value = c.api.krea2Review()
                    _error.value = null
                } catch (e: kotlinx.coroutines.CancellationException) {
                    throw e
                } catch (e: Exception) {
                    val sr = runCatching { app.tryAutoSyncEndpoint(force = false) }.getOrNull()
                    if (sr != null && sr.updated) {
                        _caps.value = null
                        _llm.value = null
                        _error.value = null
                        _note.value = "Colab の最新 URL に自動再接続しました"
                        delay(500)
                        continue
                    }
                    fail("接続できません", e)
                }
                refreshJob()
                val active = _busy.value || _job.value?.isActive == true
                delay(if (active) 2_000 else 10_000)
            }
        }
    }

    fun stopWatchChat() {
        watchJob?.cancel()
        watchJob = null
    }

    fun send(text: String, imageAsset: String? = null) = viewModelScope.launch {
        val c = client() ?: run { _error.value = "サーバー未設定"; return@launch }
        _sending.value = true
        try {
            unwrap(c.api.krea2Chat(Krea2ChatRequest(text = text, image_asset = imageAsset)))
            _busy.value = true
            _error.value = null
            // サーバー履歴に載るまでのラグを埋める（次のポーリングで本物に置き換わる）
            _messages.value = _messages.value + Krea2ChatMessage(role = "user", text = text)
        } catch (e: Exception) {
            Sfx.gameover()
            fail("送信できません（409 なら前のターンがまだ動いています）", e)
        } finally {
            _sending.value = false
        }
    }

    fun stopChat() = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            c.api.krea2ChatStop()
            Sfx.abort()
            _note.value = "中断を要求しました（生成済みぶんは残ります）"
        } catch (e: Exception) { fail("中断できません", e) }
    }

    fun resetChat() = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            c.api.krea2ChatReset()
            _messages.value = emptyList()
            _note.value = "会話履歴をリセットしました"
        } catch (e: Exception) { fail("リセットできません", e) }
    }

    suspend fun uploadAsset(name: String, bytes: ByteArray, mime: String): Asset {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        return c.api.uploadAsset(H3Client.filePart(name, bytes, mime))
    }

    // ---- フォームからのバッチ投入 -----------------------------------------------------
    fun submitImage(req: JobCreate) = viewModelScope.launch {
        val c = client() ?: run { _error.value = "サーバー未設定"; return@launch }
        try {
            val j = unwrap(c.api.createJob(req))
            _job.value = j
            _jobImages.value = null
            _error.value = null
            _note.value = "投入しました: ${j.id}"
        } catch (e: Exception) {
            Sfx.gameover()
            fail("投入失敗", e)
        }
    }

    private suspend fun refreshJob() {
        val cur = _job.value ?: return
        if (cur.isTerminal && (_jobImages.value != null || cur.state != "done")) return
        val c = client() ?: return
        try {
            val j = c.api.job(cur.id)
            _job.value = j
            if (j.state == "done") _jobImages.value = c.api.jobImages(j.id)
        } catch (_: Exception) {
            // ジョブ取得の失敗で会話のポーリングを止めない
        }
    }

    fun clearJob() { _job.value = null; _jobImages.value = null }

    fun cancelJob() = viewModelScope.launch {
        val id = _job.value?.id ?: return@launch
        runCatching { client()?.api?.cancel(id) }
        refreshJob()
    }

    // ---- 検品 ----------------------------------------------------------------------
    fun loadReview() = viewModelScope.launch {
        val c = app.ensureClient() ?: run { _error.value = "サーバー未設定"; return@launch }
        try {
            _review.value = c.api.krea2Review()
            _error.value = null
        } catch (e: Exception) { fail("検品キューを取れません", e) }
    }

    /** 判定を 1 件送る。戻り値は残り枚数。 */
    suspend fun verdict(sid: String, verdict: String): Int {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        return unwrap(c.api.krea2Verdict(Krea2VerdictRequest(sid = sid, verdict = verdict))).remaining
    }

    suspend fun finalizeReview(album: String?): Krea2FinalizeResult {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        val out = c.api.krea2Finalize(Krea2AlbumRequest(album = album?.ifBlank { null }))
        _review.value = c.api.krea2Review()
        return out
    }

    fun cancelReview() = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            c.api.krea2CancelReview()
            _review.value = c.api.krea2Review()
            _note.value = "検品セッションを破棄しました"
        } catch (e: Exception) { fail("破棄できません", e) }
    }

    // ---- 設定（チューニング / checkpoint / LoRA / シチュ）--------------------------------
    fun loadSettings() = viewModelScope.launch {
        val c = app.ensureClient() ?: run { _error.value = "サーバー未設定"; return@launch }
        try {
            _caps.value = c.api.capabilities().image
            runCatching { c.api.krea2Llm() }.getOrNull()?.let { _llm.value = it }
            _tuning.value = c.api.krea2Tuning()
            _ckpt.value = c.api.krea2Checkpoint()
            _loras.value = c.api.krea2Loras()
            _scenes.value = c.api.krea2Scenes()
            _error.value = null
        } catch (e: Exception) { fail("設定を取れません", e) }
    }

    /** 会話 LLM モデル（Grok / Hermes / Skyfall / 無料枠）を切り替える。 */
    fun setLlm(model: String) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PutLlm(Krea2LlmPut(model = model)))
            _llm.value = r
            _error.value = null
            val lbl = r.presets.firstOrNull { it.id == r.current }?.label ?: r.current
            _note.value = if (r.has_key) {
                "会話 LLM を $lbl に切り替えました"
            } else {
                "会話 LLM を $lbl に切り替えましたが、OpenRouter API キーが未設定です"
            }
            Sfx.tick()
        } catch (e: Exception) {
            Sfx.gameover()
            fail("LLM を切り替えられません", e)
        }
    }

    /** OpenRouter API キーをサーバーの非公開 app_data へ永続保存して即時反映する。 */
    fun saveLlmApiKey(apiKey: String) = viewModelScope.launch {
        val k = apiKey.trim()
        if (k.isEmpty()) {
            _error.value = "OpenRouter API キーを入力してください"
            return@launch
        }
        val c = client() ?: run { _error.value = "サーバー未設定"; return@launch }
        try {
            val curModel = _llm.value?.current ?: ""
            val r = unwrap(c.api.krea2PutLlm(Krea2LlmPut(model = curModel, openrouter_api_key = k)))
            _llm.value = r
            _error.value = null
            _note.value = "OpenRouter API キーを保存しました（次回以降も自動引き継ぎされます）"
            Sfx.clear()
        } catch (e: Exception) {
            Sfx.gameover()
            fail("API キーを保存できません", e)
        }
    }

    /** 統合サーバーで画像エンジン（h3_image / krea2）を切り替え、capabilities と設定一式を同期する。 */
    fun setEngine(engine: String) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PutEngine(Krea2EnginePut(engine = engine)))
            _caps.value = c.api.capabilities().image
            _tuning.value = c.api.krea2Tuning()
            _ckpt.value = c.api.krea2Checkpoint()
            _loras.value = c.api.krea2Loras()
            _error.value = null
            val label = if (r.current == "krea2") "KREA2" else "H3 IMAGE"
            _note.value = "画像エンジンを $label に切り替えました"
            Sfx.tick()
        } catch (e: Exception) {
            Sfx.gameover()
            fail("エンジンを切り替えられません", e)
        }
    }

    /** applied はクランプ後の実値が入った日本語文。要求値と違うことがあるのでそのまま出す。 */
    fun setTuning(key: String, value: Double) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PutTuning(Krea2TuningPut(set = mapOf(key to value))))
            _tuning.value = c.api.krea2Tuning()
            _note.value = (r.applied[key] ?: r.errors.firstOrNull() ?: "$key を更新しました")
        } catch (e: Exception) { fail("チューニングを変えられません", e) }
    }

    fun resetTuning() = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            unwrap(c.api.krea2PutTuning(Krea2TuningPut(reset = true)))
            _tuning.value = c.api.krea2Tuning()
            _note.value = "チューニングを既定に戻しました"
        } catch (e: Exception) { fail("戻せません", e) }
    }

    /** name=null で既定のチェックポイントに戻す。 */
    fun setCheckpoint(name: String?) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PutCheckpoint(Krea2CheckpointPut(name = name)))
            _ckpt.value = c.api.krea2Checkpoint()
            _note.value = "チェックポイント: ${r.current}"
        } catch (e: Exception) { fail("切り替えられません", e) }
    }

    /** stack の並び順がそのまま LoRA チェーンの順番。 */
    fun putLoras(stack: List<Krea2LoraItem>) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PutLoras(Krea2LorasPut(stack = stack)))
            _loras.value = c.api.krea2Loras()
            _note.value = if (r.missing.isEmpty()) "LoRA を ${r.stack.size} 本に更新しました"
            else "見つからない LoRA を飛ばしました: ${r.missing.joinToString(", ").take(120)}"
        } catch (e: Exception) { fail("LoRA を更新できません", e) }
    }

    fun clearLoras() = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            c.api.krea2ClearLoras()
            _loras.value = c.api.krea2Loras()
            _note.value = "LoRA を全部外しました"
        } catch (e: Exception) { fail("外せません", e) }
    }

    fun addScenes(lines: List<String>) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PostScenes(Krea2ScenesPost(scenes = lines)))
            _scenes.value = c.api.krea2Scenes()
            _note.value = "シチュを ${r.added} 件足しました（未使用 ${r.unused} / 全 ${r.total}）"
        } catch (e: Exception) { fail("追加できません", e) }
    }

    /** all=false は使用済みフラグだけリセット。all=true は種のシチュに戻す。 */
    fun resetScenes(all: Boolean) = viewModelScope.launch {
        val c = client() ?: return@launch
        try {
            val r = unwrap(c.api.krea2PostScenes(Krea2ScenesPost(reset = true, all = all)))
            _scenes.value = c.api.krea2Scenes()
            _note.value = if (all) "シチュを種に戻しました（全 ${r.total}）" else "使用済みをリセットしました（未使用 ${r.unused}）"
        } catch (e: Exception) { fail("リセットできません", e) }
    }

    // ---- 端末へ保存（Pictures/SynbaiH3）-------------------------------------------------
    /**
     * サーバーの画像 URL を 1 枚ダウンロードして MediaStore に入れる。
     * 動画の saveVideoToGallery と同じ作法（IS_PENDING → 書き込み → 解除、失敗なら行ごと削除）。
     */
    suspend fun savePngToGallery(path: String, displayName: String): Uri = withContext(Dispatchers.IO) {
        val c = client() ?: throw IllegalStateException("サーバー未設定")
        val url = c.absolute(path)
        val resolver = getApplication<Application>().contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, displayName)
            put(MediaStore.Images.Media.MIME_TYPE, "image/png")
            put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/SynbaiH3")
            put(MediaStore.Images.Media.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
            ?: throw IllegalStateException("MediaStore に作れません")
        try {
            c.okHttp.newCall(Request.Builder().url(url).build()).execute().use { resp ->
                if (!resp.isSuccessful) throw IllegalStateException("HTTP ${resp.code}")
                resolver.openOutputStream(uri)!!.use { out -> resp.body!!.byteStream().copyTo(out) }
            }
            values.clear(); values.put(MediaStore.Images.Media.IS_PENDING, 0)
            resolver.update(uri, values, null, null)
        } catch (e: Exception) {
            resolver.delete(uri, null, null)
            throw e
        }
        uri
    }

    /**
     * まとめて保存する。1 枚ずつ try で囲み、途中で失敗しても残りを続ける（成功数, 失敗数）。
     * 1 回に 100〜200 枚作るレーンなので、**呼ぶ側が保存対象を絞ってから**渡すこと。
     */
    suspend fun saveManyToGallery(paths: List<String>, prefix: String): Pair<Int, Int> {
        var ok = 0
        var ng = 0
        val ts = java.text.SimpleDateFormat("yyyyMMdd_HHmmss", java.util.Locale.US).format(java.util.Date())
        paths.forEachIndexed { i, p ->
            try {
                savePngToGallery(p, "${prefix}_${ts}_%03d.png".format(i + 1))
                ok++
            } catch (_: Exception) {
                ng++
            }
        }
        _note.value = "端末に $ok 枚保存しました → Pictures/SynbaiH3" + (if (ng > 0) "（失敗 $ng）" else "")
        return ok to ng
    }
}

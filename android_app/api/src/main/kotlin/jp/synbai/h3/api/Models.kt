package jp.synbai.h3.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull

/*
 * サーバー契約（h3_server/models.py）の Kotlin 側。
 * フィールド名はサーバーの JSON と同じ snake_case をそのまま使う（変換層を挟まない＝ズレの温床を作らない）。
 * 未知のキーは無視する（Json { ignoreUnknownKeys = true }）ので、サーバー側の追加は壊さない。
 */

@Serializable
data class Dialogue(
    val speaker: String = "S1",
    val text_ja: String,
    val voice: String = "",
    val lang: String = "Japanese",
)

@Serializable
data class SigmaShift(val video: Double? = null, val audio: Double? = null)

@Serializable
data class LoraRef(val file: String, val strength: Double = 1.0)

@Serializable
data class Refs(
    val images: List<String> = emptyList(),
    val motion_video: String? = null,
    val voice_audio: String? = null,
)

@Serializable
data class Finishing(
    val vfi: Boolean? = null,
    val loudnorm: Boolean? = null,
    val mosaic: Boolean? = null,
    val grain: Boolean? = null,
)

@Serializable
data class GenParams(
    val prompt: String = "",
    val dialogue: Dialogue? = null,
    val act: String? = null,
    val intensity: String? = null,
    val camera: String = "fixed",
    val seconds: Double = 5.0,
    val res: String? = null,
    val megapixels: Double? = null,
    val seed: Long = -1,
    val steps: Int? = null,
    val turbo: Boolean? = null,
    val sigma_shift: SigmaShift? = null,
    val loras: List<LoraRef>? = null,
    val image_asset: String? = null,
    val refs: Refs? = null,
    val prompts: List<String> = emptyList(),
    val clip_seconds: Double = 15.0,
    val mode: String = "chain",
    val session: String? = null,
    // image（Krea2 レーン）。既定値はサーバー側 GenParams と同じにしてある＝
    // encodeDefaults=true で動画ジョブにも一緒に乗るが、サーバーの既定と一致するので挙動は変わらない。
    val count: Int = 1,
    val scene_type: String = "solo",
    val prompt_pool: List<String> = emptyList(),
    val count_per_prompt: Int = 0,
    // ユーザーの生発話。カメラアングル検出と艶語サニタイザの判定にサーバーが使う。
    val user_text: String = "",
    val allow_gloss: Boolean? = null,
    val tuning: Map<String, Double> = emptyMap(),
    val width: Int? = null,
    val height: Int? = null,
    val ckpt: String? = null,
    val negative: String = "",
    val ref_denoise: Double = 0.6,
)

@Serializable
data class JobCreate(
    val kind: String,
    val params: GenParams = GenParams(),
    val finishing: Finishing? = null,
    val label: String = "",
)

@Serializable
data class Progress(
    val pct: Double = 0.0,
    val stage: String = "queued",
    val message: String = "",
    val eta_min: Double = 0.0,
    val elapsed_sec: Double = 0.0,
)

@Serializable
data class JobResult(
    val seed: Long? = null,
    val elapsed: Double? = null,
    val resolution: String? = null,
    val session: String? = null,
    val duration: Double? = null,
    val bytes: Long? = null,
    val clips: List<String> = emptyList(),
    val prompt_submitted: String? = null,
    val video_url: String? = null,
    val poster_url: String? = null,
    // image（Krea2）。images はサーバー内の絶対パスなので public() で URL 列に置き換わる。
    val seeds: List<Long> = emptyList(),
    val failed: Int = 0,
    val notes: List<String> = emptyList(),
    val image_urls: List<String> = emptyList(),
    val thumb_urls: List<String> = emptyList(),
)

@Serializable
data class Job(
    val id: String,
    val kind: String,
    val state: String = "queued",
    val label: String = "",
    val backend: String = "pc",
    val created_at: Double = 0.0,
    val started_at: Double? = null,
    val finished_at: Double? = null,
    val params: GenParams = GenParams(),
    val finishing: Finishing? = null,
    val progress: Progress = Progress(),
    val result: JobResult? = null,
    val error: String? = null,
) {
    val isTerminal: Boolean get() = state == "done" || state == "failed" || state == "cancelled"
    val isActive: Boolean get() = !isTerminal
}

@Serializable
data class Gpu(val name: String? = null, val vram_total_mb: Long? = null, val vram_free_mb: Long? = null)

@Serializable
data class ComfyState(val h3: String = "down", val krea2: String = "n/a")

@Serializable
data class Health(
    val ok: Boolean = false,
    val backend: String = "pc",
    val version: String = "",
    val time: Double = 0.0,
    val gpu: Gpu? = null,
    val comfy: ComfyState = ComfyState(),
    val te_mode: String = "",
    val te_file: String = "",
    val models_missing: List<String> = emptyList(),
    val active_job: String? = null,
    val queue_len: Int = 0,
)

@Serializable
data class ActPreset(val key: String, val ja: String)

@Serializable
data class SecondsRange(val min: Int = 4, val max: Int = 15, val default: Int = 5)

@Serializable
data class Capabilities(
    val kinds: List<String> = emptyList(),
    val resolutions: List<String> = emptyList(),
    val megapixels: List<Double> = emptyList(),
    val acts: List<ActPreset> = emptyList(),
    val intensities: List<String> = emptyList(),
    val cameras: List<String> = emptyList(),
    val seconds: SecondsRange = SecondsRange(),
    val turbo_default: Boolean = false,
    val steps_default: Int = 20,
    val sigma_shift_default: SigmaShift = SigmaShift(),
    val finishing_default: Finishing = Finishing(),
    val features: Map<String, Boolean> = emptyMap(),
    val image: ImageCaps? = null,
)

@Serializable
data class PreviewRequest(
    val prompt: String = "",
    val lane: String = "fl2va",
    val act: String? = null,
    val intensity: String? = null,
    val camera: String = "fixed",
    val dialogue: Dialogue? = null,
    val n_refs: Int = 0,
)

@Serializable
data class PreviewResponse(
    val prompt_in: String = "",
    val prompt_submitted: String = "",
    val warnings: List<String> = emptyList(),
)

@Serializable
data class Asset(
    val id: String,
    val name: String = "",
    val kind: String = "",
    val ext: String = "",
    val bytes: Long = 0,
    val created_at: Double = 0.0,
    val width: Int? = null,
    val height: Int? = null,
    val duration: Double? = null,
)

@Serializable
data class LoraEntry(val file: String, val strength: Double = 1.0, val trigger: String = "")

@Serializable
data class LoraCandidate(
    val file: String,
    val lane_of: String = "any",
    val trigger: String = "",
    val recommended: Double? = null,
)

@Serializable
data class LoraStack(
    val lane: String = "fl2va",
    val stack: List<LoraEntry> = emptyList(),
    val candidates: List<LoraCandidate> = emptyList(),
    val warnings: List<String> = emptyList(),
)

@Serializable
data class LoraStackPut(val stack: List<LoraRef>)

@Serializable
data class CancelResponse(val id: String, val state: String, val job: Job? = null)

@Serializable
data class ApiError(
    val error: String = "",
    val errors: List<String> = emptyList(),
    val detail: String? = null,
    val missing: List<String> = emptyList(),
    @SerialName("supported") val supportedKinds: List<String> = emptyList(),
) {
    fun message(): String = (listOf(error) + errors + listOfNotNull(detail)).filter { it.isNotBlank() }.joinToString("\n")
}

// ---- IMAGE（Krea2 画像レーン）------------------------------------------------------
// 会話・設定・検品は /v1/krea2/*、バッチ生成は kind="image" のジョブ（/v1/jobs）。
// チューニング値は **数値とは限らない**（krea2_scheduler = "simple" のような文字列が混ざる）ので
// effective / defaults / overrides は JsonElement で受け、数値だけ使うときは asDoubles() を通す。

@Serializable
data class ImageSize(val width: Int = 1024, val height: Int = 1536)

/** 画像タブがサーバーに聞く一式（アプリ側に定数を持たせないための情報源）。 */
@Serializable
data class ImageCaps(
    val checkpoints: List<String> = emptyList(),
    val checkpoint_default: String = "",
    val scene_types: List<String> = emptyList(),
    val size_default: ImageSize = ImageSize(),
    val size_max: Int = 2048,
    val count_max: Int = 200,
    val pool_max: Int = 30,
    val tuning_range: Map<String, List<JsonElement>> = emptyMap(),
    val tuning_default: Map<String, JsonElement> = emptyMap(),
    val sampling_presets: Map<String, String> = emptyMap(),
    val sec_per_image: Double = 20.0,
    val engines: List<String> = emptyList(),
    val engine_current: String = "",
)

@Serializable
data class Krea2Engine(
    val ok: Boolean = true,
    val current: String = "",
    val available: List<String> = emptyList(),
)

@Serializable
data class Krea2EnginePut(val engine: String)

@Serializable
data class Krea2LlmPreset(
    val id: String = "",
    val label: String = "",
    val note: String = "",
)

@Serializable
data class Krea2Llm(
    val ok: Boolean = true,
    val current: String = "",
    val free_only: Boolean = false,
    val has_key: Boolean = true,
    val presets: List<Krea2LlmPreset> = emptyList(),
)

@Serializable
data class Krea2LlmPut(
    val model: String = "",
    val openrouter_api_key: String? = null,
)

/** 数値の項目だけ Double で取り出す（文字列の項目は落とす）。 */
fun Map<String, JsonElement>.asDoubles(): Map<String, Double> =
    mapNotNull { (k, v) -> ((v as? JsonPrimitive)?.takeIf { !it.isString }?.doubleOrNull)?.let { k to it } }.toMap()

// チューニングの範囲は [下限, 上限] の 2 要素。
// **整数か小数かに意味がある**（サーバーの _TUNE_RANGE が (0, 1) と (1.0, 2.0) を区別して JSON に出す）。
// 整数なら段階（トグル・ステップ数）、小数なら連続値。List<Double> で受けると区別が消えるので生で持つ。
fun List<JsonElement>.rangeLo(): Double = (getOrNull(0) as? JsonPrimitive)?.doubleOrNull ?: 0.0
fun List<JsonElement>.rangeHi(): Double = (getOrNull(1) as? JsonPrimitive)?.doubleOrNull ?: 1.0

/** 両端とも整数リテラル（"1.0" のように小数点を持たない）なら段階スライダーにしてよい。 */
fun List<JsonElement>.rangeIsInt(): Boolean = size >= 2 && all { e ->
    val p = e as? JsonPrimitive ?: return@all false
    !p.isString && p.doubleOrNull != null && !p.content.contains('.') && !p.content.contains('e', true)
}

@Serializable
data class JobImageItem(val index: Int = 0, val url: String = "", val thumb_url: String = "")

/** GET /v1/jobs/{id}/images */
@Serializable
data class JobImages(
    val job_id: String = "",
    val count: Int = 0,
    val failed: Int = 0,
    val notes: List<String> = emptyList(),
    val seeds: List<Long> = emptyList(),
    val items: List<JobImageItem> = emptyList(),
)

// ---- 会話 --------------------------------------------------------------------------
@Serializable
data class Krea2ChatRequest(
    val text: String,
    val image_asset: String? = null,
    val ref_asset: String? = null,
    val clear_ref: Boolean? = null,
)

/** chat / reset / stop の受領応答（返事そのものは履歴か WebSocket で届く）。 */
@Serializable
data class Krea2Ack(val ok: Boolean = false, val accepted: Boolean = false, val stopping: Boolean = false)

@Serializable
data class Krea2ChatMessage(val role: String = "", val text: String = "", val tools: List<String> = emptyList())

@Serializable
data class Krea2ChatHistory(val messages: List<Krea2ChatMessage> = emptyList(), val busy: Boolean = false)

// ---- チューニング・チェックポイント・LoRA・シチュ -------------------------------------
@Serializable
data class Krea2Tuning(
    val effective: Map<String, JsonElement> = emptyMap(),
    val overrides: Map<String, JsonElement> = emptyMap(),
    val defaults: Map<String, JsonElement> = emptyMap(),
    val range: Map<String, List<JsonElement>> = emptyMap(),
    val presets: Map<String, String> = emptyMap(),
)

@Serializable
data class Krea2TuningPut(val set: Map<String, Double>? = null, val reset: Boolean? = null)

/** applied の値は「✅ krea2_steps = 20.0 (範囲 4〜20)」のような日本語。クランプ後の実値なのでそのまま出す。 */
@Serializable
data class Krea2TuningResult(
    val ok: Boolean = false,
    val applied: Map<String, String> = emptyMap(),
    val errors: List<String> = emptyList(),
    val effective: Map<String, JsonElement> = emptyMap(),
)

@Serializable
data class Krea2Checkpoint(
    val available: List<String> = emptyList(),
    val current: String = "",
    val default: String = "",
)

/** name を省略（null）すると既定に戻る。 */
@Serializable
data class Krea2CheckpointPut(val name: String? = null)

@Serializable
data class Krea2CheckpointResult(val ok: Boolean = false, val current: String = "")

@Serializable
data class Krea2LoraItem(val file: String, val strength: Double = 0.8)

@Serializable
data class Krea2LoraCandidate(
    val file: String,
    val name: String = "",
    val category: String = "",
    val category_label: String = "",
    val emoji: String = "",
    val order: Int = 0,
    val trigger: String = "",
)

@Serializable
data class Krea2LoraCategory(val key: String = "", val label: String = "", val emoji: String = "")

@Serializable
data class Krea2Loras(
    val stack: List<Krea2LoraItem> = emptyList(),
    val candidates: List<Krea2LoraCandidate> = emptyList(),
    val categories: List<Krea2LoraCategory> = emptyList(),
)

/** stack の並び順がそのまま LoRA チェーンの順番。[] で全部外す。 */
@Serializable
data class Krea2LorasPut(val stack: List<Krea2LoraItem>)

@Serializable
data class Krea2LorasResult(
    val ok: Boolean = false,
    val stack: List<Krea2LoraItem> = emptyList(),
    val missing: List<String> = emptyList(),
)

@Serializable
data class Krea2Scenes(
    val total: Int = 0,
    val used: Int = 0,
    val unused: Int = 0,
    val scenes: List<String> = emptyList(),
)

/** scenes を足す / reset=true で使用済みをリセット（all=true なら種に戻す）。 */
@Serializable
data class Krea2ScenesPost(
    val scenes: List<String>? = null,
    val reset: Boolean? = null,
    val all: Boolean? = null,
)

@Serializable
data class Krea2ScenesResult(
    val ok: Boolean = false,
    val added: Int = 0,
    val total: Int = 0,
    val used: Int = 0,
    val unused: Int = 0,
)

// ---- 検品（スワイプ）・選択保存 -------------------------------------------------------
@Serializable
data class Krea2ReviewItem(val sid: String, val url: String = "", val thumb_url: String = "")

/** items は **未判定ぶんだけ**（判定済みは返ってこない）。 */
@Serializable
data class Krea2Review(
    val active: Boolean = false,
    val token: String? = null,
    val total: Int = 0,
    val done: Int = 0,
    val items: List<Krea2ReviewItem> = emptyList(),
)

@Serializable
data class Krea2VerdictRequest(val sid: String, val verdict: String)

@Serializable
data class Krea2VerdictResult(val ok: Boolean = false, val remaining: Int = 0)

/** finalize / bulk_save の保存先アルバム名（省略すると approved/{日付}/{variant}/）。 */
@Serializable
data class Krea2AlbumRequest(val album: String? = null)

@Serializable
data class Krea2FinalizeResult(
    val ok: Boolean = false,
    val already: Boolean = false,
    val saved: Int = 0,
    val rejected: Int = 0,
    val skipped: Int = 0,
    val errors: List<String> = emptyList(),
    val paths: List<String> = emptyList(),
    val summary: String = "",
    val error: String? = null,
)

@Serializable
data class Krea2CancelResult(val ok: Boolean = false)

@Serializable
data class Krea2ImageMeta(
    val variant: String = "",
    val seed: Long? = null,
    val prompt_id: String? = null,
    val scene_type: String? = null,
    val width: Int? = null,
    val height: Int? = null,
)

@Serializable
data class Krea2PendingItem(
    val sid: String,
    val selected: Boolean = false,
    val meta: Krea2ImageMeta = Krea2ImageMeta(),
    val url: String = "",
    val thumb_url: String = "",
)

@Serializable
data class Krea2Pending(
    val count: Int = 0,
    val selected: List<String> = emptyList(),
    val items: List<Krea2PendingItem> = emptyList(),
)

@Serializable
data class Krea2SelectRequest(
    val toggle: List<String>? = null,
    val clear: Boolean? = null,
    val all: Boolean? = null,
)

@Serializable
data class Krea2SelectResult(val selected: List<String> = emptyList())

@Serializable
data class Krea2BulkSaveResult(
    val ok_count: Int = 0,
    val fail_count: Int = 0,
    val saved_by_variant: Map<String, List<String>> = emptyMap(),
    val errors: List<String> = emptyList(),
    val album: String? = null,
)

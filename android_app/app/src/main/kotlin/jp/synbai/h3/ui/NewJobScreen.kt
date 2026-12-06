package jp.synbai.h3.ui

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import jp.synbai.h3.api.Asset
import jp.synbai.h3.api.Dialogue
import jp.synbai.h3.api.GenParams
import jp.synbai.h3.api.JobCreate
import jp.synbai.h3.api.PreviewRequest
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Chip
import jp.synbai.h3.ui.theme.Field
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Hint
import jp.synbai.h3.ui.theme.Icon
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.SectionHeader
import jp.synbai.h3.ui.theme.SegmentedControl
import jp.synbai.h3.ui.theme.SettingSwitchRow
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.TagPill
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** 動画生成（H3 I2V / T2V）。 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NewJobScreen(vm: JobsViewModel, onSubmitted: () -> Unit) {
    val caps by vm.caps.collectAsState()
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()

    var kind by remember { mutableStateOf("i2v") }
    var prompt by remember { mutableStateOf("") }
    var withDialogue by remember { mutableStateOf(false) }
    var dialogueJa by remember { mutableStateOf("") }
    var voice by remember { mutableStateOf("an 18-year-old Japanese woman, soft clear voice, speaking on-screen") }
    var act by remember { mutableStateOf<String?>(null) }
    var intensity by remember { mutableStateOf<String?>(null) }
    var seconds by remember { mutableStateOf(5f) }
    var res by remember { mutableStateOf("768x1344") }
    var seed by remember { mutableStateOf("-1") }
    var turbo by remember { mutableStateOf(true) }
    var camera by remember { mutableStateOf("fixed") }
    var asset by remember { mutableStateOf<Asset?>(null) }
    var pickedUri by remember { mutableStateOf<Uri?>(null) }
    var busy by remember { mutableStateOf(false) }
    var msg by remember { mutableStateOf<String?>(null) }
    var previewText by remember { mutableStateOf<String?>(null) }
    var go by remember { mutableStateOf(false) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        pickedUri = uri
        scope.launch {
            busy = true; msg = "開始フレームをアップロード中…"
            try {
                val (name, bytes, mime) = withContext(Dispatchers.IO) { readUri(ctx, uri) }
                asset = vm.uploadAsset(name, bytes, mime)
                msg = "素材 OK (${asset?.width}×${asset?.height})"
                Sfx.tick()
            } catch (e: Exception) {
                msg = "アップロード失敗: ${e.message}"
            } finally { busy = false }
        }
    }

    if (go) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Box(
                    Modifier
                        .size(64.dp)
                        .clip(RoundedCornerShape(20.dp))
                        .background(Ink.Ok.copy(alpha = 0.16f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Glyph.CHECK, Ink.Ok, 30.dp)
                }
                Spacer(Modifier.height(16.dp))
                Hint("動画ジョブを送信しました", color = Ink.Ok, style = MaterialTheme.typography.titleMedium)
            }
        }
        return
    }

    val imageOnlyServer = caps != null && caps!!.kinds.isNotEmpty() &&
        "i2v" !in caps!!.kinds && "t2v" !in caps!!.kinds

    Column(Modifier.fillMaxSize()) {
        AppTopBar(
            title = "動画生成",
            badge = kind.uppercase(),
            subtitle = "MiniMax-H3 I2V / T2V",
        )

        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (imageOnlyServer) {
                Panel(tone = Ink.Warn) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Icon(Glyph.WARN, Ink.Warn, 18.dp)
                        Text(
                            "現在の接続先は画像専用サーバーです。動画生成は H3 動画対応サーバーへ切り替えて実行してください。",
                            color = Ink.Text,
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }
            }

            // ---- モード切替 ----
            SegmentedControl(
                items = listOf("画像から (I2V)" to "i2v", "文章から (T2V)" to "t2v"),
                selected = kind,
                onSelect = { kind = it },
            )

            // ---- 開始フレーム（I2V）----
            if (kind == "i2v") {
                Panel {
                    SectionHeader(
                        title = "開始フレーム",
                        subtitle = "選んだ画像がそのまま 1 フレーム目になります",
                        glyph = Glyph.IMAGE,
                        trailing = {
                            asset?.let { TagPill("${it.width}×${it.height}", color = Ink.Ok) }
                        },
                    )
                    Spacer(Modifier.height(10.dp))
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(Ink.SurfaceAlt)
                            .border(1.dp, if (asset != null) Ink.Accent.copy(alpha = 0.5f) else Ink.LineStrong, RoundedCornerShape(12.dp))
                            .clickable(enabled = !busy) {
                                Sfx.tick()
                                picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                            }
                            .padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        if (pickedUri != null) {
                            AsyncImage(
                                model = pickedUri,
                                contentDescription = null,
                                contentScale = ContentScale.Crop,
                                modifier = Modifier
                                    .size(56.dp, 80.dp)
                                    .clip(RoundedCornerShape(8.dp))
                                    .border(1.dp, Ink.Line, RoundedCornerShape(8.dp)),
                            )
                        } else {
                            Box(
                                Modifier
                                    .size(56.dp, 80.dp)
                                    .clip(RoundedCornerShape(8.dp))
                                    .background(Ink.SurfaceHigh),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(Glyph.ATTACH, Ink.Accent, 22.dp)
                            }
                        }
                        Column(Modifier.weight(1f)) {
                            Text(
                                if (asset == null) "タップして開始フレームを選択" else "別の画像に変更",
                                color = Ink.Text,
                                style = MaterialTheme.typography.titleSmall,
                            )
                            Spacer(Modifier.height(2.dp))
                            Text(
                                if (asset == null) "ギャラリーから写真を選びます" else "読み込み済み・生成準備 OK",
                                color = Ink.TextMute,
                                style = MaterialTheme.typography.labelSmall,
                            )
                        }
                        Icon(Glyph.CHEVRON_RIGHT, Ink.TextMute, 18.dp)
                    }
                }
            }

            // ---- プロンプト・台詞 ----
            Panel {
                SectionHeader("プロンプト & 台詞", subtitle = "日本語のまま入力すると自動で英訳されます", glyph = Glyph.TEXT)
                Spacer(Modifier.height(10.dp))
                Field(prompt, { prompt = it }, "動きやシチュエーション", minLines = 3)
                Spacer(Modifier.height(10.dp))
                SettingSwitchRow(
                    title = "日本語の台詞を喋らせる",
                    checked = withDialogue,
                    onCheckedChange = { withDialogue = it },
                )
                if (withDialogue) {
                    Spacer(Modifier.height(8.dp))
                    Field(dialogueJa, { dialogueJa = it }, "台詞（日本語）")
                    Spacer(Modifier.height(8.dp))
                    Field(voice, { voice = it }, "声の特徴（英語・年齢/性別/声質）")
                }
            }

            // ---- 演出・プリセット ----
            Panel {
                SectionHeader("演出・カメラ", glyph = Glyph.SPARK)
                caps?.let { c ->
                    if (c.acts.isNotEmpty()) {
                        Spacer(Modifier.height(10.dp))
                        Text("行為", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
                        Spacer(Modifier.height(6.dp))
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            (listOf("なし" to null) + c.acts.map { it.ja to it.key }).forEach { (lbl, v) ->
                                Chip(label = lbl, selected = act == v, small = true, onClick = { act = v })
                            }
                        }
                    }
                    if (c.intensities.isNotEmpty()) {
                        Spacer(Modifier.height(10.dp))
                        Text("強さ", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
                        Spacer(Modifier.height(6.dp))
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            c.intensities.forEach { it0 ->
                                val sel = intensity == it0
                                Chip(
                                    label = it0,
                                    selected = sel,
                                    small = true,
                                    onClick = { intensity = if (sel) null else it0 },
                                )
                            }
                        }
                    }
                }
                Spacer(Modifier.height(10.dp))
                Text("カメラワーク", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
                Spacer(Modifier.height(6.dp))
                SegmentedControl(
                    items = listOf("カメラ固定" to "fixed", "カメラ動く" to "dynamic"),
                    selected = camera,
                    onSelect = { camera = it },
                )
            }

            // ---- 出力設定 ----
            Panel {
                SectionHeader("出力設定", glyph = Glyph.SLIDERS)
                caps?.resolutions?.takeIf { it.isNotEmpty() }?.let { ress ->
                    Spacer(Modifier.height(10.dp))
                    Text("解像度", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
                    Spacer(Modifier.height(6.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        ress.forEach { r ->
                            Chip(label = r, selected = res == r, small = true, onClick = { res = r })
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("再生時間", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium, modifier = Modifier.weight(1f))
                    TagPill("${seconds.toInt()} 秒", color = Ink.Accent)
                }
                Slider(
                    value = seconds,
                    onValueChange = { seconds = it },
                    valueRange = 4f..15f,
                    steps = 10,
                    colors = SliderDefaults.colors(
                        thumbColor = Ink.Accent,
                        activeTrackColor = Ink.Accent,
                        inactiveTrackColor = Ink.SurfaceHigh,
                    ),
                )
                Spacer(Modifier.height(6.dp))
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(Modifier.weight(1f)) { Field(seed, { seed = it }, "SEED (-1=ランダム)") }
                    Box(Modifier.width(120.dp)) {
                        SettingSwitchRow(title = "TURBO", checked = turbo, onCheckedChange = { turbo = it })
                    }
                }
            }

            // ---- 実行ボタン ----
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                Btn(
                    "プロンプト確認",
                    enabled = !busy,
                    onClick = {
                        scope.launch {
                            busy = true
                            try {
                                val p = vm.preview(
                                    PreviewRequest(
                                        prompt = prompt,
                                        lane = "fl2va",
                                        act = act,
                                        intensity = intensity,
                                        camera = camera,
                                        dialogue = if (withDialogue && dialogueJa.isNotBlank()) Dialogue(text_ja = dialogueJa, voice = voice) else null,
                                    ),
                                )
                                previewText = p.prompt_submitted + (if (p.warnings.isNotEmpty()) "\n\n!! " + p.warnings.joinToString("\n") else "")
                            } catch (e: Exception) {
                                msg = "プレビュー失敗: ${e.message}"
                            } finally {
                                busy = false
                            }
                        }
                    },
                )
                Btn(
                    "動画を生成",
                    color = Ink.Accent,
                    primary = true,
                    big = true,
                    glyph = Glyph.PLAY,
                    enabled = !busy && (kind == "t2v" || asset != null),
                    modifier = Modifier.weight(1f),
                    onClick = {
                        scope.launch {
                            busy = true; msg = null
                            try {
                                Sfx.shoot()
                                val job = vm.submit(
                                    JobCreate(
                                        kind = kind,
                                        label = prompt.take(24),
                                        params = GenParams(
                                            prompt = prompt,
                                            seconds = seconds.toInt().toDouble(),
                                            res = res,
                                            seed = seed.toLongOrNull() ?: -1,
                                            turbo = turbo,
                                            camera = camera,
                                            act = act,
                                            intensity = intensity,
                                            image_asset = if (kind == "i2v") asset?.id else null,
                                            dialogue = if (withDialogue && dialogueJa.isNotBlank()) Dialogue(text_ja = dialogueJa, voice = voice) else null,
                                        ),
                                    ),
                                )
                                msg = "投入しました: ${job.id}"
                                go = true
                                delay(1000)
                                onSubmitted()
                            } catch (e: Exception) {
                                Sfx.gameover()
                                msg = "投入失敗: ${e.message}"
                            } finally {
                                busy = false
                            }
                        }
                    },
                )
            }

            msg?.let { Text(it, color = Ink.Warn, style = MaterialTheme.typography.bodySmall) }
            previewText?.let {
                Panel {
                    SectionHeader("送信プロンプトプレビュー", glyph = Glyph.TEXT)
                    Spacer(Modifier.height(8.dp))
                    Text(it, color = Ink.Text, style = MaterialTheme.typography.bodySmall)
                }
            }
            Spacer(Modifier.height(36.dp))
        }
    }
}

private fun readUri(ctx: android.content.Context, uri: Uri): Triple<String, ByteArray, String> {
    val cr = ctx.contentResolver
    val mime = cr.getType(uri) ?: "image/png"
    val ext = when {
        mime.contains("png") -> ".png"
        mime.contains("webp") -> ".webp"
        mime.contains("jpeg") || mime.contains("jpg") -> ".jpg"
        mime.contains("mp4") -> ".mp4"
        mime.contains("wav") -> ".wav"
        mime.contains("mpeg") -> ".mp3"
        else -> ".bin"
    }
    val bytes = cr.openInputStream(uri)!!.use { it.readBytes() }
    return Triple("picked$ext", bytes, mime)
}

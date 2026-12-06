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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage
import jp.synbai.h3.api.GenParams
import jp.synbai.h3.api.JobCreate
import jp.synbai.h3.api.Krea2ChatMessage
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Chip
import jp.synbai.h3.ui.theme.Field
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Icon
import jp.synbai.h3.ui.theme.IconActionBtn
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Loading
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.ProgressBar
import jp.synbai.h3.ui.theme.SectionHeader
import jp.synbai.h3.ui.theme.SegmentedControl
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.TagPill
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val QUICK_PROMPTS = listOf(
    "自然な光でポートレート1枚",
    "黒ワンピで3枚",
    "おまかせで5枚",
)

/**
 * IMAGE: H3-Image / Krea2 画像生成画面。
 * 上部セグメントで「チャット生成」と「まとめて生成（バッチ）」を切替。
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ImageChatScreen(
    vm: ImageViewModel = viewModel(),
    onReview: () -> Unit,
    onSettings: () -> Unit,
) {
    val messages by vm.messages.collectAsState()
    val busy by vm.busy.collectAsState()
    val sending by vm.sending.collectAsState()
    val review by vm.review.collectAsState()
    val error by vm.error.collectAsState()
    val note by vm.note.collectAsState()
    val caps by vm.caps.collectAsState()
    val llm by vm.llm.collectAsState()
    val job by vm.job.collectAsState()
    val jobImages by vm.jobImages.collectAsState()

    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var mode by remember { mutableStateOf("chat") }
    var input by remember { mutableStateOf("") }
    var attachUri by remember { mutableStateOf<Uri?>(null) }
    var attachId by remember { mutableStateOf<String?>(null) }
    var attachMsg by remember { mutableStateOf<String?>(null) }
    val listState = rememberLazyListState()

    val curEngine = caps?.engine_current?.takeIf { it.isNotBlank() }
        ?: if ((caps?.size_max ?: 0) > 2048) "h3_image" else "krea2"
    val aiName = if (curEngine == "krea2") "KREA2" else "H3 IMAGE"
    val multiEngine = (caps?.engines?.size ?: 0) >= 2

    DisposableEffect(Unit) {
        vm.watchChat()
        onDispose { vm.stopWatchChat() }
    }
    LaunchedEffect(messages.size) {
        if (messages.isNotEmpty()) runCatching { listState.animateScrollToItem(messages.size - 1) }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        attachUri = uri
        scope.launch {
            attachMsg = "アップロード中…"
            try {
                val (name, bytes, mime) = withContext(Dispatchers.IO) { readImageUri(ctx, uri) }
                attachId = vm.uploadAsset(name, bytes, mime).id
                attachMsg = "参照画像を添付済み"
                Sfx.tick()
            } catch (e: Exception) {
                attachUri = null; attachId = null
                attachMsg = "添付失敗: ${e.message?.take(60)}"
            }
        }
    }

    fun fire() {
        val t = input.trim()
        if (t.isEmpty() || sending) return
        Sfx.shoot()
        vm.send(t, attachId)
        input = ""
        attachUri = null; attachId = null; attachMsg = null
    }

    Column(Modifier.fillMaxSize()) {
        // ---- トップバー ----
        AppTopBar(
            title = "画像",
            badge = aiName,
            subtitle = caps?.let { "1 枚あたり約 ${it.sec_per_image.toInt()} 秒" },
            trailing = {
                if (messages.isNotEmpty() && !busy && mode == "chat") {
                    IconActionBtn(
                        glyph = Glyph.TRASH,
                        tint = Ink.TextMute,
                        onClick = { vm.resetChat() },
                    )
                }
                IconActionBtn(
                    glyph = Glyph.SLIDERS,
                    tint = Ink.Text,
                    onClick = onSettings,
                )
            },
        )

        Column(
            Modifier
                .fillMaxSize()
                .padding(horizontal = 16.dp),
        ) {
            // ---- 画像エンジン & 会話 LLM クイック切替 ----
            val llmPresets = llm?.presets ?: emptyList()
            if (multiEngine || llmPresets.isNotEmpty()) {
                LazyRow(
                    Modifier.fillMaxWidth().padding(bottom = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (multiEngine) {
                        items(caps?.engines ?: emptyList()) { eng ->
                            val lbl = if (eng == "krea2") "KREA2" else "H3 IMAGE"
                            Chip(
                                label = lbl,
                                selected = curEngine == eng,
                                small = true,
                                onClick = { if (curEngine != eng) vm.setEngine(eng) },
                            )
                        }
                    }
                    if (multiEngine && llmPresets.isNotEmpty()) {
                        item {
                            Box(
                                Modifier
                                    .padding(horizontal = 2.dp)
                                    .width(1.dp)
                                    .height(18.dp)
                                    .background(Ink.LineStrong),
                            )
                        }
                    }
                    if (llmPresets.isNotEmpty()) {
                        val curLlm = llm?.current ?: ""
                        items(llmPresets) { preset ->
                            Chip(
                                label = preset.label,
                                selected = curLlm == preset.id,
                                small = true,
                                onClick = { if (curLlm != preset.id) vm.setLlm(preset.id) },
                            )
                        }
                    }
                }
            }

            // ---- OpenRouter API キー未設定バナー ----
            if (llm?.has_key == false) {
                Row(
                    Modifier
                        .fillMaxWidth()
                        .padding(bottom = 8.dp)
                        .clip(MaterialTheme.shapes.small)
                        .background(Ink.Danger.copy(alpha = 0.14f))
                        .border(1.dp, Ink.Danger.copy(alpha = 0.45f), MaterialTheme.shapes.small)
                        .clickable { Sfx.tick(); onSettings() }
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        "OpenRouter API キー未設定（タップして登録）",
                        color = Ink.Danger,
                        style = MaterialTheme.typography.labelSmall,
                    )
                    Icon(Glyph.CHEVRON_RIGHT, Ink.Danger, 15.dp)
                }
            }

            // ---- モード切替セグメント ----
            SegmentedControl(
                items = listOf("チャット" to "chat", "まとめて生成" to "batch"),
                selected = mode,
                onSelect = { mode = it },
            )

            // ---- 検品待ちバナー ----
            val rv = review
            if (rv != null && rv.total > 0) {
                Spacer(Modifier.height(10.dp))
                Row(
                    Modifier
                        .fillMaxWidth()
                        .clip(MaterialTheme.shapes.medium)
                        .background(Ink.AccentSoft)
                        .border(1.dp, Ink.Accent.copy(alpha = 0.55f), MaterialTheme.shapes.medium)
                        .clickable { Sfx.tick(); onReview() }
                        .padding(horizontal = 14.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(
                        Modifier
                            .size(36.dp)
                            .clip(CircleShape)
                            .background(Ink.Accent),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Glyph.SPARK, Ink.OnAccent, 18.dp)
                    }
                    Column(Modifier.weight(1f)) {
                        Text("検品待ちの画像があります", color = Ink.Text, style = MaterialTheme.typography.titleSmall)
                        Text(
                            "残り ${rv.items.size} 枚 / 全 ${rv.total} 枚 ・ タップしてスワイプ検品",
                            color = Ink.Accent,
                            style = MaterialTheme.typography.labelSmall,
                        )
                    }
                    Icon(Glyph.CHEVRON_RIGHT, Ink.Accent, 18.dp)
                }
            }

            // ---- エラー / 通知 ----
            error?.let {
                Spacer(Modifier.height(8.dp))
                Row(
                    Modifier
                        .fillMaxWidth()
                        .clip(MaterialTheme.shapes.small)
                        .background(Ink.Danger.copy(alpha = 0.12f))
                        .border(1.dp, Ink.Danger.copy(alpha = 0.35f), MaterialTheme.shapes.small)
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Icon(Glyph.WARN, Ink.Danger, 16.dp)
                    Text(it, color = Ink.Danger, style = MaterialTheme.typography.bodySmall)
                }
            }
            note?.let {
                Spacer(Modifier.height(8.dp))
                Row(
                    Modifier
                        .fillMaxWidth()
                        .clip(MaterialTheme.shapes.small)
                        .background(Ink.SurfaceAlt)
                        .border(1.dp, Ink.Line, MaterialTheme.shapes.small)
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(it, color = Ink.Text, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                    Box(
                        Modifier
                            .clip(CircleShape)
                            .clickable { vm.clearNote() }
                            .padding(4.dp),
                    ) {
                        Icon(Glyph.CROSS, Ink.TextMute, 14.dp)
                    }
                }
            }

            Spacer(Modifier.height(10.dp))

            if (mode == "batch") {
                // ---- まとめて生成タブ ----
                Column(
                    Modifier
                        .weight(1f)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    JobStatusCards(vm, job, jobImages)
                    BatchForm(vm) { mode = "chat" }
                    Spacer(Modifier.height(16.dp))
                }
            } else {
                // ---- チャット本体 ----
                if (messages.isEmpty()) {
                    Box(Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            modifier = Modifier.padding(horizontal = 12.dp),
                        ) {
                            Box(
                                Modifier
                                    .size(64.dp)
                                    .clip(RoundedCornerShape(20.dp))
                                    .background(Ink.SurfaceAlt)
                                    .border(1.dp, Ink.Line, RoundedCornerShape(20.dp)),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(Glyph.IMAGE, Ink.Accent, 30.dp)
                            }
                            Spacer(Modifier.height(16.dp))
                            Text("日本語で話しかけて画像を作成", color = Ink.Text, style = MaterialTheme.typography.titleMedium)
                            Spacer(Modifier.height(6.dp))
                            Text(
                                "構図・服装・枚数を伝えるだけで OK。\n写真を添付して編集や参照生成もできます。",
                                color = Ink.TextMute,
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Spacer(Modifier.height(18.dp))
                            FlowRow(
                                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                QUICK_PROMPTS.forEach { sample ->
                                    Chip(
                                        label = sample,
                                        selected = false,
                                        small = true,
                                        onClick = { input = sample },
                                    )
                                }
                            }
                        }
                    }
                } else {
                    LazyColumn(
                        state = listState,
                        modifier = Modifier.fillMaxWidth().weight(1f),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        items(messages.size) { i -> Bubble(messages[i], aiName) }
                        item { Spacer(Modifier.height(4.dp)) }
                    }
                }

                // ---- 進捗 / バッチ結果 ----
                JobStatusCards(vm, job, jobImages)
                if (busy && (job == null || !job!!.isActive)) {
                    Spacer(Modifier.height(8.dp))
                    Panel {
                        Loading("画像を生成しています…")
                        Spacer(Modifier.height(4.dp))
                        Text("枚数や解像度によっては数分かかります", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                    }
                }

                // ---- 添付プレビュー ----
                attachUri?.let {
                    Spacer(Modifier.height(8.dp))
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clip(MaterialTheme.shapes.small)
                            .background(Ink.SurfaceAlt)
                            .border(1.dp, Ink.Accent.copy(alpha = 0.45f), MaterialTheme.shapes.small)
                            .padding(8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        AsyncImage(
                            model = it,
                            contentDescription = null,
                            contentScale = ContentScale.Crop,
                            modifier = Modifier
                                .size(40.dp, 52.dp)
                                .clip(RoundedCornerShape(6.dp))
                                .border(1.dp, Ink.Line, RoundedCornerShape(6.dp)),
                        )
                        Text(attachMsg ?: "添付画像", color = Ink.Text, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                        IconActionBtn(
                            glyph = Glyph.CROSS,
                            tint = Ink.Danger,
                            size = 32.dp,
                            iconSize = 14.dp,
                            onClick = { attachUri = null; attachId = null; attachMsg = null },
                        )
                    }
                }

                // ---- モダン一体型チャット入力ドック ----
                Spacer(Modifier.height(8.dp))
                Row(
                    Modifier
                        .fillMaxWidth()
                        .padding(bottom = 10.dp)
                        .clip(RoundedCornerShape(24.dp))
                        .background(Ink.SurfaceAlt)
                        .border(1.dp, Ink.LineStrong, RoundedCornerShape(24.dp))
                        .padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.Bottom,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    IconActionBtn(
                        glyph = Glyph.ATTACH,
                        tint = if (attachId != null) Ink.Accent else Ink.TextMute,
                        containerColor = if (attachId != null) Ink.AccentSoft else Ink.Surface,
                        borderColor = if (attachId != null) Ink.Accent.copy(alpha = 0.5f) else Ink.Line,
                        size = 38.dp,
                        onClick = {
                            picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                        },
                    )
                    Box(
                        Modifier
                            .weight(1f)
                            .padding(vertical = 8.dp),
                    ) {
                        if (input.isEmpty()) {
                            Text(
                                "作りたい画像を日本語で入力…",
                                color = Ink.TextFaint,
                                style = MaterialTheme.typography.bodyMedium,
                            )
                        }
                        BasicTextField(
                            value = input,
                            onValueChange = { input = it },
                            textStyle = MaterialTheme.typography.bodyMedium.copy(color = Ink.Text),
                            cursorBrush = SolidColor(Ink.Accent),
                            maxLines = 5,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    if (busy) {
                        IconActionBtn(
                            glyph = Glyph.STOP,
                            tint = Ink.OnAccent,
                            containerColor = Ink.Danger,
                            borderColor = Ink.Danger,
                            size = 38.dp,
                            iconSize = 16.dp,
                            onClick = { vm.stopChat() },
                        )
                    } else {
                        val canSend = input.isNotBlank() && !sending
                        IconActionBtn(
                            glyph = Glyph.SEND,
                            tint = if (canSend) Ink.OnAccent else Ink.TextFaint,
                            containerColor = if (canSend) Ink.Accent else Ink.SurfaceHigh,
                            borderColor = if (canSend) Ink.Accent else Ink.Line,
                            enabled = canSend,
                            size = 38.dp,
                            iconSize = 18.dp,
                            onClick = { fire() },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun JobStatusCards(
    vm: ImageViewModel,
    job: jp.synbai.h3.api.Job?,
    jobImages: jp.synbai.h3.api.JobImages?,
) {
    if (job != null && job.isActive) {
        Spacer(Modifier.height(6.dp))
        Panel(tone = Ink.Accent) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("まとめて生成中", color = Ink.Accent, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                Text("残り約 ${"%.1f".format(job.progress.eta_min)} 分", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
            }
            Spacer(Modifier.height(8.dp))
            ProgressBar(pct = job.progress.pct.toFloat())
            Spacer(Modifier.height(8.dp))
            Btn("中断", { vm.cancelJob() }, color = Ink.Danger, glyph = Glyph.STOP)
        }
    }
    if (job != null && job.state == "done") {
        Spacer(Modifier.height(6.dp))
        JobResultStrip(vm)
    }
    if (job != null && job.state == "failed") {
        Spacer(Modifier.height(6.dp))
        Panel(tone = Ink.Danger) {
            SectionHeader("生成に失敗しました", glyph = Glyph.WARN, tint = Ink.Danger)
            Spacer(Modifier.height(6.dp))
            Text(job.error?.take(300) ?: "エラーが発生しました", color = Ink.Text, style = MaterialTheme.typography.bodySmall)
            Spacer(Modifier.height(8.dp))
            Btn("閉じる", { vm.clearJob() }, color = Ink.TextMute)
        }
    }
    jobImages?.notes?.takeIf { it.isNotEmpty() }?.let { ns ->
        Spacer(Modifier.height(4.dp))
        Text("! " + ns.joinToString(" / "), color = Ink.Warn, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun Bubble(m: Krea2ChatMessage, aiName: String = "H3 IMAGE") {
    val mine = m.role == "user"
    val bubbleShape = if (mine) {
        RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomStart = 18.dp, bottomEnd = 5.dp)
    } else {
        RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomStart = 5.dp, bottomEnd = 18.dp)
    }
    Row(Modifier.fillMaxWidth(), horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start) {
        Column(
            Modifier
                .fillMaxWidth(0.86f)
                .clip(bubbleShape)
                .background(if (mine) Ink.AccentSoft else Ink.Surface)
                .border(
                    1.dp,
                    if (mine) Ink.Accent.copy(alpha = 0.42f) else Ink.Line,
                    bubbleShape,
                )
                .padding(horizontal = 14.dp, vertical = 10.dp),
        ) {
            if (!mine) {
                TagPill(text = aiName, color = Ink.TextMute)
                Spacer(Modifier.height(6.dp))
            }
            Text(m.text, color = Ink.Text, style = MaterialTheme.typography.bodyMedium)
            if (m.tools.isNotEmpty()) {
                Spacer(Modifier.height(6.dp))
                Text(
                    "実行: " + m.tools.joinToString(", "),
                    color = Ink.Accent,
                    style = MaterialTheme.typography.labelSmall,
                )
            }
        }
    }
}

/** バッチジョブで作った画像のサムネ列（そのまま端末へ保存）。 */
@Composable
private fun JobResultStrip(vm: ImageViewModel) {
    val images by vm.jobImages.collectAsState()
    val imgs = images ?: return
    val c = vm.client()
    val loader = remember(c) { c?.let { vm.app.imageLoader(it) } }
    val scope = rememberCoroutineScope()
    var saving by remember { mutableStateOf(false) }

    Panel(tone = Ink.Ok) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Glyph.CHECK, Ink.Ok, 18.dp)
            Spacer(Modifier.width(6.dp))
            Text("生成完了: ${imgs.count} 枚", color = Ink.Ok, style = MaterialTheme.typography.titleSmall)
            if (imgs.failed > 0) {
                Spacer(Modifier.width(8.dp))
                TagPill("失敗 ${imgs.failed}", color = Ink.Danger)
            }
        }
        Spacer(Modifier.height(10.dp))
        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(imgs.items) { it0 ->
                AsyncImage(
                    model = c?.absolute(it0.thumb_url),
                    contentDescription = null,
                    imageLoader = loader ?: coil.ImageLoader(vm.app),
                    contentScale = ContentScale.Crop,
                    modifier = Modifier
                        .size(72.dp, 104.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .border(1.dp, Ink.Line, RoundedCornerShape(10.dp)),
                )
            }
        }
        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Btn(
                if (saving) "保存中…" else "端末に保存",
                {
                    if (!saving) scope.launch {
                        saving = true
                        try { vm.saveManyToGallery(imgs.items.map { it.url }, "h3img_${imgs.job_id}") } finally { saving = false }
                    }
                },
                color = Ink.Accent,
                primary = true,
                enabled = !saving,
                glyph = Glyph.DOWNLOAD,
                modifier = Modifier.weight(1f),
            )
            Btn("閉じる", { vm.clearJob() }, color = Ink.TextMute)
        }
    }
}

/** 会話を通さず kind="image" のバッチジョブを投げるフォーム。 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun BatchForm(vm: ImageViewModel, onSubmitted: () -> Unit) {
    val caps by vm.caps.collectAsState()
    var prompt by remember { mutableStateOf("") }
    var count by remember { mutableStateOf("4") }
    var scene by remember { mutableStateOf("solo") }
    var orient by remember { mutableStateOf("portrait") }

    val defW = caps?.size_default?.width ?: 1024
    val defH = caps?.size_default?.height ?: 1536
    val (w, h) = when (orient) {
        "landscape" -> defH to defW
        "square" -> if (defW == 3328 && defH == 4992) 4096 to 4096 else defW to defW
        else -> defW to defH
    }
    val n = count.toIntOrNull() ?: 0
    val max = caps?.count_max ?: 200
    val ok = prompt.isNotBlank() && n in 1..max
    val eta = ((caps?.sec_per_image ?: 20.0) * n / 60.0)

    Panel {
        SectionHeader(
            title = "まとめて生成（直接投入）",
            subtitle = "会話を経由せず、英語プロンプトで複数枚を一括生成します",
            glyph = Glyph.SPARK,
        )
        Spacer(Modifier.height(12.dp))
        Field(prompt, { prompt = it }, "プロンプト（英語推奨）", minLines = 3)
        Spacer(Modifier.height(12.dp))

        Text("向き・解像度", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
        Spacer(Modifier.height(6.dp))
        SegmentedControl(
            items = listOf("縦" to "portrait", "横" to "landscape", "正方形" to "square"),
            selected = orient,
            onSelect = { orient = it },
        )
        Spacer(Modifier.height(10.dp))

        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(Modifier.width(130.dp)) {
                Field(count, { count = it.filter { ch -> ch.isDigit() }.take(3) }, "枚数 (1〜$max)")
            }
            Column {
                TagPill("${w} × ${h}", color = Ink.Text)
                Spacer(Modifier.height(4.dp))
                Text("目安: 約 ${"%.1f".format(eta)} 分", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
            }
        }

        val sceneTypes = caps?.scene_types ?: listOf("solo")
        if (sceneTypes.size > 1) {
            Spacer(Modifier.height(12.dp))
            Text("シーン種別", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
            Spacer(Modifier.height(6.dp))
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                sceneTypes.forEach { st ->
                    Chip(label = st, selected = scene == st, small = true, onClick = { scene = st })
                }
            }
        }

        Spacer(Modifier.height(16.dp))
        Btn(
            text = "まとめて生成を開始",
            onClick = {
                Sfx.shoot()
                vm.submitImage(
                    JobCreate(
                        kind = "image",
                        label = prompt.take(24),
                        params = GenParams(prompt = prompt, count = n, scene_type = scene, width = w, height = h),
                    ),
                )
                onSubmitted()
            },
            color = Ink.Accent,
            primary = true,
            big = true,
            enabled = ok,
            glyph = Glyph.SPARK,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

private fun readImageUri(ctx: android.content.Context, uri: Uri): Triple<String, ByteArray, String> {
    val cr = ctx.contentResolver
    val mime = cr.getType(uri) ?: "image/png"
    val ext = when {
        mime.contains("png") -> ".png"
        mime.contains("webp") -> ".webp"
        mime.contains("jpeg") || mime.contains("jpg") -> ".jpg"
        else -> ".png"
    }
    val bytes = cr.openInputStream(uri)!!.use { it.readBytes() }
    return Triple("chat$ext", bytes, mime)
}

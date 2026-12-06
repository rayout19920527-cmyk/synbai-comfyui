package jp.synbai.h3.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage
import coil.request.ImageRequest
import jp.synbai.h3.api.Krea2FinalizeResult
import jp.synbai.h3.api.Krea2ReviewItem
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Field
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Hint
import jp.synbai.h3.ui.theme.Icon
import jp.synbai.h3.ui.theme.IconActionBtn
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.ProgressBar
import jp.synbai.h3.ui.theme.SectionHeader
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.TagPill
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** 16MP 生 PNG をスマホで直接デコードすると OOM しやすいため、検品表示は 1280px JPEG プレビューを使う。 */
private fun previewPath(item: Krea2ReviewItem): String {
    val base = item.thumb_url.ifBlank { item.url }
    return if (base.endsWith("thumb.jpg")) "$base?size=1280" else base
}

private val SWIPE_THRESHOLD = 110.dp

/**
 * ネイティブのスワイプ検品。右=合格 / 左=不合格 / 上=スキップ（下部丸ボタン併設）。
 * ダークルーム原則に従い、平常時は画像上に一切のオーバーレイを重ねない。
 */
@Composable
fun ImageReviewScreen(vm: ImageViewModel = viewModel(), onBack: () -> Unit) {
    val review by vm.review.collectAsState()
    val error by vm.error.collectAsState()
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val c = vm.client()
    val loader = remember(c) { c?.let { vm.app.imageLoader(it) } }

    var queue by remember { mutableStateOf<List<Krea2ReviewItem>>(emptyList()) }
    var index by remember { mutableStateOf(0) }
    var passed by remember { mutableStateOf<List<String>>(emptyList()) }
    var rejected by remember { mutableStateOf(0) }
    var skipped by remember { mutableStateOf(0) }
    var result by remember { mutableStateOf<Krea2FinalizeResult?>(null) }
    var album by remember { mutableStateOf("") }
    var working by remember { mutableStateOf(false) }
    var saveMsg by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) { vm.loadReview() }
    LaunchedEffect(review) {
        val r = review
        if (queue.isEmpty() && r != null && r.items.isNotEmpty()) queue = r.items
    }

    val density = LocalDensity.current
    val thresholdPx = with(density) { SWIPE_THRESHOLD.toPx() }
    val ax = remember { Animatable(0f) }
    val ay = remember { Animatable(0f) }
    LaunchedEffect(index) { ax.snapTo(0f); ay.snapTo(0f) }

    LaunchedEffect(index, queue) {
        val cl = c ?: return@LaunchedEffect
        val l = loader ?: return@LaunchedEffect
        for (k in 1..3) queue.getOrNull(index + k)?.let { nx ->
            l.enqueue(
                ImageRequest.Builder(ctx)
                    .data(cl.absolute(previewPath(nx)))
                    .size(1280, 1280)
                    .build(),
            )
        }
    }

    fun decide(verdict: String) {
        val item = queue.getOrNull(index) ?: return
        if (working) return
        when (verdict) {
            "pass" -> { passed = passed + item.sid; Sfx.tick() }
            "reject" -> { rejected++; Sfx.abort() }
            else -> { skipped++; Sfx.tick() }
        }
        index++
        scope.launch {
            runCatching { vm.verdict(item.sid, verdict) }
        }
    }

    val done = result != null
    val serverAllDecided = queue.isEmpty() && review?.active == true && (review?.total ?: 0) > 0
    val finished = (queue.isNotEmpty() && index >= queue.size) || serverAllDecided
    val counterBadge = if (!done && !finished && queue.isNotEmpty()) "${index + 1} / ${queue.size}" else null

    Column(Modifier.fillMaxSize()) {
        AppTopBar(
            title = "検品",
            badge = counterBadge,
            onBack = onBack,
        )

        Column(
            Modifier
                .fillMaxSize()
                .padding(horizontal = 16.dp),
        ) {
            error?.let {
                Text(it, color = Ink.Danger, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(bottom = 8.dp))
            }

            when {
                done -> {
                    val r = result!!
                    Spacer(Modifier.height(16.dp))
                    Panel(tone = Ink.Ok) {
                        SectionHeader("保存が完了しました", glyph = Glyph.CHECK, tint = Ink.Ok)
                        Spacer(Modifier.height(10.dp))
                        Text(r.summary.ifBlank { "合格 ${r.saved} 枚" }, color = Ink.Text, style = MaterialTheme.typography.bodyMedium)
                        saveMsg?.let {
                            Spacer(Modifier.height(6.dp))
                            Text(it, color = Ink.Accent, style = MaterialTheme.typography.bodySmall)
                        }
                        if (r.errors.isNotEmpty()) {
                            Spacer(Modifier.height(6.dp))
                            Text("! " + r.errors.take(3).joinToString(" / "), color = Ink.Danger, style = MaterialTheme.typography.bodySmall)
                        }
                        Spacer(Modifier.height(14.dp))
                        Btn("画像タブに戻る", { Sfx.tick(); onBack() }, color = Ink.Accent, primary = true, big = true, modifier = Modifier.fillMaxWidth())
                    }
                }

                finished -> {
                    Spacer(Modifier.height(16.dp))
                    Panel {
                        SectionHeader("すべての判定が終わりました", glyph = Glyph.SPARK)
                        Spacer(Modifier.height(10.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TagPill("合格 ${passed.size}", color = Ink.Ok)
                            TagPill("不合格 $rejected", color = Ink.Danger)
                            TagPill("スキップ $skipped", color = Ink.Warn)
                        }
                        Spacer(Modifier.height(14.dp))
                        Field(album, { album = it }, "アルバム名（空なら approved/日付/）")
                        Spacer(Modifier.height(14.dp))
                        if (working) {
                            ProgressBar(pct = 50f, showLabel = false)
                            Spacer(Modifier.height(6.dp))
                            Text("原寸 PNG を保存しています…", color = Ink.Accent, style = MaterialTheme.typography.bodySmall)
                        } else {
                            Btn(
                                "確定して端末に保存",
                                {
                                    scope.launch {
                                        working = true
                                        try {
                                            val out = vm.finalizeReview(album)
                                            result = out
                                            Sfx.clear()
                                            if (passed.isNotEmpty()) {
                                                val (ok, ng) = vm.saveManyToGallery(
                                                    passed.map { "/v1/krea2/images/$it" }, "h3img",
                                                )
                                                saveMsg = "端末に $ok 枚保存しました → Pictures/SynbaiH3" +
                                                    (if (ng > 0) "（失敗 $ng）" else "")
                                            } else if (serverAllDecided && out.saved > 0) {
                                                saveMsg = "サーバー側（Google Drive outputs/approved）に ${out.saved} 枚保存しました"
                                            } else {
                                                saveMsg = "合格画像が無いので端末保存をスキップしました"
                                            }
                                        } catch (e: Exception) {
                                            Sfx.gameover()
                                            saveMsg = "確定に失敗: ${e.message?.take(120)}"
                                        } finally {
                                            working = false
                                        }
                                    }
                                },
                                color = Ink.Accent,
                                primary = true,
                                big = true,
                                glyph = Glyph.DOWNLOAD,
                                modifier = Modifier.fillMaxWidth(),
                            )
                            Spacer(Modifier.height(8.dp))
                            Btn("破棄して戻る", { vm.cancelReview(); onBack() }, color = Ink.Danger, modifier = Modifier.fillMaxWidth())
                        }
                    }
                }

                queue.isEmpty() -> {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Icon(Glyph.IMAGE, Ink.TextFaint, 52.dp)
                            Spacer(Modifier.height(14.dp))
                            Hint("検品する画像がありません")
                        }
                    }
                }

                else -> {
                    val item = queue[index]
                    ProgressBar(
                        pct = (index.toFloat() / queue.size.coerceAtLeast(1) * 100f),
                        showLabel = false,
                    )
                    Spacer(Modifier.height(10.dp))

                    Box(Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
                        Box(
                            Modifier
                                .fillMaxSize()
                                .offset { IntOffset(ax.value.roundToInt(), ay.value.roundToInt()) }
                                .graphicsLayer { rotationZ = (ax.value / 40f).coerceIn(-14f, 14f) }
                                .clip(RoundedCornerShape(16.dp))
                                .border(1.dp, Ink.Line, RoundedCornerShape(16.dp))
                                .background(Ink.Bg)
                                .pointerInput(index) {
                                    detectDragGestures(
                                        onDrag = { change, delta ->
                                            change.consume()
                                            scope.launch {
                                                ax.snapTo(ax.value + delta.x)
                                                ay.snapTo(ay.value + delta.y)
                                            }
                                        },
                                        onDragEnd = {
                                            val x = ax.value
                                            val y = ay.value
                                            when {
                                                x > thresholdPx -> decide("pass")
                                                x < -thresholdPx -> decide("reject")
                                                y < -thresholdPx -> decide("skip")
                                                else -> scope.launch { ax.animateTo(0f); ay.animateTo(0f) }
                                            }
                                        },
                                        onDragCancel = {
                                            scope.launch { ax.animateTo(0f); ay.animateTo(0f) }
                                        },
                                    )
                                },
                            contentAlignment = Alignment.Center,
                        ) {
                            AsyncImage(
                                model = c?.let {
                                    ImageRequest.Builder(ctx)
                                        .data(it.absolute(previewPath(item)))
                                        .size(1280, 1280)
                                        .build()
                                },
                                contentDescription = null,
                                imageLoader = loader ?: coil.ImageLoader(vm.app),
                                contentScale = ContentScale.Fit,
                                modifier = Modifier.fillMaxSize(),
                            )
                        }

                        // ドラッグ中のみしきい値超過でスタンプ表示
                        val x = ax.value
                        val y = ay.value
                        val stamp = when {
                            x > thresholdPx -> Triple("合格", Ink.Ok, -10f)
                            x < -thresholdPx -> Triple("不合格", Ink.Danger, 10f)
                            y < -thresholdPx -> Triple("スキップ", Ink.Warn, 0f)
                            else -> null
                        }
                        stamp?.let { (label, col, rot) ->
                            Box(
                                Modifier
                                    .graphicsLayer { rotationZ = rot }
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(Ink.Bg.copy(alpha = 0.88f))
                                    .border(2.5.dp, col, RoundedCornerShape(12.dp))
                                    .padding(horizontal = 18.dp, vertical = 8.dp),
                            ) {
                                Text(label, color = col, style = MaterialTheme.typography.headlineMedium)
                            }
                        }
                    }

                    Spacer(Modifier.height(12.dp))
                    // 丸型判定アクションドック
                    Row(
                        Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceEvenly,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            IconActionBtn(
                                glyph = Glyph.CROSS,
                                tint = Ink.Danger,
                                containerColor = Ink.Danger.copy(alpha = 0.14f),
                                borderColor = Ink.Danger.copy(alpha = 0.5f),
                                size = 58.dp,
                                iconSize = 24.dp,
                                onClick = { decide("reject") },
                            )
                            Spacer(Modifier.height(4.dp))
                            Text("不合格", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                        }
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            IconActionBtn(
                                glyph = Glyph.SKIP,
                                tint = Ink.Warn,
                                containerColor = Ink.Warn.copy(alpha = 0.14f),
                                borderColor = Ink.Warn.copy(alpha = 0.45f),
                                size = 48.dp,
                                iconSize = 20.dp,
                                onClick = { decide("skip") },
                            )
                            Spacer(Modifier.height(4.dp))
                            Text("スキップ", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                        }
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            IconActionBtn(
                                glyph = Glyph.CHECK,
                                tint = Ink.Ok,
                                containerColor = Ink.Ok.copy(alpha = 0.14f),
                                borderColor = Ink.Ok.copy(alpha = 0.5f),
                                size = 58.dp,
                                iconSize = 24.dp,
                                onClick = { decide("pass") },
                            )
                            Spacer(Modifier.height(4.dp))
                            Text("合格", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(
                        Modifier.fillMaxWidth().padding(bottom = 12.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                    ) {
                        TagPill("合格 ${passed.size}", color = Ink.Ok)
                        TagPill("不合格 $rejected", color = Ink.Danger)
                        TagPill("スキップ $skipped", color = Ink.Warn)
                    }
                }
            }
        }
    }
}

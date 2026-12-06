package jp.synbai.h3.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import jp.synbai.h3.api.Job
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Hint
import jp.synbai.h3.ui.theme.Icon
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.ProgressBar
import jp.synbai.h3.ui.theme.SegmentedControl
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.StatusPill
import jp.synbai.h3.ui.theme.TagPill
import jp.synbai.h3.ui.theme.jobVisual

/** 履歴: 画像・動画ジョブ一覧。 */
@Composable
fun HomeScreen(vm: JobsViewModel, onOpen: (String) -> Unit) {
    val jobs by vm.jobs.collectAsState()
    val health by vm.health.collectAsState()
    val error by vm.error.collectAsState()
    val profile by vm.profile.collectAsState()
    val client = vm.client()
    val loader = remember(client) { client?.let { vm.app.imageLoader(it) } }
    var filter by remember { mutableStateOf("all") }

    val filtered = remember(jobs, filter) {
        when (filter) {
            "image" -> jobs.filter { it.kind == "image" }
            "video" -> jobs.filter { it.kind != "image" }
            else -> jobs
        }
    }

    val h = health
    val (linkText, linkColor) = when {
        error != null -> "未接続" to Ink.Danger
        h == null -> "確認中" to Ink.TextMute
        else -> {
            val vram = h.gpu?.vram_free_mb?.let { " ${it / 1024}G" } ?: ""
            "接続OK$vram" to Ink.Ok
        }
    }

    Column(Modifier.fillMaxSize()) {
        AppTopBar(
            title = "履歴",
            subtitle = profile?.let { "${it.name}  •  TE: ${health?.te_mode ?: "-"}" },
            trailing = {
                StatusPill(
                    text = linkText,
                    color = linkColor,
                    onClick = { vm.refreshNow() },
                )
            },
        )

        Column(
            Modifier
                .fillMaxSize()
                .padding(horizontal = 16.dp),
        ) {
            SegmentedControl(
                items = listOf(
                    "すべて (${jobs.size})" to "all",
                    "画像" to "image",
                    "動画" to "video",
                ),
                selected = filter,
                onSelect = { filter = it },
            )

            error?.let {
                Spacer(Modifier.height(8.dp))
                Text(it, color = Ink.Danger, style = MaterialTheme.typography.bodySmall)
            }
            Spacer(Modifier.height(12.dp))

            if (filtered.isEmpty()) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Box(
                            Modifier
                                .size(64.dp)
                                .clip(RoundedCornerShape(20.dp))
                                .background(Ink.SurfaceAlt)
                                .border(1.dp, Ink.Line, RoundedCornerShape(20.dp)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(Glyph.LOG, Ink.TextFaint, 28.dp)
                        }
                        Spacer(Modifier.height(16.dp))
                        Hint("まだ生成履歴がありません", color = Ink.Text)
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "「画像」または「動画」タブから生成を始められます",
                            color = Ink.TextMute,
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(filtered, key = { it.id }) { job ->
                        val preview = job.result?.poster_url ?: job.result?.thumb_urls?.firstOrNull()
                        JobCard(
                            job = job,
                            posterUrl = preview?.let { client?.absolute(it) },
                            loader = loader,
                            onOpen = { Sfx.tick(); onOpen(job.id) },
                            onCancel = { Sfx.abort(); vm.cancel(job.id) },
                            onDelete = { Sfx.tick(); vm.delete(job.id) },
                        )
                    }
                    item { Spacer(Modifier.height(16.dp)) }
                }
            }
        }
    }
}

@Composable
private fun JobCard(
    job: Job,
    posterUrl: String?,
    loader: coil.ImageLoader?,
    onOpen: () -> Unit,
    onCancel: () -> Unit,
    onDelete: () -> Unit,
) {
    val st = jobVisual(job)
    Panel(
        tone = if (job.isActive) Ink.Accent else Ink.Line,
        modifier = Modifier.clickable(enabled = job.state == "done", onClick = onOpen),
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (posterUrl != null && loader != null) {
                AsyncImage(
                    model = posterUrl,
                    imageLoader = loader,
                    contentDescription = null,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier
                        .size(56.dp, 76.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .border(1.dp, Ink.Line, RoundedCornerShape(10.dp)),
                )
            } else {
                Box(
                    Modifier
                        .size(56.dp, 76.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .background(st.color.copy(alpha = 0.12f))
                        .border(1.dp, st.color.copy(alpha = 0.3f), RoundedCornerShape(10.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    st.glyph?.let { Icon(it, st.color, 24.dp) }
                }
            }

            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    TagPill(job.kind.uppercase(), color = if (job.kind == "image") Ink.Accent else Ink.TextMute)
                    StatusPill(st.label, color = st.color)
                }
                Text(
                    job.label.ifBlank { "#" + job.id.takeLast(6) },
                    color = Ink.Text,
                    style = MaterialTheme.typography.titleSmall,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                job.result?.let { r ->
                    val meta = listOfNotNull(
                        r.resolution?.takeIf { it.isNotBlank() },
                        r.duration?.let { "%.1f秒".format(it) },
                        r.bytes?.let { "%.1fMB".format(it / 1048576.0) },
                    ).joinToString("  •  ")
                    if (meta.isNotBlank()) {
                        Text(meta, color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                    }
                }
            }
        }

        if (job.isActive) {
            Spacer(Modifier.height(10.dp))
            ProgressBar(pct = job.progress.pct.toFloat(), color = st.color)
            Text(
                "残り約 ${"%.1f".format(job.progress.eta_min)} 分 / ${job.progress.elapsed_sec.toInt()} 秒経過",
                color = Ink.TextMute,
                style = MaterialTheme.typography.labelSmall,
            )
        }
        job.error?.let {
            Spacer(Modifier.height(6.dp))
            Text(it.lines().first().take(120), color = Ink.Danger, style = MaterialTheme.typography.bodySmall)
        }
        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (job.isActive) {
                Btn("中断", onCancel, color = Ink.Danger, glyph = Glyph.STOP)
            } else {
                if (job.state == "done") {
                    Btn(
                        if (job.kind == "image") "ギャラリーを開く" else "動画を再生",
                        onOpen,
                        color = Ink.Accent,
                        primary = true,
                        glyph = if (job.kind == "image") Glyph.IMAGE else Glyph.PLAY,
                        modifier = Modifier.weight(1f),
                    )
                }
                Btn("削除", onDelete, color = Ink.TextMute, glyph = Glyph.TRASH)
            }
        }
    }
}

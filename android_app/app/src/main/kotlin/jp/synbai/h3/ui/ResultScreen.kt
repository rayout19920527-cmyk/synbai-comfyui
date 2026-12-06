package jp.synbai.h3.ui

import android.content.Intent
import androidx.annotation.OptIn
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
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
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.okhttp.OkHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.PlayerView
import coil.compose.AsyncImage
import coil.request.ImageRequest
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.SectionHeader
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.TagPill
import kotlinx.coroutines.launch

/** 生成結果の再生（動画）・閲覧（画像）と端末保存・共有。 */
@OptIn(markerClass = [UnstableApi::class])
@kotlin.OptIn(ExperimentalLayoutApi::class)
@Composable
fun ResultScreen(vm: JobsViewModel, id: String, onBack: () -> Unit = {}) {
    val jobs by vm.jobs.collectAsState()
    val job = jobs.firstOrNull { it.id == id } ?: vm.job(id)
    val client = vm.client()
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var msg by remember { mutableStateOf<String?>(null) }

    val videoUrl = job?.result?.video_url
    val imageUrls = job?.result?.image_urls ?: emptyList()
    val thumbUrls = job?.result?.thumb_urls ?: emptyList()

    Column(Modifier.fillMaxSize()) {
        AppTopBar(
            title = if (videoUrl == null) "画像結果" else "動画結果",
            badge = job?.kind?.uppercase(),
            onBack = onBack,
        )

        if (job == null || client == null || (videoUrl == null && imageUrls.isEmpty())) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("データがありません", color = Ink.Danger, style = MaterialTheme.typography.bodyMedium)
            }
            return
        }

        if (videoUrl == null) {
            val loader = remember(client) { vm.app.imageLoader(client) }
            var saving by remember { mutableStateOf(false) }
            Column(
                Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(job.label.ifBlank { "生成画像 (${imageUrls.size} 枚)" }, color = Ink.Text, style = MaterialTheme.typography.titleMedium)
                job.result?.let { r ->
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        TagPill("${imageUrls.size} 枚", color = Ink.Ok)
                        r.resolution?.takeIf { it.isNotBlank() }?.let { TagPill(it, color = Ink.TextMute) }
                        r.bytes?.let { TagPill("%.1fMB".format(it / 1048576.0), color = Ink.TextMute) }
                        r.seed?.let { TagPill("SEED $it", color = Ink.TextMute) }
                        r.elapsed?.let { TagPill("${it.toInt()}秒", color = Ink.TextMute) }
                    }
                }
                Btn(
                    if (saving) "原寸 PNG を保存中…" else "すべて端末に保存",
                    color = Ink.Accent,
                    primary = true,
                    big = true,
                    glyph = Glyph.DOWNLOAD,
                    enabled = !saving,
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        scope.launch {
                            saving = true
                            msg = "原寸 PNG を保存中…"
                            msg = try {
                                val (ok, ng) = vm.saveImagesToGallery(imageUrls, "h3img_${job.id}")
                                Sfx.clear()
                                "Pictures/SynbaiH3 に $ok 枚保存しました" + (if (ng > 0) "（失敗 $ng）" else "")
                            } catch (e: Exception) {
                                Sfx.gameover()
                                "保存失敗: ${e.message?.take(120)}"
                            } finally {
                                saving = false
                            }
                        }
                    },
                )
                msg?.let { Text(it, color = Ink.Accent, style = MaterialTheme.typography.bodySmall) }

                imageUrls.forEachIndexed { idx, imgUrl ->
                    val rawPreview = thumbUrls.getOrNull(idx)?.let {
                        if (it.endsWith("thumb.jpg")) "$it?size=1280" else it
                    } ?: imgUrl
                    AsyncImage(
                        model = ImageRequest.Builder(ctx).data(client.absolute(rawPreview)).size(1280, 1280).build(),
                        contentDescription = null,
                        imageLoader = loader,
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(380.dp)
                            .clip(RoundedCornerShape(14.dp))
                            .border(1.dp, Ink.Line, RoundedCornerShape(14.dp)),
                    )
                }

                Panel {
                    SectionHeader("プロンプト", glyph = Glyph.TEXT)
                    Spacer(Modifier.height(6.dp))
                    Text(job.params.prompt, color = Ink.Text, style = MaterialTheme.typography.bodySmall)
                }
                Spacer(Modifier.height(28.dp))
            }
            return
        }

        val url = client.absolute(videoUrl)
        val exoPlayer = remember(url) {
            val ds = OkHttpDataSource.Factory(client.okHttp)
            ExoPlayer.Builder(ctx).setMediaSourceFactory(DefaultMediaSourceFactory(ds)).build().apply {
                setMediaItem(MediaItem.fromUri(url))
                prepare()
                playWhenReady = true
            }
        }
        DisposableEffect(exoPlayer) { onDispose { exoPlayer.release() } }

        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(job.label.ifBlank { "生成動画" }, color = Ink.Text, style = MaterialTheme.typography.titleMedium)
            AndroidView(
                factory = { c -> PlayerView(c).apply { player = exoPlayer; useController = true } },
                modifier = Modifier
                    .fillMaxWidth()
                    .aspectRatio(9f / 16f)
                    .clip(RoundedCornerShape(16.dp))
                    .border(1.dp, Ink.Line, RoundedCornerShape(16.dp)),
            )
            job.result?.let { r ->
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    r.resolution?.takeIf { it.isNotBlank() }?.let { TagPill(it, color = Ink.TextMute) }
                    r.duration?.let { TagPill("%.1f秒".format(it), color = Ink.Accent) }
                    r.bytes?.let { TagPill("%.1fMB".format(it / 1048576.0), color = Ink.TextMute) }
                    r.seed?.let { TagPill("SEED $it", color = Ink.TextMute) }
                    r.elapsed?.let { TagPill("${it.toInt()}秒で生成", color = Ink.TextMute) }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Btn(
                    "端末に保存",
                    color = Ink.Accent,
                    primary = true,
                    big = true,
                    glyph = Glyph.DOWNLOAD,
                    modifier = Modifier.weight(1f),
                    onClick = {
                        scope.launch {
                            msg = "保存中…"
                            msg = try {
                                vm.saveVideoToGallery(job)
                                Sfx.clear()
                                "Movies/SynbaiH3 に保存しました"
                            } catch (e: Exception) {
                                Sfx.gameover()
                                "保存失敗: ${e.message}"
                            }
                        }
                    },
                )
                Btn(
                    "共有",
                    color = Ink.Accent,
                    big = true,
                    glyph = Glyph.SHARE,
                    onClick = {
                        scope.launch {
                            try {
                                val uri = vm.saveVideoToGallery(job)
                                val i = Intent(Intent.ACTION_SEND).apply {
                                    type = "video/mp4"
                                    putExtra(Intent.EXTRA_STREAM, uri)
                                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                                }
                                ctx.startActivity(Intent.createChooser(i, "共有"))
                            } catch (e: Exception) {
                                msg = "共有失敗: ${e.message}"
                            }
                        }
                    },
                )
            }
            msg?.let { Text(it, color = Ink.Accent, style = MaterialTheme.typography.bodySmall) }
            Panel {
                SectionHeader("プロンプト", glyph = Glyph.TEXT)
                Spacer(Modifier.height(6.dp))
                Text(job.params.prompt, color = Ink.Text, style = MaterialTheme.typography.bodySmall)
            }
            Spacer(Modifier.height(28.dp))
        }
    }
}

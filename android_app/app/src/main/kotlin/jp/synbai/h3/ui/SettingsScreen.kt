package jp.synbai.h3.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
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
import androidx.compose.ui.unit.dp
import jp.synbai.h3.ServerProfile
import jp.synbai.h3.api.H3Client
import jp.synbai.h3.api.H3Json
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Field
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.SectionHeader
import jp.synbai.h3.ui.theme.SegmentedControl
import jp.synbai.h3.ui.theme.SettingSwitchRow
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.StatusPill
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.Request

/** pair.json を取りに行き (baseUrl, token, backend) を返す。DNS 伝播遅延などの一過性通信失敗のみ 1 回リトライ。 */
private fun fetchPair(rawPairUrl: String): Triple<String, String, String> {
    val pairUrl = rawPairUrl.trim().replace("\n", "").replace("\r", "")
    require(pairUrl.startsWith("http") && "/dl/" in pairUrl) { "URL の形が違います（https://…/dl/xxxx/pair.json）" }
    val base = pairUrl.substringBefore("/dl/")
    val client = OkHttpClient.Builder()
        .connectTimeout(20, java.util.concurrent.TimeUnit.SECONDS)
        .readTimeout(20, java.util.concurrent.TimeUnit.SECONDS)
        .build()
    var lastErr: Exception? = null
    for (attempt in 1..2) {
        try {
            client.newCall(Request.Builder().url(pairUrl).build()).execute().use { r ->
                if (!r.isSuccessful) {
                    if (r.code in setOf(502, 503, 530) && attempt < 2) {
                        Thread.sleep(2500)
                        return@use
                    }
                    throw IllegalStateException("HTTP ${r.code}（ペアリングは 1 回だけ有効。Colab 起動セルを再実行してください）")
                }
                val body = r.body?.string() ?: throw IllegalStateException("本文なし")
                val obj = H3Json.parseToJsonElement(body).jsonObject
                val tok = obj["token"]?.jsonPrimitive?.content
                    ?: throw IllegalStateException("token がありません")
                val backend = obj["backend"]?.jsonPrimitive?.content ?: ""
                return Triple(base, tok, backend)
            }
        } catch (e: java.io.IOException) {
            lastErr = e
            if (attempt < 2) {
                Thread.sleep(2500)
                continue
            }
            throw e
        }
    }
    throw (lastErr ?: IllegalStateException("ペアリングに接続できませんでした"))
}

/** 設定: 接続状況・サーバープロファイル・効果音。 */
@Composable
fun SettingsScreen(vm: JobsViewModel, onSaved: () -> Unit = {}) {
    val scope = rememberCoroutineScope()
    val profiles by vm.settings.profiles.collectAsState(initial = emptyList())
    val activeName by vm.settings.activeName.collectAsState(initial = "")
    val sfxOn by vm.settings.sfxEnabled.collectAsState(initial = true)
    val health by vm.health.collectAsState()
    val connError by vm.error.collectAsState()

    var editing by remember { mutableStateOf("Colab") }
    var initializedSlot by remember { mutableStateOf(false) }
    var url by remember { mutableStateOf("") }
    var token by remember { mutableStateOf("") }
    var syncUrl by remember { mutableStateOf("") }
    var autoSync by remember { mutableStateOf(true) }
    var msg by remember { mutableStateOf<String?>(null) }
    var msgIsError by remember { mutableStateOf(false) }
    var msgIsOk by remember { mutableStateOf(false) }
    var pairUrl by remember { mutableStateOf("") }

    LaunchedEffect(activeName) {
        if (!initializedSlot && activeName.isNotBlank()) {
            editing = activeName
            initializedSlot = true
        }
    }
    LaunchedEffect(editing, profiles) {
        val p = profiles.firstOrNull { it.name == editing }
        url = p?.baseUrl ?: ""
        token = p?.token ?: ""
        syncUrl = p?.syncUrl ?: ""
        autoSync = p?.autoSync ?: (editing == "Colab")
    }

    val (stLabel, stColor) = when {
        activeName.isBlank() -> "未設定" to Ink.TextMute
        connError != null -> "未接続" to Ink.Danger
        health != null -> "接続中" to Ink.Ok
        else -> "確認中" to Ink.TextMute
    }

    Column(Modifier.fillMaxSize()) {
        AppTopBar(title = "設定", subtitle = "サーバー接続とアプリ動作")

        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            // ---- 1. 現在の接続ステータス ----
            Panel {
                SectionHeader(
                    title = "接続ステータス",
                    subtitle = activeName.ifBlank { "接続先が未選択です" },
                    glyph = Glyph.LINK,
                    tint = stColor,
                    trailing = {
                        StatusPill(text = stLabel, color = stColor, onClick = { vm.refreshNow() })
                    },
                )
                health?.let { h ->
                    Spacer(Modifier.height(8.dp))
                    val gpuInfo = h.gpu?.let { g ->
                        val free = g.vram_free_mb?.let { "${it / 1024}GB 空き" } ?: ""
                        "${g.name?.substringAfter(": ") ?: "GPU"}  $free".trim()
                    } ?: "-"
                    Text(
                        "バックエンド: ${h.backend}  •  TE: ${h.te_mode}\nGPU: $gpuInfo",
                        color = Ink.TextMute,
                        style = MaterialTheme.typography.labelSmall,
                    )
                }
            }

            // ---- 2. サーバー設定 ----
            Panel {
                SectionHeader(
                    title = "サーバー接続",
                    subtitle = "プロファイルを選んでペアリングまたは URL を保存",
                    glyph = Glyph.SLIDERS,
                )
                Spacer(Modifier.height(12.dp))
                SegmentedControl(
                    items = listOf(
                        "Colab" to "Colab",
                        "Pod" to "Pod",
                        "PC" to "PC",
                        "Tunnel" to "PC-tunnel",
                    ),
                    selected = editing,
                    onSelect = { editing = it },
                )
                Spacer(Modifier.height(12.dp))

                Field(pairUrl, { pairUrl = it }, "ペアリング URL（https://…/dl/xxxx/pair.json）")
                Spacer(Modifier.height(8.dp))
                Btn(
                    "ペアリング URL から取り込む",
                    color = Ink.Accent,
                    glyph = Glyph.LINK,
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        scope.launch {
                            msgIsError = false; msgIsOk = false
                            msg = "ペアリング中…"
                            try {
                                val (base, tok, backend) = withContext(Dispatchers.IO) { fetchPair(pairUrl) }
                                url = base; token = tok
                                Sfx.clear()
                                val bk = if (backend.isNotBlank()) " [$backend]" else ""
                                msgIsOk = true
                                msg = "取り込み完了$bk。「保存して使う」を押してください"
                            } catch (e: Exception) {
                                Sfx.gameover()
                                msgIsError = true
                                msg = "ペアリング失敗: ${e.message?.take(160)}"
                            }
                        }
                    },
                )

                Spacer(Modifier.height(12.dp))
                Field(url, { url = it }, "サーバー URL（例 https://xxxx.trycloudflare.com）")
                Spacer(Modifier.height(8.dp))
                Field(token, { token = it }, "H3_APP_TOKEN", password = true)
                Spacer(Modifier.height(10.dp))

                SettingSwitchRow(
                    title = "Colab URL 自動同期（Google Drive）",
                    subtitle = "起動時・切断時に暗号化ポインタから新 URL を自動取得",
                    checked = autoSync,
                    onCheckedChange = { autoSync = it },
                )
                if (autoSync) {
                    Spacer(Modifier.height(8.dp))
                    Field(
                        syncUrl,
                        { syncUrl = it },
                        if (editing == "Colab") "同期 URL（空欄で既定 Drive ポインタを自動使用）" else "同期 URL（Drive 共有リンク / File ID）",
                    )
                    Spacer(Modifier.height(8.dp))
                    Btn(
                        "今すぐ最新 URL に同期",
                        color = Ink.Accent,
                        glyph = Glyph.REFRESH,
                        modifier = Modifier.fillMaxWidth(),
                        onClick = {
                            scope.launch {
                                msgIsError = false; msgIsOk = false
                                msg = "Google Drive から最新 URL を同期中…"
                                val kind = when (editing) {
                                    "Colab" -> "colab"
                                    "Pod" -> "pod"
                                    "PC-tunnel" -> "pc-tunnel"
                                    else -> "pc-tailnet"
                                }
                                val probe = ServerProfile(editing, url.trim(), kind, token.trim(), syncUrl.trim(), autoSync)
                                val sr = vm.app.tryAutoSyncEndpoint(force = true, overrideProfile = probe)
                                if (sr.error) {
                                    Sfx.gameover()
                                    msgIsError = true
                                    msg = sr.message
                                } else {
                                    sr.url?.let { url = it }
                                    Sfx.clear()
                                    msgIsOk = true
                                    msg = sr.message
                                    if (sr.updated) {
                                        onSaved()
                                        vm.refreshNow()
                                    }
                                }
                            }
                        },
                    )
                }
                Spacer(Modifier.height(12.dp))

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Btn(
                        "接続テスト",
                        color = Ink.Accent,
                        glyph = Glyph.REFRESH,
                        modifier = Modifier.weight(1f),
                        onClick = {
                            scope.launch {
                                msgIsError = false; msgIsOk = false
                                msg = "接続テスト中…"
                                try {
                                    val h = H3Client(url.trim(), token.trim()).api.health()
                                    Sfx.clear()
                                    msgIsOk = true
                                    msg = "接続 OK: ${h.backend} / ComfyUI=${h.comfy.h3} / VRAM 空き ${h.gpu?.vram_free_mb ?: "-"}MB"
                                } catch (e: Exception) {
                                    Sfx.gameover()
                                    msgIsError = true
                                    msg = "接続失敗: ${e.message?.take(160)}"
                                }
                            }
                        },
                    )
                    Btn(
                        "保存して使う",
                        color = Ink.Accent,
                        primary = true,
                        glyph = Glyph.CHECK,
                        modifier = Modifier.weight(1f),
                        onClick = {
                            scope.launch {
                                val cleanUrl = url.trim().trimEnd('/')
                                if (!(cleanUrl.startsWith("http://") || cleanUrl.startsWith("https://"))) {
                                    Sfx.gameover()
                                    msgIsError = true; msgIsOk = false
                                    msg = "URL は http:// または https:// で始まる値を入力してください"
                                    return@launch
                                }
                                val kind = when (editing) {
                                    "Colab" -> "colab"
                                    "Pod" -> "pod"
                                    "PC-tunnel" -> "pc-tunnel"
                                    else -> "pc-tailnet"
                                }
                                val saved = ServerProfile(editing, cleanUrl, kind, token.trim(), syncUrl.trim(), autoSync)
                                val next = profiles.filter { it.name != editing } + saved
                                vm.settings.saveProfiles(next, editing)
                                vm.app.clientFor(saved)
                                onSaved()
                                msgIsError = false; msgIsOk = true
                                msg = "保存して「$editing」を使う先にしました"
                                vm.refreshNow()
                            }
                        },
                    )
                }

                msg?.let { m ->
                    val col = when {
                        msgIsError -> Ink.Danger
                        msgIsOk -> Ink.Ok
                        else -> Ink.Accent
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clip(MaterialTheme.shapes.small)
                            .background(col.copy(alpha = 0.12f))
                            .border(1.dp, col.copy(alpha = 0.35f), MaterialTheme.shapes.small)
                            .padding(horizontal = 12.dp, vertical = 9.dp),
                    ) {
                        Text(m, color = col, style = MaterialTheme.typography.bodySmall)
                    }
                }

                Spacer(Modifier.height(8.dp))
                Text(
                    "トークンは端末の AndroidKeyStore で暗号化して保存されます。",
                    color = Ink.TextFaint,
                    style = MaterialTheme.typography.labelSmall,
                )
            }

            // ---- 3. アプリ設定 ----
            Panel {
                SettingSwitchRow(
                    title = "操作効果音",
                    subtitle = "タップや完了時に軽いフィードバック音を鳴らす",
                    checked = sfxOn,
                    onCheckedChange = { on ->
                        scope.launch {
                            vm.settings.setSfx(on)
                            Sfx.enabled = on
                            if (on) Sfx.tick()
                        }
                    },
                )
            }

            Spacer(Modifier.height(12.dp))
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                Text("SYNBAI H3 Colab  v2.5.1", color = Ink.TextFaint, style = MaterialTheme.typography.labelSmall)
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import jp.synbai.h3.api.Krea2LoraItem
import jp.synbai.h3.api.asDoubles
import jp.synbai.h3.api.rangeHi
import jp.synbai.h3.api.rangeIsInt
import jp.synbai.h3.api.rangeLo
import jp.synbai.h3.ui.theme.AppTopBar
import jp.synbai.h3.ui.theme.Btn
import jp.synbai.h3.ui.theme.Field
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Icon
import jp.synbai.h3.ui.theme.IconActionBtn
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Loading
import jp.synbai.h3.ui.theme.Panel
import jp.synbai.h3.ui.theme.SectionHeader
import jp.synbai.h3.ui.theme.SegmentedControl
import jp.synbai.h3.ui.theme.SettingSwitchRow
import jp.synbai.h3.ui.theme.Sfx
import jp.synbai.h3.ui.theme.TagPill
import kotlin.math.abs
import kotlin.math.roundToInt

/**
 * IMAGE の設定: LoRA チェーン / チェックポイント / チューニング / シチュ・ストック。
 */
@Composable
fun ImageSettingsScreen(vm: ImageViewModel = viewModel(), onBack: () -> Unit) {
    val tuning by vm.tuning.collectAsState()
    val ckpt by vm.ckpt.collectAsState()
    val loras by vm.loras.collectAsState()
    val scenes by vm.scenes.collectAsState()
    val caps by vm.caps.collectAsState()
    val llm by vm.llm.collectAsState()
    val error by vm.error.collectAsState()
    val note by vm.note.collectAsState()

    LaunchedEffect(Unit) { vm.loadSettings() }

    Column(Modifier.fillMaxSize()) {
        AppTopBar(title = "画像の設定", onBack = onBack)

        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            error?.let { Text(it, color = Ink.Danger, style = MaterialTheme.typography.bodySmall) }
            note?.let {
                Box(
                    Modifier
                        .fillMaxWidth()
                        .clip(MaterialTheme.shapes.small)
                        .background(Ink.AccentSoft)
                        .border(1.dp, Ink.Accent.copy(alpha = 0.35f), MaterialTheme.shapes.small)
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                ) {
                    Text(it, color = Ink.Text, style = MaterialTheme.typography.bodySmall)
                }
            }
            if (tuning == null && loras == null) {
                Spacer(Modifier.height(16.dp))
                Loading("サーバーから設定を読み込み中…")
                return@Column
            }

            // ---- 画像エンジン切替（統合サーバー時のみ）----
            val engines = caps?.engines ?: emptyList()
            if (engines.size >= 2) {
                val curEng = caps?.engine_current?.ifBlank { engines.first() } ?: engines.first()
                Panel {
                    SectionHeader(
                        title = "画像エンジン",
                        subtitle = "切替時にモデル・LoRA・チューニング一覧も自動連動します",
                        glyph = Glyph.SPARK,
                    )
                    Spacer(Modifier.height(10.dp))
                    SegmentedControl(
                        items = engines.map { eng -> (if (eng == "krea2") "KREA2" else "H3 IMAGE") to eng },
                        selected = curEng,
                        onSelect = { vm.setEngine(it) },
                    )
                }
            }

            // ---- 会話 LLM モデル切替（Grok / Hermes / Skyfall / 無料枠）----
            llm?.takeIf { it.presets.isNotEmpty() }?.let { lm ->
                var apiKeyInput by remember { mutableStateOf("") }
                Panel {
                    SectionHeader(
                        title = "会話 LLM モデル",
                        subtitle = "日本語→英語プロンプト生成と動画翻訳に使う AI を選択",
                        glyph = Glyph.TEXT,
                        trailing = {
                            TagPill(
                                if (lm.has_key) "キー設定済み" else "キー未設定",
                                color = if (lm.has_key) Ink.Ok else Ink.Danger,
                            )
                        },
                    )
                    if (!lm.has_key) {
                        Spacer(Modifier.height(8.dp))
                        Box(
                            Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(Ink.Danger.copy(alpha = 0.12f))
                                .border(1.dp, Ink.Danger.copy(alpha = 0.45f), RoundedCornerShape(10.dp))
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                        ) {
                            Text(
                                "サーバー側で OpenRouter API キーが未設定です。Colab 左メニュー「🔑 Secrets」のノートブックアクセスを ON にするか、下の欄から直接登録してください。",
                                color = Ink.Danger,
                                style = MaterialTheme.typography.labelSmall,
                            )
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        lm.presets.forEach { pr ->
                            val sel = pr.id == lm.current
                            Row(
                                Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(if (sel) Ink.AccentSoft else Ink.SurfaceAlt)
                                    .border(
                                        1.dp,
                                        if (sel) Ink.Accent.copy(alpha = 0.6f) else Ink.Line,
                                        RoundedCornerShape(10.dp),
                                    )
                                    .clickable { if (!sel) { Sfx.tick(); vm.setLlm(pr.id) } }
                                    .padding(horizontal = 12.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                Box(
                                    Modifier
                                        .size(20.dp)
                                        .clip(CircleShape)
                                        .background(if (sel) Ink.Accent else Ink.SurfaceHigh),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    if (sel) Icon(Glyph.CHECK, Ink.OnAccent, 12.dp)
                                }
                                Column(Modifier.weight(1f)) {
                                    Text(
                                        pr.label,
                                        color = if (sel) Ink.Text else Ink.TextMute,
                                        style = MaterialTheme.typography.titleSmall,
                                    )
                                    if (pr.note.isNotBlank()) {
                                        Text(
                                            pr.note,
                                            color = Ink.TextMute,
                                            style = MaterialTheme.typography.labelSmall,
                                        )
                                    }
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Field(
                        apiKeyInput,
                        { apiKeyInput = it },
                        if (lm.has_key) "OpenRouter API キーを変更する場合のみ入力（sk-or-v1-...）" else "OpenRouter API キーを入力（sk-or-v1-...）",
                        password = true,
                    )
                    Spacer(Modifier.height(8.dp))
                    Btn(
                        "OpenRouter API キーを保存",
                        onClick = {
                            vm.saveLlmApiKey(apiKeyInput)
                            apiKeyInput = ""
                        },
                        color = Ink.Accent,
                        primary = !lm.has_key,
                        enabled = apiKeyInput.isNotBlank(),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }

            LoraSection(vm)

            // ---- チェックポイント ----
            ckpt?.let { cp ->
                Panel {
                    SectionHeader(
                        title = "チェックポイント",
                        subtitle = "Google Drive の checkpoints/ に追加したモデルも自動反映",
                        glyph = Glyph.IMAGE,
                        trailing = {
                            Btn("既定に戻す", { vm.setCheckpoint(null) }, color = Ink.TextMute)
                        },
                    )
                    Spacer(Modifier.height(10.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        cp.available.forEach { name ->
                            val sel = name == cp.current
                            Row(
                                Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(if (sel) Ink.AccentSoft else Ink.SurfaceAlt)
                                    .border(
                                        1.dp,
                                        if (sel) Ink.Accent.copy(alpha = 0.6f) else Ink.Line,
                                        RoundedCornerShape(10.dp),
                                    )
                                    .clickable { Sfx.tick(); vm.setCheckpoint(name) }
                                    .padding(horizontal = 12.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                Box(
                                    Modifier
                                        .size(20.dp)
                                        .clip(CircleShape)
                                        .background(if (sel) Ink.Accent else Ink.SurfaceHigh),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    if (sel) Icon(Glyph.CHECK, Ink.OnAccent, 12.dp)
                                }
                                Text(
                                    (if (name == cp.default) "★ " else "") + name,
                                    color = if (sel) Ink.Text else Ink.TextMute,
                                    style = MaterialTheme.typography.bodySmall,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f),
                                )
                            }
                        }
                    }
                }
            }

            TuningSection(vm)

            // ---- シチュ・ストック ----
            scenes?.let { sc ->
                var input by remember { mutableStateOf("") }
                Panel {
                    SectionHeader(
                        title = "シチュ・ストック",
                        subtitle = "おまかせ生成のネタ帳（未使用から優先選択）",
                        glyph = Glyph.LOG,
                        trailing = {
                            TagPill(
                                "残り ${sc.unused} / ${sc.total}",
                                color = if (sc.unused <= 4) Ink.Danger else Ink.Accent,
                            )
                        },
                    )
                    if (sc.scenes.isNotEmpty()) {
                        Spacer(Modifier.height(8.dp))
                        Column(
                            Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(Ink.SurfaceAlt)
                                .padding(10.dp),
                            verticalArrangement = Arrangement.spacedBy(2.dp),
                        ) {
                            sc.scenes.takeLast(3).forEach {
                                Text("・$it", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall,
                                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Field(input, { input = it }, "追加するシチュ（1 行 1 件）", minLines = 2)
                    Spacer(Modifier.height(10.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Btn("追加", {
                            val lines = input.split('\n', ';', '；').map { it.trim() }.filter { it.isNotEmpty() }
                            if (lines.isNotEmpty()) { vm.addScenes(lines); input = "" }
                        }, color = Ink.Accent, primary = true, enabled = input.isNotBlank())
                        Btn("使用済みリセット", { vm.resetScenes(false) }, color = Ink.TextMute)
                        Btn("初期化", { vm.resetScenes(true) }, color = Ink.Danger)
                    }
                }
            }
            Spacer(Modifier.height(36.dp))
        }
    }
}

@Composable
private fun LoraSection(vm: ImageViewModel) {
    val loras by vm.loras.collectAsState()
    val data = loras ?: return
    var stack by remember(data.stack) { mutableStateOf(data.stack) }
    val dirty = stack != data.stack

    Panel {
        SectionHeader(
            title = "LoRA チェーン",
            subtitle = "上から順に適用。顔 LoRA は強くしすぎないのがコツ",
            glyph = Glyph.SPARK,
            trailing = { TagPill("${stack.size} 件", color = if (stack.isEmpty()) Ink.TextMute else Ink.Accent) },
        )
        Spacer(Modifier.height(10.dp))
        if (stack.isEmpty()) {
            Text("適用中の LoRA はありません", color = Ink.TextMute, style = MaterialTheme.typography.bodySmall)
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                stack.forEachIndexed { i, it0 ->
                    val cand = data.candidates.firstOrNull { it.file == it0.file }
                    Column(
                        Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(Ink.SurfaceAlt)
                            .border(1.dp, Ink.Line, RoundedCornerShape(12.dp))
                            .padding(10.dp),
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TagPill("#${i + 1}", color = Ink.Accent)
                            Text(
                                "${cand?.emoji ?: ""}${cand?.name ?: it0.file}",
                                color = Ink.Text,
                                style = MaterialTheme.typography.bodySmall,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f),
                            )
                            IconActionBtn(
                                glyph = Glyph.CROSS,
                                tint = Ink.Danger,
                                size = 30.dp,
                                iconSize = 13.dp,
                                onClick = { stack = stack.filterIndexed { k, _ -> k != i } },
                            )
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                "%.2f".format(it0.strength),
                                color = Ink.Accent,
                                style = MaterialTheme.typography.labelMedium,
                                modifier = Modifier.width(44.dp),
                            )
                            Slider(
                                value = it0.strength.toFloat(),
                                valueRange = 0f..2f,
                                steps = 39,
                                onValueChange = { v ->
                                    stack = stack.mapIndexed { k, e ->
                                        if (k == i) e.copy(strength = (v * 20).roundToInt() / 20.0) else e
                                    }
                                },
                                colors = SliderDefaults.colors(
                                    thumbColor = Ink.Accent,
                                    activeTrackColor = Ink.Accent,
                                    inactiveTrackColor = Ink.SurfaceHigh,
                                ),
                                modifier = Modifier.weight(1f),
                            )
                        }
                        cand?.trigger?.takeIf { it.isNotBlank() }?.let {
                            Text("trigger: $it", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                        }
                    }
                }
            }
        }

        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Btn(
                if (dirty) "変更を適用" else "適用済み",
                { vm.putLoras(stack) },
                color = Ink.Accent,
                primary = dirty,
                enabled = dirty,
                modifier = Modifier.weight(1f),
            )
            Btn("すべて外す", { stack = emptyList(); vm.clearLoras() }, color = Ink.Danger)
        }

        if (data.candidates.isNotEmpty()) {
            Spacer(Modifier.height(14.dp))
            Text("候補から追加", color = Ink.TextMute, style = MaterialTheme.typography.labelMedium)
            Spacer(Modifier.height(6.dp))
            var lastLabel = ""
            Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                data.candidates.forEach { cd ->
                    val label = cd.category_label.ifBlank { "未分類" }
                    if (label != lastLabel) {
                        lastLabel = label
                        Spacer(Modifier.height(4.dp))
                        Text("${cd.emoji} $label", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
                    }
                    val already = stack.any { it.file == cd.file }
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(if (already) Ink.Surface else Ink.SurfaceAlt)
                            .border(
                                1.dp,
                                if (already) Ink.Line else Ink.LineStrong,
                                RoundedCornerShape(10.dp),
                            )
                            .clickable(enabled = !already) {
                                Sfx.tick()
                                stack = stack + Krea2LoraItem(file = cd.file, strength = 0.8)
                            }
                            .padding(horizontal = 12.dp, vertical = 9.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            cd.name,
                            color = if (already) Ink.TextFaint else Ink.Text,
                            style = MaterialTheme.typography.bodySmall,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                        Icon(if (already) Glyph.CHECK else Glyph.PLUS, if (already) Ink.TextFaint else Ink.Accent, 16.dp)
                    }
                }
            }
        }
    }
}

@Composable
private fun TuningSection(vm: ImageViewModel) {
    val tuning by vm.tuning.collectAsState()
    val t = tuning ?: return
    val eff = t.effective.asDoubles()
    val def = t.defaults.asDoubles()

    Panel {
        SectionHeader(
            title = "詳細チューニング",
            subtitle = t.presets.values.takeIf { it.isNotEmpty() }?.joinToString(" / "),
            glyph = Glyph.SLIDERS,
            trailing = { Btn("既定に戻す", { vm.resetTuning() }, color = Ink.TextMute) },
        )
        Spacer(Modifier.height(10.dp))
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            t.range.keys.sorted().forEach { key ->
                val r = t.range[key] ?: return@forEach
                if (r.size < 2) return@forEach
                val lo = r.rangeLo()
                val hi = r.rangeHi()
                if (hi <= lo) return@forEach
                val cur = eff[key] ?: lo
                val base = def[key]
                val changed = base != null && abs(cur - base) > 1e-9
                val isInt = r.rangeIsInt()
                if (isInt && lo == 0.0 && hi == 1.0) {
                    SettingSwitchRow(
                        title = key.removePrefix("krea2_"),
                        subtitle = if (changed) "既定値から変更中" else null,
                        checked = cur.roundToInt() == 1,
                        onCheckedChange = { on -> vm.setTuning(key, if (on) 1.0 else 0.0) },
                    )
                } else {
                    TuningRow(key, cur, lo, hi, isInt, changed) { v -> vm.setTuning(key, v) }
                }
            }
        }
    }
}

@Composable
private fun TuningRow(
    key: String,
    cur: Double,
    lo: Double,
    hi: Double,
    whole: Boolean,
    changed: Boolean,
    onCommit: (Double) -> Unit,
) {
    var v by remember(key, cur) { mutableStateOf(cur.toFloat()) }
    val steps = if (whole) (hi - lo).roundToInt() - 1 else 0
    val accentCol = if (changed) Ink.Warn else Ink.Accent
    Column(Modifier.fillMaxWidth()) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                key.removePrefix("krea2_"),
                color = if (changed) Ink.Warn else Ink.Text,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            TagPill(
                text = if (whole) v.roundToInt().toString() else "%.2f".format(v),
                color = if (changed) Ink.Warn else Ink.TextMute,
            )
        }
        Slider(
            value = v,
            onValueChange = { v = it },
            valueRange = lo.toFloat()..hi.toFloat(),
            steps = if (steps > 0) steps else 0,
            onValueChangeFinished = {
                onCommit(if (whole) v.roundToInt().toDouble() else (v * 100).roundToInt() / 100.0)
            },
            colors = SliderDefaults.colors(
                thumbColor = accentCol,
                activeTrackColor = accentCol,
                inactiveTrackColor = Ink.SurfaceHigh,
            ),
        )
    }
}

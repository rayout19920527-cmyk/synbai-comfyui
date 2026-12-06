package jp.synbai.h3.ui.theme

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import jp.synbai.h3.api.Job

/* --------------------------------------------------------------- ヘッダー */

/** 統一アプリトップバー。戻るボタン・タイトル・エンジンバッジ・右端アクションを揃える。 */
@Composable
fun AppTopBar(
    title: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    badge: String? = null,
    badgeColor: Color = Ink.Accent,
    onBack: (() -> Unit)? = null,
    trailing: @Composable RowScope.() -> Unit = {},
) {
    Row(
        modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        if (onBack != null) {
            IconActionBtn(glyph = Glyph.ARROW_LEFT, onClick = onBack)
        }
        Column(Modifier.weight(1f)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    title,
                    color = Ink.Text,
                    style = MaterialTheme.typography.titleLarge,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                if (!badge.isNullOrBlank()) {
                    TagPill(text = badge, color = badgeColor)
                }
            }
            if (!subtitle.isNullOrBlank()) {
                Text(
                    subtitle,
                    color = Ink.TextMute,
                    style = MaterialTheme.typography.labelSmall,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            content = trailing,
        )
    }
}

/** タップしやすい 40dp 丸型アイコンボタン。 */
@Composable
fun IconActionBtn(
    glyph: Glyph,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    tint: Color = Ink.Text,
    containerColor: Color = Ink.SurfaceAlt,
    borderColor: Color = Ink.Line,
    enabled: Boolean = true,
    size: Dp = 40.dp,
    iconSize: Dp = 18.dp,
) {
    val src = remember { MutableInteractionSource() }
    val pressed by src.collectIsPressedAsState()
    val scale by animateFloatAsState(if (pressed && enabled) 0.92f else 1f, tween(90), label = "icb")
    Box(
        modifier
            .size(size)
            .graphicsLayer { scaleX = scale; scaleY = scale }
            .clip(CircleShape)
            .background(if (enabled) containerColor else Ink.Surface)
            .border(1.dp, if (enabled) borderColor else Ink.Line.copy(alpha = 0.5f), CircleShape)
            .clickable(enabled = enabled, interactionSource = src, indication = null) {
                Sfx.tick()
                onClick()
            },
        contentAlignment = Alignment.Center,
    ) {
        Icon(glyph, if (enabled) tint else Ink.TextFaint, iconSize)
    }
}

/* ------------------------------------------------------------------ 面 */

/** モダンカードパネル。角丸 16dp・自然な余白・控えめな境界線。 */
@Composable
fun Panel(
    modifier: Modifier = Modifier,
    tone: Color = Ink.Line,
    padded: Boolean = true,
    content: @Composable ColumnScope.() -> Unit,
) {
    val edge = if (tone == Ink.Line) Ink.Line else tone.copy(alpha = 0.45f)
    val bg = if (tone == Ink.Line) Ink.Surface else Ink.Surface
    Column(
        modifier
            .fillMaxWidth()
            .clip(MaterialTheme.shapes.medium)
            .background(bg)
            .border(1.dp, edge, MaterialTheme.shapes.medium)
            .let { if (padded) it.padding(16.dp) else it },
        content = content,
    )
}

/** カード内の見出し行。 */
@Composable
fun SectionHeader(
    title: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    glyph: Glyph? = null,
    tint: Color = Ink.Accent,
    trailing: @Composable RowScope.() -> Unit = {},
) {
    Row(
        modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (glyph != null) {
            Box(
                Modifier
                    .size(28.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(tint.copy(alpha = 0.14f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(glyph, tint, 15.dp)
            }
        }
        Column(Modifier.weight(1f)) {
            Text(title, color = Ink.Text, style = MaterialTheme.typography.titleSmall)
            if (!subtitle.isNullOrBlank()) {
                Text(subtitle, color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
            }
        }
        trailing()
    }
}

/* --------------------------------------------------------------- バッジ */

/** 小さなピル型タグ。 */
@Composable
fun TagPill(
    text: String,
    color: Color = Ink.Accent,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier
            .clip(CircleShape)
            .background(color.copy(alpha = 0.15f))
            .border(1.dp, color.copy(alpha = 0.35f), CircleShape)
            .padding(horizontal = 8.dp, vertical = 3.dp),
    ) {
        Text(text, color = color, style = MaterialTheme.typography.labelSmall, maxLines = 1)
    }
}

/** 色付きドット入りの接続／状態ピル。 */
@Composable
fun StatusPill(
    text: String,
    color: Color,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
) {
    Row(
        modifier
            .clip(CircleShape)
            .background(color.copy(alpha = 0.14f))
            .border(1.dp, color.copy(alpha = 0.38f), CircleShape)
            .let { m -> if (onClick != null) m.clickable { Sfx.tick(); onClick() } else m }
            .padding(horizontal = 10.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(Modifier.size(7.dp).clip(CircleShape).background(color))
        Text(text, color = color, style = MaterialTheme.typography.labelMedium, maxLines = 1)
    }
}

/* ------------------------------------------------------------- セグメント */

/** モダンな一体型セグメント切替（2〜4 項目向け）。 */
@Composable
fun <T> SegmentedControl(
    items: List<Pair<String, T>>,
    selected: T,
    onSelect: (T) -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(Ink.SurfaceAlt)
            .border(1.dp, Ink.Line, RoundedCornerShape(12.dp))
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(3.dp),
    ) {
        items.forEach { (label, value) ->
            val sel = value == selected
            val bg by animateColorAsState(
                if (sel) Ink.Accent else Color.Transparent,
                tween(160),
                label = "segBg",
            )
            val fg by animateColorAsState(
                if (sel) Ink.OnAccent else Ink.TextMute,
                tween(160),
                label = "segFg",
            )
            Box(
                Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(9.dp))
                    .background(bg)
                    .clickable {
                        if (!sel) {
                            Sfx.tick()
                            onSelect(value)
                        }
                    }
                    .padding(vertical = 8.dp, horizontal = 4.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    label,
                    color = fg,
                    style = MaterialTheme.typography.labelLarge,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

/* --------------------------------------------------------------- ボタン */

/**
 * ボタン。[primary] で塗り、それ以外はサーフェス＋枠。
 * 押下時に軽やかな縮小フィードバックと触覚フィードバックを返す。
 */
@Composable
fun Btn(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    color: Color = Ink.Accent,
    primary: Boolean = false,
    enabled: Boolean = true,
    big: Boolean = false,
    glyph: Glyph? = null,
) {
    val src = remember { MutableInteractionSource() }
    val pressed by src.collectIsPressedAsState()
    val scale by animateFloatAsState(if (pressed && enabled) 0.97f else 1f, tween(90), label = "btnScale")
    val haptic = LocalHapticFeedback.current
    val shape = RoundedCornerShape(12.dp)

    val fg = when {
        !enabled -> Ink.TextFaint
        primary -> Ink.OnAccent
        else -> color
    }
    val bg = when {
        !enabled -> Ink.SurfaceAlt
        primary -> if (pressed) color.copy(alpha = 0.84f) else color
        pressed -> color.copy(alpha = 0.18f)
        else -> Ink.SurfaceAlt
    }
    val edge = when {
        !enabled -> Ink.Line
        primary -> Color.Transparent
        else -> color.copy(alpha = 0.35f)
    }

    Row(
        modifier
            .graphicsLayer { scaleX = scale; scaleY = scale }
            .clip(shape)
            .background(bg)
            .border(1.dp, edge, shape)
            .clickable(enabled = enabled, interactionSource = src, indication = null) {
                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                onClick()
            }
            .padding(
                horizontal = if (big) 20.dp else 14.dp,
                vertical = if (big) 13.dp else 10.dp,
            ),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (glyph != null) {
            Icon(glyph, fg, if (big) 18.dp else 16.dp)
            Spacer(Modifier.width(7.dp))
        }
        Text(
            text,
            color = fg,
            style = if (big) MaterialTheme.typography.titleSmall else MaterialTheme.typography.labelLarge,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

/* --------------------------------------------------------------- 設定行 */

/** 右端 Switch 配置の標準モバイル設定行。 */
@Composable
fun SettingSwitchRow(
    title: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
) {
    Row(
        modifier
            .fillMaxWidth()
            .clickable {
                Sfx.tick()
                onCheckedChange(!checked)
            }
            .padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Text(title, color = Ink.Text, style = MaterialTheme.typography.bodyMedium)
            if (!subtitle.isNullOrBlank()) {
                Text(subtitle, color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
            }
        }
        Switch(
            checked = checked,
            onCheckedChange = { Sfx.tick(); onCheckedChange(it) },
            colors = SwitchDefaults.colors(
                checkedThumbColor = Ink.OnAccent,
                checkedTrackColor = Ink.Accent,
                uncheckedThumbColor = Ink.TextMute,
                uncheckedTrackColor = Ink.SurfaceHigh,
                uncheckedBorderColor = Ink.LineStrong,
            ),
        )
    }
}

/* --------------------------------------------------------------- 文字 */

@Composable
fun Hint(
    text: String,
    color: Color = Ink.TextMute,
    style: TextStyle = MaterialTheme.typography.bodyMedium,
    modifier: Modifier = Modifier,
) = Text(text, color = color, style = style, modifier = modifier)

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) =
    Text(text, color = Ink.TextMute, style = MaterialTheme.typography.labelMedium, modifier = modifier)

@Composable
fun ScreenHeader(
    title: String,
    modifier: Modifier = Modifier,
    glyph: Glyph? = null,
    trailing: @Composable RowScope.() -> Unit = {},
) {
    Row(
        modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (glyph != null) Icon(glyph, Ink.TextMute, 20.dp)
        Text(title, color = Ink.Text, style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.weight(1f))
        trailing()
    }
}

/* --------------------------------------------------------------- 進捗 */

@Composable
fun ProgressBar(
    pct: Float,
    modifier: Modifier = Modifier,
    color: Color = Ink.Accent,
    showLabel: Boolean = true,
) {
    val f by animateFloatAsState((pct / 100f).coerceIn(0f, 1f), tween(350), label = "pb")
    Column(modifier.fillMaxWidth()) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(6.dp)
                .clip(CircleShape)
                .background(Ink.SurfaceHigh),
        ) {
            if (f > 0f) {
                Box(
                    Modifier
                        .fillMaxWidth(f)
                        .fillMaxHeight()
                        .clip(CircleShape)
                        .background(color),
                )
            }
        }
        if (showLabel) {
            Spacer(Modifier.height(4.dp))
            Text("${pct.toInt()}%", color = Ink.TextMute, style = MaterialTheme.typography.labelSmall)
        }
    }
}

@Composable
fun Loading(text: String? = null, modifier: Modifier = Modifier, color: Color = Ink.Accent) {
    val t = rememberInfiniteTransition(label = "ld")
    val x by t.animateFloat(
        initialValue = -0.4f, targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(1100, easing = LinearEasing), RepeatMode.Restart),
        label = "ldx",
    )
    Column(modifier.fillMaxWidth()) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(4.dp)
                .clip(CircleShape)
                .background(Ink.SurfaceHigh),
        ) {
            Box(
                Modifier
                    .fillMaxHeight()
                    .fillMaxWidth(0.38f)
                    .layout { measurable, constraints ->
                        val p = measurable.measure(constraints)
                        layout(p.width, p.height) {
                            p.placeRelative((x * constraints.maxWidth).toInt(), 0)
                        }
                    }
                    .clip(CircleShape)
                    .background(color.copy(alpha = 0.92f)),
            )
        }
        if (text != null) {
            Spacer(Modifier.height(6.dp))
            Text(text, color = Ink.TextMute, style = MaterialTheme.typography.bodySmall)
        }
    }
}

/* --------------------------------------------------------------- 選択 */

/** ピル型選択チップ。 */
@Composable
fun Chip(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    glyph: Glyph? = null,
    small: Boolean = false,
) {
    val fg = if (selected) Ink.Accent else Ink.TextMute
    val edge = if (selected) Ink.Accent.copy(alpha = 0.65f) else Ink.Line
    val bg = if (selected) Ink.AccentSoft else Ink.SurfaceAlt
    Row(
        modifier
            .clip(CircleShape)
            .background(bg)
            .border(1.dp, edge, CircleShape)
            .clickable { Sfx.tick(); onClick() }
            .padding(
                horizontal = if (small) 11.dp else 14.dp,
                vertical = if (small) 6.dp else 8.dp,
            ),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (glyph != null) Icon(glyph, fg, 15.dp)
        Text(
            label,
            color = fg,
            style = if (small) MaterialTheme.typography.labelMedium else MaterialTheme.typography.labelLarge,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

/* --------------------------------------------------------------- 入力 */

@Composable
fun Field(
    value: String,
    onChange: (String) -> Unit,
    label: String,
    minLines: Int = 1,
    password: Boolean = false,
    placeholder: String? = null,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        modifier = Modifier.fillMaxWidth(),
        minLines = minLines,
        shape = RoundedCornerShape(12.dp),
        label = { Text(label, style = MaterialTheme.typography.labelMedium) },
        placeholder = placeholder?.let { { Text(it, color = Ink.TextFaint, style = MaterialTheme.typography.bodyMedium) } },
        textStyle = MaterialTheme.typography.bodyMedium,
        visualTransformation = if (password) PasswordVisualTransformation() else VisualTransformation.None,
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Ink.Accent,
            unfocusedBorderColor = Ink.Line,
            focusedLabelColor = Ink.Accent,
            unfocusedLabelColor = Ink.TextMute,
            focusedTextColor = Ink.Text,
            unfocusedTextColor = Ink.Text,
            cursorColor = Ink.Accent,
            focusedContainerColor = Ink.SurfaceAlt,
            unfocusedContainerColor = Ink.SurfaceAlt,
        ),
    )
}

/* --------------------------------------------------------------- 状態 */

data class JobVisual(val label: String, val color: Color, val glyph: Glyph?)

/** ジョブ状態 → 表示（唯一の対応表）。 */
fun jobVisual(job: Job): JobVisual = when (job.state) {
    "queued" -> JobVisual("待機中", Ink.TextMute, glyphForKind(job.kind))
    "preparing" -> JobVisual("準備中", Ink.TextMute, glyphForKind(job.kind))
    "running" -> JobVisual("生成中 ${job.progress.pct.toInt()}%", Ink.Accent, glyphForKind(job.kind))
    "post" -> JobVisual("仕上げ中", Ink.Accent, Glyph.SPARK)
    "done" -> JobVisual("完了", Ink.Ok, Glyph.CHECK)
    "failed" -> JobVisual("失敗", Ink.Danger, Glyph.WARN)
    "cancelled" -> JobVisual("中断", Ink.TextFaint, Glyph.CROSS)
    else -> JobVisual(job.state, Ink.TextMute, null)
}

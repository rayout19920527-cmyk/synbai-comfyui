package jp.synbai.h3.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * モダン・ダークスタジオ テーマ。
 *
 * 方針:
 *  - 主役は生成した画像・動画。面と文字はニュートラルダーク（無彩色寄り）で肌色・露出の判断を邪魔しない。
 *  - 奥行きは 4 段階の面コントラスト（Bg → Surface → SurfaceAlt → SurfaceHigh）と微細なヘアライン枠で表現。
 *  - 有彩色はクールブルーのアクセント 1 色と、意味を持つ 3 色（Ok / Warn / Danger）に絞る。
 *  - 画像の上にはスキャンラインやビネットを重ねない。
 */
object Ink {
    // 面（奥 → 手前）
    val Bg = Color(0xFF0B0B0E)
    val Surface = Color(0xFF141419)
    val SurfaceAlt = Color(0xFF1D1D24)
    val SurfaceHigh = Color(0xFF272731)

    // 線（控えめな境界と強調境界）
    val Line = Color(0xFF262631)
    val LineStrong = Color(0xFF383847)

    // 文字（明瞭なヒエラルキー）
    val Text = Color(0xFFF0F0F4)
    val TextMute = Color(0xFF9C9CA8)
    val TextFaint = Color(0xFF636370)

    // アクセント（クールブルー）
    val Accent = Color(0xFF5C9CE6)
    val AccentSoft = Color(0x265C9CE6)
    val OnAccent = Color(0xFF0A0D12)

    // 意味色（ステータス・検品合否）
    val Ok = Color(0xFF3FD068)
    val Warn = Color(0xFFE5B14C)
    val Danger = Color(0xFFEF5B5B)
}

private fun t(
    size: Int,
    lh: Int = size + 7,
    w: FontWeight = FontWeight.Normal,
    ls: Double = 0.0,
) = TextStyle(
    fontFamily = FontFamily.Default,
    fontSize = size.sp,
    lineHeight = lh.sp,
    fontWeight = w,
    letterSpacing = ls.sp,
)

private val Semi = FontWeight.SemiBold
private val Med = FontWeight.Medium

val DarkroomTypography = Typography(
    displayLarge = t(32, 40, Semi, -0.3),
    displayMedium = t(26, 34, Semi, -0.2),
    displaySmall = t(22, 28, Semi, -0.1),
    headlineLarge = t(22, 28, Semi, -0.1),
    headlineMedium = t(20, 26, Semi),
    headlineSmall = t(18, 24, Semi),
    titleLarge = t(20, 26, Semi, -0.1),
    titleMedium = t(16, 22, Semi),
    titleSmall = t(14, 20, Semi),
    bodyLarge = t(15, 22),
    bodyMedium = t(14, 21),
    bodySmall = t(13, 19),
    labelLarge = t(14, 18, Med),
    labelMedium = t(12, 16, Med, 0.1),
    labelSmall = t(11, 15, Med, 0.2),
)

val DarkroomColors = darkColorScheme(
    primary = Ink.Accent, onPrimary = Ink.OnAccent,
    secondary = Ink.Accent, onSecondary = Ink.OnAccent,
    tertiary = Ink.Accent, onTertiary = Ink.OnAccent,
    background = Ink.Bg, onBackground = Ink.Text,
    surface = Ink.Surface, onSurface = Ink.Text,
    surfaceVariant = Ink.SurfaceAlt, onSurfaceVariant = Ink.TextMute,
    error = Ink.Danger, onError = Ink.OnAccent,
    outline = Ink.Line, outlineVariant = Ink.LineStrong,
)

val DarkroomShapes = Shapes(
    extraSmall = RoundedCornerShape(6.dp),
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(20.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

@Composable
fun DarkroomTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = DarkroomColors,
        typography = DarkroomTypography,
        shapes = DarkroomShapes,
        content = content,
    )
}

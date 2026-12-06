package jp.synbai.h3.ui.theme

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * 軽量な線画アイコン（24x24 座標系）。
 * 外部アイコン依存を持たず APK を軽量に保ち、R8 の影響も受けない。
 */
enum class Glyph {
    LOG, PLUS, IMAGE, FILM, SLIDERS,
    TEXT, FACE, CHECK, CROSS, SKIP, PLAY, TRASH, WARN, SPARK, DOT,
    ARROW_LEFT, SEND, STOP, CHEVRON_RIGHT, DOWNLOAD, SHARE, REFRESH, LINK, ATTACH,
}

/** ジョブ種別 → アイコン。 */
fun glyphForKind(kind: String): Glyph = when (kind) {
    "i2v" -> Glyph.FILM
    "t2v" -> Glyph.TEXT
    "r2v" -> Glyph.FACE
    "long" -> Glyph.FILM
    "image" -> Glyph.IMAGE
    else -> Glyph.IMAGE
}

@Composable
fun Icon(
    glyph: Glyph,
    color: Color,
    size: Dp = 20.dp,
    modifier: Modifier = Modifier,
) {
    Canvas(modifier.size(size)) {
        val s = this.size.minDimension
        val w = (s / 12.5f).coerceAtLeast(1.5f)
        val st = Stroke(width = w, cap = StrokeCap.Round, join = StrokeJoin.Round)
        fun u(v: Float) = v / 24f * s
        fun o(x: Float, y: Float) = Offset(u(x), u(y))
        fun line(x1: Float, y1: Float, x2: Float, y2: Float) =
            drawLine(color, o(x1, y1), o(x2, y2), strokeWidth = w, cap = StrokeCap.Round)
        fun poly(vararg pts: Float, close: Boolean = false) {
            val p = Path()
            p.moveTo(u(pts[0]), u(pts[1]))
            var i = 2
            while (i < pts.size) { p.lineTo(u(pts[i]), u(pts[i + 1])); i += 2 }
            if (close) p.close()
            drawPath(p, color, style = st)
        }
        fun frame(x: Float, y: Float, ww: Float, hh: Float, r: Float = 3f) = drawRoundRect(
            color, topLeft = o(x, y), size = Size(u(ww), u(hh)),
            cornerRadius = CornerRadius(u(r), u(r)), style = st,
        )
        fun dot(x: Float, y: Float, r: Float) = drawCircle(color, u(r), o(x, y))

        when (glyph) {
            // 履歴リスト
            Glyph.LOG -> {
                for (i in 0..2) {
                    val y = 7f + i * 5f
                    dot(5f, y, 1.3f)
                    line(9.5f, y, 19.5f, y)
                }
            }
            Glyph.PLUS -> { line(12f, 5f, 12f, 19f); line(5f, 12f, 19f, 12f) }
            // 画像：枠＋太陽＋山
            Glyph.IMAGE -> {
                frame(3.5f, 4.5f, 17f, 15f, 3.2f)
                dot(9f, 9.5f, 1.6f)
                poly(5.5f, 17.5f, 10f, 12.8f, 13.2f, 15.6f, 16.2f, 12.2f, 18.8f, 15.2f)
            }
            // 動画・フィルム
            Glyph.FILM -> {
                frame(3.5f, 5f, 17f, 14f, 2.8f)
                line(8f, 5f, 8f, 19f); line(16f, 5f, 16f, 19f)
                for (i in 0..2) {
                    val y = 8.2f + i * 3.8f
                    line(5.6f, y, 5.9f, y); line(18.1f, y, 18.4f, y)
                }
            }
            // スライダー（設定）
            Glyph.SLIDERS -> {
                line(4f, 8.5f, 20f, 8.5f); line(4f, 15.5f, 20f, 15.5f)
                drawCircle(color, u(2.5f), o(9f, 8.5f))
                drawCircle(color, u(2.5f), o(15f, 15.5f))
            }
            // テキスト
            Glyph.TEXT -> { line(6f, 6.5f, 18f, 6.5f); line(12f, 6.5f, 12f, 18.5f); line(9.5f, 18.5f, 14.5f, 18.5f) }
            // 顔
            Glyph.FACE -> {
                drawCircle(color, u(7.8f), o(12f, 12f), style = st)
                dot(9.4f, 10.5f, 1.05f); dot(14.6f, 10.5f, 1.05f)
                poly(9f, 15f, 12f, 16.8f, 15f, 15f)
            }
            Glyph.CHECK -> poly(5f, 12.5f, 10f, 17.5f, 19f, 7f)
            Glyph.CROSS -> { line(6.5f, 6.5f, 17.5f, 17.5f); line(17.5f, 6.5f, 6.5f, 17.5f) }
            // スキップ（上矢印）
            Glyph.SKIP -> { line(12f, 18.5f, 12f, 6f); poly(7f, 11f, 12f, 6f, 17f, 11f) }
            Glyph.PLAY -> poly(8.5f, 5.5f, 18.5f, 12f, 8.5f, 18.5f, close = true)
            Glyph.TRASH -> {
                line(4.5f, 7f, 19.5f, 7f)
                line(9.5f, 7f, 10f, 4.5f); line(14.5f, 7f, 14f, 4.5f)
                poly(6.5f, 7f, 7.5f, 19.5f, 16.5f, 19.5f, 17.5f, 7f)
            }
            Glyph.WARN -> {
                poly(12f, 4.5f, 20.5f, 19f, 3.5f, 19f, close = true)
                line(12f, 10f, 12f, 14f); dot(12f, 16.6f, 1.1f)
            }
            Glyph.SPARK -> {
                line(12f, 4f, 12f, 9f); line(12f, 15f, 12f, 20f)
                line(4f, 12f, 9f, 12f); line(15f, 12f, 20f, 12f)
                drawCircle(color, u(2.3f), o(12f, 12f))
            }
            Glyph.DOT -> dot(12f, 12f, 3.6f)
            // 戻る左矢印
            Glyph.ARROW_LEFT -> {
                line(19f, 12f, 5.5f, 12f)
                poly(11.5f, 6f, 5.5f, 12f, 11.5f, 18f)
            }
            // 送信（上向き矢印・モダンチャット風）
            Glyph.SEND -> {
                line(12f, 18.5f, 12f, 6f)
                poly(6.5f, 11.5f, 12f, 6f, 17.5f, 11.5f)
            }
            // 停止（角丸四角）
            Glyph.STOP -> drawRoundRect(
                color, topLeft = o(7f, 7f), size = Size(u(10f), u(10f)),
                cornerRadius = CornerRadius(u(2f), u(2f)),
            )
            // 右シェブロン
            Glyph.CHEVRON_RIGHT -> poly(9f, 6f, 15.5f, 12f, 9f, 18f)
            // 保存（下矢印＋トレイ）
            Glyph.DOWNLOAD -> {
                line(12f, 4.5f, 12f, 15f)
                poly(7.5f, 10.5f, 12f, 15f, 16.5f, 10.5f)
                poly(5f, 16.5f, 5f, 19.5f, 19f, 19.5f, 19f, 16.5f)
            }
            // 共有（上向き矢印＋ボックス）
            Glyph.SHARE -> {
                line(12f, 14.5f, 12f, 4.5f)
                poly(8f, 8.5f, 12f, 4.5f, 16f, 8.5f)
                poly(5.5f, 13.5f, 5.5f, 19.5f, 18.5f, 19.5f, 18.5f, 13.5f)
            }
            // 更新
            Glyph.REFRESH -> {
                drawArc(
                    color, startAngle = -60f, sweepAngle = 290f, useCenter = false,
                    topLeft = o(5f, 5f), size = Size(u(14f), u(14f)), style = st,
                )
                poly(14.5f, 4.2f, 18.8f, 6.2f, 16.2f, 10.2f)
            }
            // 接続リンク
            Glyph.LINK -> {
                frame(3.5f, 8.5f, 9f, 7f, 3.5f)
                frame(11.5f, 8.5f, 9f, 7f, 3.5f)
            }
            // 画像添付（枠＋右上に＋）
            Glyph.ATTACH -> {
                frame(3.5f, 5.5f, 15f, 14f, 3f)
                dot(8.5f, 10f, 1.4f)
                poly(5.5f, 17f, 9.5f, 13.2f, 13f, 16f, 16.5f, 13.5f)
                line(18.5f, 4f, 18.5f, 9.5f)
                line(15.8f, 6.8f, 21.2f, 6.8f)
            }
        }
    }
}

internal fun DrawScope.glyphUnit(v: Float, side: Float) = v / 24f * side

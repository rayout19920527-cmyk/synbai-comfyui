package jp.synbai.h3.ui.theme

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import kotlin.concurrent.thread
import kotlin.math.PI
import kotlin.math.sin

/**
 * 効果音。素材ファイルを持たず波形を合成して AudioTrack で鳴らす。
 *
 * ピコピコ（矩形波）をやめて正弦波にした。用があるのは
 * 「7 分かかる生成が終わった」ことが画面を見ていなくても分かること で、
 * 操作のたびに鳴らして主張することではない。
 * 関数名は据え置き（呼び出しが 56 箇所あり、鳴り方だけ差し替えたいため）。
 */
object Sfx {
    @Volatile var enabled: Boolean = true
    private const val RATE = 22050
    private const val AMP = 0.22

    /** (周波数 Hz, 長さ ms) の列。周波数 0 は休符。 */
    private fun play(notes: List<Pair<Double, Int>>, amp: Double = AMP) {
        if (!enabled) return
        thread(isDaemon = true, name = "sfx") {
            try {
                val total = notes.sumOf { RATE * it.second / 1000 }
                val pcm = ShortArray(total)
                var i = 0
                for ((hz, ms) in notes) {
                    val n = RATE * ms / 1000
                    // 立ち上がり・立ち下がりを長めに取ると、矩形波のような刺さる感じが消える
                    val ramp = (n * 0.18).coerceIn(48.0, 1400.0)
                    for (k in 0 until n) {
                        val v = if (hz <= 0.0) 0.0 else sin(2 * PI * hz * k / RATE)
                        val env = minOf(1.0, k / ramp, (n - k) / ramp).coerceAtLeast(0.0)
                        pcm[i++] = (v * env * amp * Short.MAX_VALUE).toInt().toShort()
                    }
                }
                val track = AudioTrack.Builder()
                    .setAudioAttributes(
                        AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build(),
                    )
                    .setAudioFormat(
                        AudioFormat.Builder().setSampleRate(RATE).setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build(),
                    )
                    .setBufferSizeInBytes(pcm.size * 2)
                    .setTransferMode(AudioTrack.MODE_STATIC)
                    .build()
                track.write(pcm, 0, pcm.size)
                track.play()
                Thread.sleep((total * 1000L / RATE) + 50)
                track.release()
            } catch (_: Exception) {
            }
        }
    }

    /** 投入: 低めの単音を軽く */
    fun shoot() = play(listOf(587.0 to 70), amp = 0.16)

    /** 完了: 完全 5 度の 2 音。画面を見ていなくてもこれで分かる */
    fun clear() = play(listOf(659.0 to 130, 988.0 to 300))

    /** 失敗: 下降 2 音 */
    fun gameover() = play(listOf(392.0 to 160, 294.0 to 300))

    /** 操作音: ごく短く小さく */
    fun tick() = play(listOf(1046.0 to 18), amp = 0.07)

    /** 中断 */
    fun abort() = play(listOf(440.0 to 90, 330.0 to 150), amp = 0.16)
}

package kr.talkaboutme.ontongscan

/** 그림 영역의 대표 색: 16단계로 묶어 가장 많은 칸의 평균. 흰 글자 등 소수 픽셀은 무시된다. */
object ColorProbe {
    fun dominantHex(argb: IntArray): String? {
        if (argb.isEmpty()) return null
        val counts = HashMap<Int, IntArray>() // bucket -> [count, sumR, sumG, sumB]
        for (c in argb) {
            val r = (c shr 16) and 0xFF
            val g = (c shr 8) and 0xFF
            val b = c and 0xFF
            val key = ((r shr 4) shl 8) or ((g shr 4) shl 4) or (b shr 4)
            val acc = counts.getOrPut(key) { IntArray(4) }
            acc[0]++; acc[1] += r; acc[2] += g; acc[3] += b
        }
        val top = counts.values.maxByOrNull { it[0] } ?: return null
        val n = top[0]
        return String.format("#%02x%02x%02x", top[1] / n, top[2] / n, top[3] / n)
    }
}

package kr.talkaboutme.ontongscan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ColorProbeTest {

    private fun argb(r: Int, g: Int, b: Int) = (0xFF shl 24) or (r shl 16) or (g shl 8) or b

    /** 배경색 70% + 흰 글자 30% → 배경색이 대표 색 (실제 캡처: 미제공 회색 147,147,147). */
    @Test
    fun dominantIgnoresWhiteText() {
        val px = IntArray(100) { if (it < 70) argb(147, 147, 147) else argb(255, 255, 255) }
        assertEquals("#939393", ColorProbe.dominantHex(px))
    }

    /** 실제 캡처: 제공 청록 91,157,163. 같은 칸(16단계) 안의 색은 평균낸다. */
    @Test
    fun dominantAveragesWithinBucket() {
        val px = IntArray(10) { if (it % 2 == 0) argb(91, 157, 163) else argb(91, 158, 163) } + IntArray(4) { argb(255, 255, 255) }
        assertEquals("#5b9da3", ColorProbe.dominantHex(px))
    }

    @Test
    fun emptyIsNull() {
        assertNull(ColorProbe.dominantHex(IntArray(0)))
    }
}

package kr.talkaboutme.ontongscan

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ScanEndDetectorTest {

    private fun page(vararg texts: String) = ScanPage(0, texts.mapIndexed { i, t ->
        SnapNode(i, -1, 0, null, t, null, null, intArrayOf(0, i, 1, i + 1), false, false)
    })

    @Test
    fun endsAfterThreeIdenticalPages() {
        val d = ScanEndDetector(repeatLimit = 3)
        val p = page("[주유소] 가", "대전 서구 1")
        assertFalse(d.sameAsLast(p)); assertFalse(d.isEnd(p))
        assertTrue(d.sameAsLast(p)); assertFalse(d.isEnd(p))
        assertTrue(d.sameAsLast(p)); assertTrue(d.isEnd(p))
    }

    @Test
    fun differentPageResetsCount() {
        val d = ScanEndDetector(repeatLimit = 3)
        val a = page("[주유소] 가")
        val b = page("[주유소] 나")
        d.isEnd(a); d.isEnd(a)
        assertFalse(d.sameAsLast(b)); assertFalse(d.isEnd(b))
        assertFalse(d.isEnd(a))
        assertFalse(d.isEnd(a))
        assertTrue(d.isEnd(a))
    }

    @Test
    fun descCountsInFingerprint() {
        val d = ScanEndDetector()
        val withDesc = ScanPage(0, listOf(SnapNode(0, -1, 0, null, null, "캐시백 제공", null, intArrayOf(0, 0, 1, 1), false, false)))
        val withoutDesc = ScanPage(0, listOf(SnapNode(0, -1, 0, null, null, null, null, intArrayOf(0, 0, 1, 1), false, false)))
        d.isEnd(withDesc)
        assertFalse(d.sameAsLast(withoutDesc))
    }
}

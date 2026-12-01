package kr.talkaboutme.ontongscan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ScanPlanTest {

    @Test
    fun swipeMoves55PercentFrom80PercentInsideList() {
        val s = ScanPlan.swipe(0, 723, 1080, 2270, screenH = 2400)
        assertEquals(540, s.x)
        assertEquals(1960, s.startY)
        assertEquals(1110, s.endY)
        assertEquals(900L, s.durationMs)
    }

    @Test
    fun swipeClampsToScreen() {
        val s = ScanPlan.swipe(0, -100, 1080, 3000, screenH = 2400)
        assertEquals(1920, s.startY)
        assertEquals(600, s.endY)
    }

    @Test
    fun waitGrowsWhileScreenUnchanged() {
        assertEquals(1000L, ScanPlan.waitMs(0))
        assertEquals(2000L, ScanPlan.waitMs(1))
        assertEquals(4000L, ScanPlan.waitMs(2))
        assertEquals(4000L, ScanPlan.waitMs(5))
    }

    @Test
    fun fileNameAndTimestampInKst() {
        val t = 1796110200000L // 2026-12-01T07:30:00Z = 16:30:00 KST
        assertEquals("scan-20261201-163000.json", ScanPlan.fileName(t))
        assertEquals("2026-12-01T16:30:00+09:00", ScanPlan.isoKst(t))
    }

    @Test
    fun targetLabel() {
        assertTrue(ScanPlan.isTargetLabel("온통대전"))
        assertTrue(ScanPlan.isTargetLabel("대전사랑카드"))
        assertFalse(ScanPlan.isTargetLabel("온통 주유소 수집"))
        assertFalse(ScanPlan.isTargetLabel(null))
    }
}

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
        assertEquals(3000L, ScanPlan.waitMs(2))
        assertEquals(4000L, ScanPlan.waitMs(3))
        assertEquals(5000L, ScanPlan.waitMs(4))
        assertEquals(5000L, ScanPlan.waitMs(9))
    }

    /** 목록 끝에서 한 번 더 밀어야 다음 묶음이 몇 초 뒤에 나온다 → 끝으로 판단하기 전에 충분히 기다린다. */
    @Test
    fun patienceBeforeEndIsAtLeast15Seconds() {
        assertEquals(6, ScanPlan.END_REPEATS)
        val stuckWait = (1 until ScanPlan.END_REPEATS).sumOf { ScanPlan.waitMs(it) }
        assertTrue("stuckWait=$stuckWait", stuckWait >= 15_000L)
    }

    /** 건너뛴 곳을 되찾을 때: 같은 거리를 반대로, 천천히 끌고 멈춘 뒤 뗀다(튕김 없음). */
    @Test
    fun backSwipeReversesSlowly() {
        val fwd = ScanPlan.swipe(0, 723, 1080, 2270, screenH = 2400)
        val back = ScanPlan.swipe(0, 723, 1080, 2270, screenH = 2400, back = true)
        assertEquals(fwd.endY, back.startY)
        assertEquals(fwd.startY, back.endY)
        assertEquals(900L, back.durationMs)
        assertFalse(back.release)
        assertTrue(ScanPlan.MAX_BACKTRACKS >= 3)
    }

    /** 로딩 창 등으로 목록 창을 잠시 못 찾아도 10초는 기다린 뒤에야 '온통대전을 벗어남'으로 본다. */
    @Test
    fun leftAppGraceIsAtLeast10Seconds() {
        assertTrue(ScanPlan.LEFT_APP_GRACE_STEPS * ScanPlan.LEFT_APP_RETRY_MS >= 10_000L)
    }

    /** 화면이 그대로일 때는 사람이 밀듯 빠르게 튕겨 '더 불러오기'를 일으킨다. 거리는 같다. */
    @Test
    fun pushSwipeIsFastWithSameDistance() {
        val slow = ScanPlan.swipe(0, 723, 1080, 2270, screenH = 2400)
        val push = ScanPlan.swipe(0, 723, 1080, 2270, screenH = 2400, push = true)
        assertEquals(250L, push.durationMs)
        assertEquals(slow.startY, push.startY)
        assertEquals(slow.endY, push.endY)
        assertTrue(push.release)
        assertFalse(slow.release)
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

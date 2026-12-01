package kr.talkaboutme.ontongscan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WindowPickTest {
    private val t = "kr.co.nmcs.daejeonpay"

    @Test
    fun activeTargetWins() {
        val c = listOf(WinCandidate(t, true, 100, active = true), WinCandidate(t, true, 999, active = false))
        assertEquals(0, WindowPick.choose(c, t))
    }

    /** 로딩 창(다른 패키지 또는 작은 창)이 앞에 떠도 뒤의 목록 창을 고른다. */
    @Test
    fun loadingWindowInFrontFallsBackToLargestTargetAppWindow() {
        val c = listOf(
            WinCandidate("com.android.systemui", false, 5000, active = false),
            WinCandidate(null, true, 300, active = true),
            WinCandidate(t, true, 200, active = false),
            WinCandidate(t, true, 2_000_000, active = false),
        )
        assertEquals(3, WindowPick.choose(c, t))
    }

    @Test
    fun noTargetWindowIsNull() {
        assertNull(WindowPick.choose(listOf(WinCandidate("com.other", true, 10, active = true)), t))
    }
}

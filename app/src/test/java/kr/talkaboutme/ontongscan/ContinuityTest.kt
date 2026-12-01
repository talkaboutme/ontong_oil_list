package kr.talkaboutme.ontongscan

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ContinuityTest {

    /** 실제 화면 구조를 본뜬 쪽: 위쪽 머리말(목록 밖), 목록(rvList, 723..2274), 항목마다 이름·주소·태그 3개. */
    private fun page(vararg names: String): ScanPage {
        val nodes = ArrayList<SnapNode>()
        fun add(text: String?, b: IntArray, scr: Boolean = false) =
            nodes.add(SnapNode(nodes.size, 0, 1, "android.widget.TextView", text, null, null, b, false, scr))
        add(null, intArrayOf(0, 0, 1080, 2400))
        add("가맹점 찾기", intArrayOf(403, 117, 677, 199))
        add(null, intArrayOf(0, 372, 1080, 507), scr = true)   // 분류 칩 목록 (작음)
        add(null, intArrayOf(0, 723, 1080, 2274), scr = true)  // 주유소 목록
        names.forEachIndexed { k, n ->
            val top = 750 + k * 293
            add("[주유소] $n", intArrayOf(200, top, 800, top + 52))
            add("대전 서구 $n-로1", intArrayOf(200, top + 105, 600, top + 147))
            add("일반 충전금", intArrayOf(200, top + 174, 333, top + 230))
            add("캐시백", intArrayOf(342, top + 174, 427, top + 230))
            add("정책수당", intArrayOf(436, top + 174, 543, top + 230))
        }
        return ScanPage(0, nodes)
    }

    @Test
    fun overlappingPagesAreContinuous() {
        assertTrue(Continuity.overlaps(page("A", "B", "C", "D", "E"), page("D", "E", "F", "G", "H")))
    }

    /** 실제 수집에서 29번 있었던 경우: 튕겨서 겹치는 주유소 없이 넘어감. */
    @Test
    fun jumpWithoutCommonStationIsGap() {
        assertFalse(Continuity.overlaps(page("A", "B", "C", "D", "E"), page("H", "I", "J", "K", "L")))
    }

    /** 항목마다 반복되는 태그나 목록 밖 머리말이 같다고 이어진 것으로 보면 안 된다. */
    @Test
    fun repeatedTagsAndHeaderDoNotCount() {
        assertFalse(Continuity.overlaps(page("A", "B"), page("C", "D")))
    }

    @Test
    fun emptyPreviousCannotJudgeSoContinuous() {
        assertTrue(Continuity.overlaps(page(), page("A")))
    }
}

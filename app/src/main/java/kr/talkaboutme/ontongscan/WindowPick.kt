package kr.talkaboutme.ontongscan

data class WinCandidate(val pkg: String?, val isApplication: Boolean, val area: Long, val active: Boolean)

/**
 * 읽을 창 고르기: 온통대전 창이 앞(active)에 있으면 그 창, 아니면(로딩 창 등이 앞에 떴을 때)
 * 온통대전의 가장 큰 앱 창(목록 화면). 없으면 null.
 */
object WindowPick {
    fun choose(cands: List<WinCandidate>, target: String): Int? {
        cands.indexOfFirst { it.active && it.pkg == target }.takeIf { it >= 0 }?.let { return it }
        return cands.withIndex()
            .filter { it.value.pkg == target && it.value.isApplication }
            .maxByOrNull { it.value.area }
            ?.index
    }
}

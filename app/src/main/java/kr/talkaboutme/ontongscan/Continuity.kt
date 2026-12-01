package kr.talkaboutme.ontongscan

/**
 * 직전 화면과 새 화면이 이어지는지(겹치는 항목이 있는지). 목록(가장 큰 스크롤 영역) 안에서
 * 한 화면에 한 번만 나오는 글자(상호·주소·전화 등)를 비교한다. 항목마다 반복되는 태그나
 * 목록 밖 머리말은 세지 않는다. 앱 화면을 해석하지 않는 일반 규칙이라 파서와 독립적이다.
 */
object Continuity {

    fun overlaps(prev: ScanPage, next: ScanPage): Boolean {
        val a = uniqueListTexts(prev)
        if (a.isEmpty()) return true // 판단할 근거가 없으면 이어진 것으로 본다
        val b = uniqueListTexts(next)
        return a.any { it in b }
    }

    fun uniqueListTexts(page: ScanPage): Set<String> {
        val list = page.nodes.filter { it.scr }.maxByOrNull { area(it.b) } ?: return emptySet()
        return page.nodes
            .filter { !it.text.isNullOrBlank() && centerInside(it.b, list.b) }
            .map { it.text!!.trim() }
            .groupingBy { it }.eachCount()
            .filterValues { it == 1 }.keys
    }

    private fun area(b: IntArray) = (b[2] - b[0]).toLong() * (b[3] - b[1]).toLong()

    private fun centerInside(n: IntArray, box: IntArray): Boolean {
        val cx = (n[0] + n[2]) / 2
        val cy = (n[1] + n[3]) / 2
        return cx in box[0] until box[2] && cy in box[1] until box[3]
    }
}

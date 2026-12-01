package kr.talkaboutme.ontongscan

/**
 * 목록 끝 감지. 스크롤해도 화면 글자가 그대로면 끝일 수도, 아직 로딩 중일 수도 있으므로
 * 같은 화면이 [repeatLimit]번 연속일 때만 끝으로 본다. [sameAsLast]는 isEnd 호출 전에 불러
 * 대기 시간을 늘릴지 판단하는 데 쓴다.
 */
class ScanEndDetector(private val repeatLimit: Int = 3) {
    private var last: String? = null
    private var count = 0

    fun fingerprint(page: ScanPage): String =
        page.nodes.joinToString("\u0001") { "${it.text.orEmpty()}\u0002${it.desc.orEmpty()}" }

    fun sameAsLast(page: ScanPage): Boolean = fingerprint(page) == last

    fun isEnd(page: ScanPage): Boolean {
        val fp = fingerprint(page)
        if (fp == last) count++ else { last = fp; count = 1 }
        return count >= repeatLimit
    }
}

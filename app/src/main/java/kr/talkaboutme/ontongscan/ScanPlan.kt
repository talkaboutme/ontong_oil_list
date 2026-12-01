package kr.talkaboutme.ontongscan

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/** [release]=true면 끝에서 멈추지 않고 바로 손을 떼어 튕긴다(사람이 미는 동작). */
data class Swipe(val x: Int, val startY: Int, val endY: Int, val durationMs: Long, val release: Boolean)

/** 수집 루프의 수치 규칙 (계획 Task 3 Step 3). 안드로이드 API 없이 테스트할 수 있게 분리. */
object ScanPlan {
    const val MAX_PAGES = 300
    const val HOLD_MS = 300L

    /** 같은 화면이 이만큼 연속이면 목록 끝. 그 사이 대기 합이 15초 이상이 되도록 waitMs와 맞춘다. */
    const val END_REPEATS = 6

    /** 목록 창을 못 찾으면 이 간격으로 이 횟수만큼 다시 찾은 뒤에야 '온통대전을 벗어남'으로 본다. */
    const val LEFT_APP_GRACE_STEPS = 10
    const val LEFT_APP_RETRY_MS = 1000L

    /** 겹침 없이 건너뛴 화면을 만나면 이만큼까지 천천히 되돌려 이어지는 지점을 찾는다. */
    const val MAX_BACKTRACKS = 4
    private val KST: TimeZone = TimeZone.getTimeZone("Asia/Seoul")

    /**
     * 목록 영역 높이의 80% 지점에서 55%만큼 위로 끈다 → 앞뒤 화면이 겹친다.
     * 평소에는 천천히 끌고 멈춘 뒤 떼고(관성 없음), [push]면 빠르게 튕겨 '더 불러오기'를 일으킨다.
     */
    fun swipe(l: Int, t: Int, r: Int, b: Int, screenH: Int, push: Boolean = false, back: Boolean = false): Swipe {
        val top = t.coerceAtLeast(0)
        val bottom = b.coerceAtMost(screenH)
        val h = bottom - top
        val start = top + (h * 0.8).toInt()
        val end = start - (h * 0.55).toInt()
        if (back) return Swipe(x = (l + r) / 2, startY = end, endY = start, durationMs = 900, release = false)
        return Swipe(
            x = (l + r) / 2, startY = start, endY = end,
            durationMs = if (push) 250 else 900, release = push,
        )
    }

    /** 화면이 그대로인 횟수에 따라 기다림을 늘린다 (로딩 중일 수 있음). */
    fun waitMs(sameStreak: Int): Long = (1000L * (sameStreak + 1)).coerceAtMost(5000L)

    fun fileName(epochMs: Long): String = "scan-" + fmt("yyyyMMdd-HHmmss", epochMs) + ".json"

    fun isoKst(epochMs: Long): String = fmt("yyyy-MM-dd'T'HH:mm:ssXXX", epochMs)

    fun isTargetLabel(label: CharSequence?): Boolean {
        val s = label?.toString() ?: return false
        return s.contains("온통대전") || s.contains("대전사랑")
    }

    private fun fmt(pattern: String, epochMs: Long): String =
        SimpleDateFormat(pattern, Locale.US).apply { timeZone = KST }.format(Date(epochMs))
}

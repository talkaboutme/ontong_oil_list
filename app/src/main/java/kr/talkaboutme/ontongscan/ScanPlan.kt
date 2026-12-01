package kr.talkaboutme.ontongscan

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

data class Swipe(val x: Int, val startY: Int, val endY: Int, val durationMs: Long)

/** 수집 루프의 수치 규칙 (계획 Task 3 Step 3). 안드로이드 API 없이 테스트할 수 있게 분리. */
object ScanPlan {
    const val MAX_PAGES = 300
    const val HOLD_MS = 300L
    private val KST: TimeZone = TimeZone.getTimeZone("Asia/Seoul")

    /** 목록 영역 높이의 80% 지점에서 55%만큼 천천히 위로 끈다 → 앞뒤 화면이 겹친다. */
    fun swipe(l: Int, t: Int, r: Int, b: Int, screenH: Int): Swipe {
        val top = t.coerceAtLeast(0)
        val bottom = b.coerceAtMost(screenH)
        val h = bottom - top
        val start = top + (h * 0.8).toInt()
        return Swipe(x = (l + r) / 2, startY = start, endY = start - (h * 0.55).toInt(), durationMs = 900)
    }

    /** 화면이 그대로인 횟수에 따라 기다림을 늘린다 (로딩 중일 수 있음). */
    fun waitMs(sameStreak: Int): Long = when (sameStreak) {
        0 -> 1000L
        1 -> 2000L
        else -> 4000L
    }

    fun fileName(epochMs: Long): String = "scan-" + fmt("yyyyMMdd-HHmmss", epochMs) + ".json"

    fun isoKst(epochMs: Long): String = fmt("yyyy-MM-dd'T'HH:mm:ssXXX", epochMs)

    fun isTargetLabel(label: CharSequence?): Boolean {
        val s = label?.toString() ?: return false
        return s.contains("온통대전") || s.contains("대전사랑")
    }

    private fun fmt(pattern: String, epochMs: Long): String =
        SimpleDateFormat(pattern, Locale.US).apply { timeZone = KST }.format(Date(epochMs))
}

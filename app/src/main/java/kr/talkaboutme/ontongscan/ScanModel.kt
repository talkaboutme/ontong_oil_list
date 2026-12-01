package kr.talkaboutme.ontongscan

/** 화면의 접근성 노드 하나. 키 이름은 raw scan 계약(계획 문서)과 같다. */
data class SnapNode(
    val i: Int,
    val p: Int,
    val d: Int,
    val cls: String?,
    val text: String?,
    val desc: String?,
    val vid: String?,
    val b: IntArray,
    val clk: Boolean,
    val scr: Boolean,
    /** 그림 노드의 대표 색(#rrggbb). 캐시백 표시처럼 글자 없는 그림을 구분하는 데 쓴다. */
    val rgb: String? = null,
)

data class ScanPage(val index: Int, val nodes: List<SnapNode>)

data class Scan(
    val appVersion: String,
    val sourcePackage: String,
    val startedAt: String,
    val finishedAt: String,
    val endReason: String,
    val screenW: Int,
    val screenH: Int,
    val pages: List<ScanPage>,
    /** 단계별 진단 기록 (어느 창을 읽었는지, 화면이 그대로였는지, 캡처 성공 여부 등). */
    val log: List<String> = emptyList(),
)

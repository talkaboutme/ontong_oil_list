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
)

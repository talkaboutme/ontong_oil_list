package kr.talkaboutme.ontongscan

import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo

/** 트리 노드 읽기 방법. 실제 앱은 AccessibilityNodeInfo, 테스트는 가짜 트리를 쓴다. */
interface NodeSource<N> {
    fun visible(n: N): Boolean
    fun bounds(n: N): IntArray
    fun cls(n: N): String?
    fun text(n: N): String?
    fun desc(n: N): String?
    fun vid(n: N): String?
    fun clk(n: N): Boolean
    fun scr(n: N): Boolean
    fun children(n: N): List<N>
}

/**
 * 트리를 raw scan 계약의 노드 목록으로 옮긴다 (깊이 우선).
 * 화면에 보이지 않는 노드는 건너뛴다: WebView는 화면 밖 목록까지 트리에 넣기 때문에
 * 모두 저장하면 쪽마다 수천 개가 되고, 파서는 쪽끼리 겹치는 부분으로 이어 붙이므로 필요 없다.
 */
object Snapshot {
    fun <N> build(root: N, src: NodeSource<N>, maxDepth: Int = 80): List<SnapNode> {
        val out = ArrayList<SnapNode>(256)
        fun walk(node: N, parent: Int, depth: Int) {
            if (!src.visible(node)) return
            val idx = out.size
            out.add(
                SnapNode(
                    i = idx, p = parent, d = depth,
                    cls = src.cls(node), text = src.text(node), desc = src.desc(node), vid = src.vid(node),
                    b = src.bounds(node), clk = src.clk(node), scr = src.scr(node),
                )
            )
            if (depth >= maxDepth) return
            for (child in src.children(node)) walk(child, idx, depth + 1)
        }
        walk(root, -1, 0)
        return out
    }
}

object AccessibilitySource : NodeSource<AccessibilityNodeInfo> {
    override fun visible(n: AccessibilityNodeInfo) = n.isVisibleToUser
    override fun bounds(n: AccessibilityNodeInfo): IntArray {
        val r = Rect()
        n.getBoundsInScreen(r)
        return intArrayOf(r.left, r.top, r.right, r.bottom)
    }
    override fun cls(n: AccessibilityNodeInfo) = n.className?.toString()
    override fun text(n: AccessibilityNodeInfo) = n.text?.toString()
    override fun desc(n: AccessibilityNodeInfo) = n.contentDescription?.toString()
    override fun vid(n: AccessibilityNodeInfo): String? = n.viewIdResourceName
    override fun clk(n: AccessibilityNodeInfo) = n.isClickable
    override fun scr(n: AccessibilityNodeInfo) = n.isScrollable
    override fun children(n: AccessibilityNodeInfo) = (0 until n.childCount).mapNotNull { n.getChild(it) }
}

object NodeSnapshot {
    fun capture(root: AccessibilityNodeInfo): List<SnapNode> = Snapshot.build(root, AccessibilitySource)

    /** 화면에서 가장 넓은 스크롤 가능 노드(목록). 없으면 null. */
    fun largestScrollable(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        var best: AccessibilityNodeInfo? = null
        var bestArea = 0L
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(root)
        val r = Rect()
        while (queue.isNotEmpty()) {
            val n = queue.removeFirst()
            if (n.isScrollable && n.isVisibleToUser) {
                n.getBoundsInScreen(r)
                val area = r.width().toLong() * r.height().toLong()
                if (area > bestArea) { bestArea = area; best = n }
            }
            for (k in 0 until n.childCount) n.getChild(k)?.let { queue.add(it) }
        }
        return best
    }
}

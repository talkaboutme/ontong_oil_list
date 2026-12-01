package kr.talkaboutme.ontongscan

import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo

/** 접근성 트리를 raw scan 계약의 노드 목록으로 옮긴다 (깊이 우선, 모든 노드). */
object NodeSnapshot {
    private const val MAX_DEPTH = 80

    fun capture(root: AccessibilityNodeInfo): List<SnapNode> {
        val out = ArrayList<SnapNode>(256)
        fun walk(node: AccessibilityNodeInfo, parent: Int, depth: Int) {
            val r = Rect()
            node.getBoundsInScreen(r)
            val idx = out.size
            out.add(
                SnapNode(
                    i = idx, p = parent, d = depth,
                    cls = node.className?.toString(),
                    text = node.text?.toString(),
                    desc = node.contentDescription?.toString(),
                    vid = node.viewIdResourceName,
                    b = intArrayOf(r.left, r.top, r.right, r.bottom),
                    clk = node.isClickable, scr = node.isScrollable,
                )
            )
            if (depth >= MAX_DEPTH) return
            for (k in 0 until node.childCount) {
                val child = node.getChild(k) ?: continue
                walk(child, idx, depth + 1)
            }
        }
        walk(root, -1, 0)
        return out
    }

    /** 화면에서 가장 넓은 스크롤 가능 노드(목록). 없으면 null. */
    fun largestScrollable(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        var best: AccessibilityNodeInfo? = null
        var bestArea = 0L
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(root)
        val r = Rect()
        while (queue.isNotEmpty()) {
            val n = queue.removeFirst()
            if (n.isScrollable) {
                n.getBoundsInScreen(r)
                val area = r.width().toLong() * r.height().toLong()
                if (area > bestArea) { bestArea = area; best = n }
            }
            for (k in 0 until n.childCount) n.getChild(k)?.let { queue.add(it) }
        }
        return best
    }
}

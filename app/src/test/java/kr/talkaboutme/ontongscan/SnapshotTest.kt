package kr.talkaboutme.ontongscan

import org.junit.Assert.assertEquals
import org.junit.Test

class SnapshotTest {

    private class Fake(
        val text: String?,
        val visible: Boolean = true,
        val b: IntArray = intArrayOf(0, 0, 10, 10),
        val kids: List<Fake> = emptyList(),
    )

    private object FakeSource : NodeSource<Fake> {
        override fun visible(n: Fake) = n.visible
        override fun bounds(n: Fake) = n.b
        override fun cls(n: Fake) = "V"
        override fun text(n: Fake) = n.text
        override fun desc(n: Fake): String? = null
        override fun vid(n: Fake): String? = null
        override fun clk(n: Fake) = false
        override fun scr(n: Fake) = false
        override fun children(n: Fake) = n.kids
    }

    @Test
    fun keepsOnlyVisibleNodesWithSequentialIdsAndParents() {
        val tree = Fake("root", kids = listOf(
            Fake("[주유소] 화면 안", kids = listOf(Fake("대전 서구 1"))),
            Fake("[주유소] 화면 밖", visible = false, b = intArrayOf(0, 5000, 10, 5050),
                kids = listOf(Fake("대전 서구 2", visible = false))),
        ))
        val out = Snapshot.build(tree, FakeSource)
        assertEquals(listOf("root", "[주유소] 화면 안", "대전 서구 1"), out.map { it.text })
        assertEquals(listOf(0, 1, 2), out.map { it.i })
        assertEquals(listOf(-1, 0, 1), out.map { it.p })
        assertEquals(listOf(0, 1, 2), out.map { it.d })
    }

    @Test
    fun stopsAtMaxDepth() {
        var node = Fake("leaf")
        repeat(10) { node = Fake("n$it", kids = listOf(node)) }
        assertEquals(4, Snapshot.build(node, FakeSource, maxDepth = 3).size)
    }
}

package kr.talkaboutme.ontongscan

import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class ScanJsonTest {

    private fun node(i: Int, p: Int, text: String?, b: IntArray, desc: String? = null) =
        SnapNode(i = i, p = p, d = if (p < 0) 0 else 1, cls = "android.widget.TextView",
            text = text, desc = desc, vid = null, b = b, clk = false, scr = false)

    private fun scanOf(vararg nodes: SnapNode) = Scan(
        appVersion = "0.1.0", sourcePackage = "kr.example.ontong",
        startedAt = "2026-12-01T16:30:00+09:00", finishedAt = "2026-12-01T16:32:10+09:00",
        endReason = "no_change", screenW = 1080, screenH = 2400,
        pages = listOf(ScanPage(0, nodes.toList())),
    )

    @Test
    fun encodesContractKeys() {
        val json = ScanJson.encode(scanOf(node(0, -1, null, intArrayOf(0, 0, 1080, 2400))))
        assertTrue(json, json.contains("\"schema\":1"))
        assertTrue(json, json.contains("\"end_reason\":\"no_change\""))
        assertTrue(json, json.contains("\"text\":null"))
        assertTrue(json, json.contains("\"b\":[0,0,1080,2400]"))
        assertTrue(json, json.contains("\"screen\":{\"w\":1080,\"h\":2400}"))
    }

    @Test
    fun encodesBadgeColorAndLog() {
        val img = SnapNode(1, 0, 1, "android.widget.ImageView", null, null, "x:id/ivCard",
            intArrayOf(20, 802, 155, 937), false, false, rgb = "#5b9da3")
        val scan = scanOf(node(0, -1, null, intArrayOf(0, 0, 1080, 2400)), img).copy(log = listOf("s0 win=t", "끝 \"이유\""))
        val json = ScanJson.encode(scan)
        assertTrue(json, json.contains("\"rgb\":\"#5b9da3\""))
        assertTrue(json, json.contains("\"rgb\":null"))
        assertTrue(json, json.contains("\"log\":[\"s0 win=t\",\"끝 \\\"이유\\\"\"]"))
    }

    @Test
    fun escapesText() {
        val json = ScanJson.encode(scanOf(node(0, -1, "가\"나\\다\n", intArrayOf(0, 0, 1, 1))))
        assertTrue(json, json.contains("\"text\":\"가\\\"나\\\\다\\n\""))
    }

    /** 앱이 만든 JSON을 파서가 읽는지 CI에서 확인하도록 파일로 남긴다 (build-apk.yml '계약 확인'). */
    @Test
    fun writesContractSample() {
        val scan = scanOf(
            node(0, -1, null, intArrayOf(0, 0, 1080, 2400)),
            node(1, 0, "[주유소] 계약테스트주유소", intArrayOf(200, 1000, 800, 1055)),
            node(2, 0, null, intArrayOf(20, 1052, 155, 1187), desc = "캐시백 제공"),
            node(3, 0, "042-123-4567", intArrayOf(200, 1065, 420, 1108)),
            node(4, 0, "대전 서구 계약로1", intArrayOf(200, 1105, 650, 1150)),
        )
        val out = File("build/contract/scan.json")
        out.parentFile.mkdirs()
        out.writeText(ScanJson.encode(scan))
        assertTrue(out.length() > 0)
    }
}

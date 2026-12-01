package kr.talkaboutme.ontongscan

/** org.json 없이(단위 테스트에서도 동작하도록) raw scan 계약 JSON을 만든다. */
object ScanJson {

    fun encode(scan: Scan): String = buildString {
        append("{\"schema\":1")
        append(",\"app_version\":").append(quote(scan.appVersion))
        append(",\"source_package\":").append(quote(scan.sourcePackage))
        append(",\"started_at\":").append(quote(scan.startedAt))
        append(",\"finished_at\":").append(quote(scan.finishedAt))
        append(",\"end_reason\":").append(quote(scan.endReason))
        append(",\"screen\":{\"w\":").append(scan.screenW).append(",\"h\":").append(scan.screenH).append('}')
        append(",\"log\":[").append(scan.log.joinToString(",") { quote(it) }).append(']')
        append(",\"pages\":[")
        scan.pages.forEachIndexed { pi, page ->
            if (pi > 0) append(',')
            append("{\"index\":").append(page.index).append(",\"nodes\":[")
            page.nodes.forEachIndexed { ni, n ->
                if (ni > 0) append(',')
                append("{\"i\":").append(n.i)
                append(",\"p\":").append(n.p)
                append(",\"d\":").append(n.d)
                append(",\"cls\":").append(quote(n.cls))
                append(",\"text\":").append(quote(n.text))
                append(",\"desc\":").append(quote(n.desc))
                append(",\"vid\":").append(quote(n.vid))
                append(",\"b\":[").append(n.b.joinToString(",")).append(']')
                append(",\"clk\":").append(n.clk)
                append(",\"scr\":").append(n.scr)
                append(",\"rgb\":").append(quote(n.rgb))
                append('}')
            }
            append("]}")
        }
        append("]}")
    }

    fun quote(s: String?): String {
        if (s == null) return "null"
        val sb = StringBuilder(s.length + 2).append('"')
        for (c in s) {
            when (c) {
                '"' -> sb.append("\\\"")
                '\\' -> sb.append("\\\\")
                '\n' -> sb.append("\\n")
                '\r' -> sb.append("\\r")
                '\t' -> sb.append("\\t")
                else -> if (c < ' ') sb.append(String.format("\\u%04x", c.code)) else sb.append(c)
            }
        }
        return sb.append('"').toString()
    }
}

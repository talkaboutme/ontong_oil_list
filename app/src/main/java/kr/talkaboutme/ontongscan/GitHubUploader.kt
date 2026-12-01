package kr.talkaboutme.ontongscan

import java.net.HttpURLConnection
import java.net.URL
import java.util.Base64

data class UploadRequest(val url: String, val method: String, val headers: Map<String, String>, val json: String)

data class UploadResult(val ok: Boolean, val code: Int, val error: String?)

/** GitHub Contents API로 파일 하나를 새로 만든다(같은 경로가 있으면 실패하므로 경로에 시각을 넣는다). */
object GitHubUploader {

    fun buildRequest(repo: String, path: String, token: String, body: ByteArray, message: String): UploadRequest {
        val content = Base64.getEncoder().encodeToString(body)
        val json = "{\"message\":${ScanJson.quote(message)},\"content\":\"$content\",\"branch\":\"main\"}"
        return UploadRequest(
            url = "https://api.github.com/repos/$repo/contents/$path",
            method = "PUT",
            headers = mapOf(
                "Authorization" to "Bearer $token",
                "Accept" to "application/vnd.github+json",
                "X-GitHub-Api-Version" to "2022-11-28",
                "Content-Type" to "application/json; charset=utf-8",
            ),
            json = json,
        )
    }

    fun send(req: UploadRequest): UploadResult = try {
        val conn = URL(req.url).openConnection() as HttpURLConnection
        conn.requestMethod = req.method
        conn.connectTimeout = 15_000
        conn.readTimeout = 60_000
        conn.doOutput = true
        req.headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
        conn.outputStream.use { it.write(req.json.toByteArray(Charsets.UTF_8)) }
        val code = conn.responseCode
        if (code in 200..299) {
            UploadResult(true, code, null)
        } else {
            val err = conn.errorStream?.bufferedReader()?.use { it.readText() }?.take(300)
            UploadResult(false, code, err)
        }
    } catch (e: Exception) {
        UploadResult(false, -1, e.toString())
    }
}

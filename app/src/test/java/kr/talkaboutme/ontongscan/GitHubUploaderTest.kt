package kr.talkaboutme.ontongscan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GitHubUploaderTest {

    private val req = GitHubUploader.buildRequest(
        repo = "talkaboutme/ontong_oil_list",
        path = "data/raw/scan-20261201-163000.json",
        token = "t",
        body = "abc".toByteArray(),
        message = "수집 \"원본\"",
    )

    @Test
    fun urlAndMethod() {
        assertEquals("https://api.github.com/repos/talkaboutme/ontong_oil_list/contents/data/raw/scan-20261201-163000.json", req.url)
        assertEquals("PUT", req.method)
    }

    @Test
    fun headers() {
        assertEquals("Bearer t", req.headers["Authorization"])
        assertEquals("application/vnd.github+json", req.headers["Accept"])
        assertEquals("2022-11-28", req.headers["X-GitHub-Api-Version"])
    }

    @Test
    fun bodyHasBase64ContentBranchAndEscapedMessage() {
        assertTrue(req.json, req.json.contains("\"content\":\"YWJj\""))
        assertTrue(req.json, req.json.contains("\"branch\":\"main\""))
        assertTrue(req.json, req.json.contains("\"message\":\"수집 \\\"원본\\\"\""))
    }
}

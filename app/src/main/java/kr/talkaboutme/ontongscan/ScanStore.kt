package kr.talkaboutme.ontongscan

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import java.io.File

/** 설정(토큰·저장소·대상 앱)과 업로드 대기 파일. 토큰은 앱 내부 저장소에만 둔다. */
class ScanStore(context: Context) {
    private val prefs = context.getSharedPreferences("scan", Context.MODE_PRIVATE)
    private val dir = File(context.filesDir, "scans").apply { mkdirs() }

    var token: String?
        get() = prefs.getString("token", null)?.takeIf { it.isNotBlank() }
        set(v) = prefs.edit().putString("token", v?.trim()).apply()

    var repo: String
        get() = prefs.getString("repo", null)?.takeIf { it.isNotBlank() } ?: DEFAULT_REPO
        set(v) = prefs.edit().putString("repo", v.trim()).apply()

    var targetPackage: String?
        get() = prefs.getString("target_package", null)
        set(v) = prefs.edit().putString("target_package", v).apply()

    var lastResult: String?
        get() = prefs.getString("last_result", null)
        set(v) = prefs.edit().putString("last_result", v).apply()

    private var pendingName: String?
        get() = prefs.getString("last_scan_file", null)
        set(v) = prefs.edit().putString("last_scan_file", v).apply()

    fun saveScan(name: String, json: String): File {
        val f = File(dir, name)
        f.writeText(json, Charsets.UTF_8)
        pendingName = name
        return f
    }

    fun pendingUpload(): File? = pendingName?.let { File(dir, it) }?.takeIf { it.exists() }

    /** 네트워크 작업: 메인 스레드에서 부르지 않는다. */
    fun upload(file: File): UploadResult {
        val t = token ?: return UploadResult(false, 0, "토큰이 없습니다. 앱에서 토큰을 입력하세요.").also {
            lastResult = "${file.name}: 업로드 안 됨 (토큰 없음)"
        }
        val req = GitHubUploader.buildRequest(repo, "data/raw/${file.name}", t, file.readBytes(), "수집 원본 ${file.name}")
        val res = GitHubUploader.send(req)
        lastResult = if (res.ok) {
            pendingName = null
            "${file.name}: 업로드 완료"
        } else {
            "${file.name}: 업로드 실패 (${res.code}) ${res.error.orEmpty().take(120)}"
        }
        return res
    }

    companion object {
        const val DEFAULT_REPO = "talkaboutme/ontong_oil_list"
    }
}

object TargetApp {
    /** 런처 앱 중 라벨에 '온통대전' 또는 '대전사랑'이 들어간 앱의 패키지. */
    fun find(pm: PackageManager): String? {
        val intent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(intent, 0)
            .firstOrNull { ScanPlan.isTargetLabel(it.loadLabel(pm)) }
            ?.activityInfo?.packageName
            ?.takeIf { it != "kr.talkaboutme.ontongscan" }
    }
}

package kr.talkaboutme.ontongscan

import android.app.Activity
import android.content.ComponentName
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.util.TypedValue
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

/** 설정 화면: 토큰·저장소 입력, 접근성 켜기 안내, 업로드 다시 시도, 마지막 결과. */
class MainActivity : Activity() {

    private lateinit var store: ScanStore
    private lateinit var status: TextView
    private lateinit var tokenInput: EditText
    private lateinit var repoInput: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ScanStore(this)
        if (store.targetPackage == null) store.targetPackage = TargetApp.find(packageManager)

        val pad = dp(20)
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }
        fun label(s: String, size: Float = 15f) = TextView(this).apply {
            text = s
            setTextSize(TypedValue.COMPLEX_UNIT_SP, size)
            setPadding(0, dp(12), 0, dp(4))
        }.also { col.addView(it) }
        fun button(s: String, onClick: () -> Unit) = Button(this).apply {
            text = s
            setOnClickListener { onClick() }
        }.also { col.addView(it, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT)) }

        label("온통 주유소 수집", 22f)
        label(
            "사용법\n" +
                "1. 아래에 GitHub 토큰을 넣고 저장\n" +
                "2. '접근성 설정 열기' → 설치된 앱 → 온통 주유소 수집 → 켜기\n" +
                "3. 온통대전 → 가맹점 찾기 → 전체 → 주유소 목록까지 들어가기\n" +
                "4. 오른쪽의 '수집' 버튼을 누르고 폰을 그대로 두기 (2~3분)",
            14f,
        )

        status = label("")

        label("GitHub 토큰 (이 저장소 Contents 읽기/쓰기)")
        tokenInput = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            hint = if (store.token != null) "저장됨 (바꾸려면 새로 입력)" else "github_pat_…"
        }.also { col.addView(it, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT)) }

        label("저장소")
        repoInput = EditText(this).apply {
            setText(store.repo)
            inputType = InputType.TYPE_CLASS_TEXT
        }.also { col.addView(it, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT)) }

        button("저장") {
            tokenInput.text.toString().trim().takeIf { it.isNotEmpty() }?.let { store.token = it }
            store.repo = repoInput.text.toString()
            tokenInput.setText("")
            tokenInput.hint = "저장됨 (바꾸려면 새로 입력)"
            Toast.makeText(this, "저장했어요", Toast.LENGTH_SHORT).show()
            refresh()
        }
        button("접근성 설정 열기") { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        button("온통대전 앱 다시 찾기") {
            store.targetPackage = TargetApp.find(packageManager)
            refresh()
        }
        button("업로드 다시 시도") {
            val f = store.pendingUpload()
            if (f == null) {
                Toast.makeText(this, "올릴 파일이 없어요", Toast.LENGTH_SHORT).show()
            } else {
                Thread {
                    val res = store.upload(f)
                    runOnUiThread {
                        Toast.makeText(this, if (res.ok) "업로드 완료" else "업로드 실패 (${res.code})", Toast.LENGTH_LONG).show()
                        refresh()
                    }
                }.start()
            }
        }

        setContentView(ScrollView(this).apply { addView(col) })
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    private fun refresh() {
        val enabled = isServiceEnabled()
        status.text = buildString {
            append("접근성: ").append(if (enabled) "켜짐" else "꺼짐 — 설정에서 켜 주세요").append('\n')
            append("온통대전 앱: ").append(store.targetPackage ?: "찾지 못함").append('\n')
            append("토큰: ").append(if (store.token != null) "저장됨" else "없음").append('\n')
            append("대기 중인 업로드: ").append(store.pendingUpload()?.name ?: "없음").append('\n')
            append("마지막 결과: ").append(store.lastResult ?: "-")
        }
    }

    private fun isServiceEnabled(): Boolean {
        val enabled = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: return false
        val me = ComponentName(this, ScannerService::class.java)
        return enabled.split(':').any { ComponentName.unflattenFromString(it) == me }
    }

    private fun dp(v: Int): Int =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()
}

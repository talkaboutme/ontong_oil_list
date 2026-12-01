package kr.talkaboutme.ontongscan

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Color
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.TextView
import android.widget.Toast
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * 온통대전 앱이 앞에 있을 때만 '수집' 버튼을 띄운다. 누르면 목록을 천천히 끝까지 내리며
 * 화면마다 접근성 트리를 저장하고, 끝나면 GitHub에 원본을 올린다. 화면 내용 해석은 서버(파서)가 한다.
 */
class ScannerService : AccessibilityService() {

    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private lateinit var store: ScanStore
    private var button: TextView? = null

    @Volatile private var scanning = false
    @Volatile private var cancelRequested = false

    override fun onServiceConnected() {
        store = ScanStore(this)
        if (store.targetPackage == null) store.targetPackage = TargetApp.find(packageManager)
        addButton()
        refreshButton()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        when (event?.eventType) {
            AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED,
            AccessibilityEvent.TYPE_WINDOWS_CHANGED -> refreshButton()
        }
    }

    override fun onInterrupt() {
        cancelRequested = true
    }

    override fun onDestroy() {
        cancelRequested = true
        button?.let { runCatching { (getSystemService(WINDOW_SERVICE) as WindowManager).removeView(it) } }
        button = null
        worker.shutdownNow()
        super.onDestroy()
    }

    private fun foregroundPackage(): String? = runCatching { rootInActiveWindow?.packageName?.toString() }.getOrNull()

    private fun isTargetInFront(): Boolean {
        val target = store.targetPackage ?: return false
        return foregroundPackage() == target
    }

    // ---- 버튼 ----

    private fun dp(v: Int): Int =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun addButton() {
        val tv = TextView(this).apply {
            text = "수집"
            setTextColor(Color.WHITE)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 15f)
            gravity = Gravity.CENTER
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = GradientDrawable().apply {
                cornerRadius = dp(28).toFloat()
                setColor(Color.parseColor("#CC1F7A6E"))
            }
            visibility = View.GONE
            setOnClickListener { onButtonClick() }
        }
        val lp = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            x = dp(8)
        }
        (getSystemService(WINDOW_SERVICE) as WindowManager).addView(tv, lp)
        button = tv
    }

    private fun refreshButton() {
        main.post {
            val b = button ?: return@post
            b.visibility = if (scanning || isTargetInFront()) View.VISIBLE else View.GONE
            if (!scanning) b.text = "수집"
        }
    }

    private fun setButtonText(s: String) = main.post { button?.text = s }

    private fun toast(s: String) = main.post { Toast.makeText(this, s, Toast.LENGTH_LONG).show() }

    private fun onButtonClick() {
        if (scanning) {
            cancelRequested = true
            setButtonText("중지 중…")
            return
        }
        if (!isTargetInFront()) {
            toast("온통대전의 '가맹점 찾기 → 주유소' 목록에서 눌러 주세요.")
            return
        }
        scanning = true
        cancelRequested = false
        setButtonText("시작…")
        worker.execute {
            try {
                runScan()
            } catch (e: Exception) {
                store.lastResult = "수집 중 오류: $e"
                toast("수집 중 오류가 났어요: ${e.message}")
            } finally {
                scanning = false
                refreshButton()
            }
        }
    }

    // ---- 수집 ----

    private fun runScan() {
        val target = store.targetPackage ?: return
        val startedMs = System.currentTimeMillis()
        val pages = ArrayList<ScanPage>()
        val detector = ScanEndDetector(repeatLimit = ScanPlan.END_REPEATS)
        var sameStreak = 0
        var reason = "max_pages"

        for (step in 0 until ScanPlan.MAX_PAGES) {
            if (cancelRequested) { reason = "cancelled"; break }
            val root = rootInActiveWindow
            if (root == null || root.packageName?.toString() != target) { reason = "left_app"; break }

            val page = ScanPage(pages.size, NodeSnapshot.capture(root))
            val same = detector.sameAsLast(page)
            if (detector.isEnd(page)) { reason = "no_change"; break }
            if (same) sameStreak++ else { sameStreak = 0; pages.add(page) }
            setButtonText("중지\n${pages.size}쪽")

            // 화면이 그대로면 목록 끝에서 다음 묶음을 불러오도록 빠르게 한 번 더 민다.
            if (!scrollOnce(root, push = sameStreak > 0)) { reason = "scroll_failed"; break }
            Thread.sleep(ScanPlan.waitMs(sameStreak))
        }

        val dm = resources.displayMetrics
        val scan = Scan(
            appVersion = BuildConfig.VERSION_NAME,
            sourcePackage = target,
            startedAt = ScanPlan.isoKst(startedMs),
            finishedAt = ScanPlan.isoKst(System.currentTimeMillis()),
            endReason = reason,
            screenW = dm.widthPixels,
            screenH = dm.heightPixels,
            pages = pages,
        )
        val file = store.saveScan(ScanPlan.fileName(startedMs), ScanJson.encode(scan))
        setButtonText("올리는 중…")
        val res = store.upload(file)
        toast(
            "${pages.size}쪽 수집 (종료: ${reasonKo(reason)}). " +
                if (res.ok) "GitHub에 올렸어요." else "업로드 실패 — 앱에서 다시 시도하세요. ${res.error.orEmpty().take(80)}"
        )
    }

    private fun reasonKo(r: String) = when (r) {
        "no_change" -> "목록 끝"
        "cancelled" -> "중지"
        "left_app" -> "온통대전을 벗어남"
        "scroll_failed" -> "스크롤 실패"
        "max_pages" -> "최대 쪽수"
        else -> r
    }

    /**
     * 평소: 천천히 끌고 끝에서 잠깐 멈춰(관성 없이) 손을 뗀다.
     * push: 빠르게 튕긴다(목록 끝에서 다음 묶음 불러오기용). 제스처가 안 되면 스크롤 동작으로 대체.
     */
    private fun scrollOnce(root: AccessibilityNodeInfo, push: Boolean): Boolean {
        val list = NodeSnapshot.largestScrollable(root)
        val r = Rect()
        val dm = resources.displayMetrics
        if (list != null) list.getBoundsInScreen(r) else r.set(0, 0, dm.widthPixels, dm.heightPixels)
        val s = ScanPlan.swipe(r.left, r.top, r.right, r.bottom, screenH = dm.heightPixels, push = push)

        val move = Path().apply { moveTo(s.x.toFloat(), s.startY.toFloat()); lineTo(s.x.toFloat(), s.endY.toFloat()) }
        if (s.release) {
            if (dispatchAndWait(GestureDescription.StrokeDescription(move, 0, s.durationMs, false))) return true
            return list?.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD) ?: false
        }
        val stroke = GestureDescription.StrokeDescription(move, 0, s.durationMs, true)
        if (dispatchAndWait(stroke)) {
            val hold = Path().apply { moveTo(s.x.toFloat(), s.endY.toFloat()); lineTo(s.x.toFloat(), s.endY + 1f) }
            if (dispatchAndWait(stroke.continueStroke(hold, 0, ScanPlan.HOLD_MS, false))) return true
        }
        return list?.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD) ?: false
    }

    private fun dispatchAndWait(stroke: GestureDescription.StrokeDescription): Boolean {
        val latch = CountDownLatch(1)
        var ok = false
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        val sent = dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) { ok = true; latch.countDown() }
            override fun onCancelled(gestureDescription: GestureDescription?) { latch.countDown() }
        }, main)
        if (!sent) return false
        latch.await(5, TimeUnit.SECONDS)
        return ok
    }
}

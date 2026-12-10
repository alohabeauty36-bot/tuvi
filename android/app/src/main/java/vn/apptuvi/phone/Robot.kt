package vn.apptuvi.phone

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Path
import android.graphics.Rect
import android.os.Build
import android.os.Bundle
import android.view.Display
import android.view.accessibility.AccessibilityNodeInfo
import java.io.ByteArrayOutputStream
import java.text.Normalizer
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/** Một phần tử trên màn hình (đã chụp lại thông tin để dùng sau). */
class UiNode(val node: AccessibilityNodeInfo, val index: Int) {
    val text: String = node.text?.toString() ?: ""
    val desc: String = node.contentDescription?.toString() ?: ""
    val viewId: String = node.viewIdResourceName?.substringAfter(":id/") ?: ""
    val cls: String = node.className?.toString()?.substringAfterLast('.') ?: ""
    val bounds: Rect = Rect().also { node.getBoundsInScreen(it) }
    val clickable: Boolean = node.isClickable
    val editable: Boolean = node.isEditable
    val enabled: Boolean = node.isEnabled
    val label: String get() = text.ifEmpty { desc }

    fun describe(): String {
        val sb = StringBuilder("[$index] $cls")
        if (text.isNotEmpty()) sb.append(" text=\"${text.take(70).replace('\n', ' ')}\"")
        if (desc.isNotEmpty() && desc != text) sb.append(" desc=\"${desc.take(70).replace('\n', ' ')}\"")
        if (viewId.isNotEmpty()) sb.append(" id=$viewId")
        if (clickable) sb.append(" clickable")
        if (editable) sb.append(" editable")
        if (!enabled) sb.append(" disabled")
        sb.append(" @(${bounds.centerX()},${bounds.centerY()})")
        return sb.toString()
    }
}

/** Các thao tác tự bấm trên màn hình, dùng AccessibilityService. */
class Robot(private val svc: AccessibilityService) {
    val screenW: Int get() = svc.resources.displayMetrics.widthPixels
    val screenH: Int get() = svc.resources.displayMetrics.heightPixels

    fun sleep(ms: Long) = Thread.sleep(ms)

    fun currentPackage(): String = svc.rootInActiveWindow?.packageName?.toString() ?: ""

    /** Chụp danh sách phần tử đang hiện (có chữ, mô tả, id, hoặc bấm được). */
    fun snapshot(limit: Int = 160): List<UiNode> {
        val out = ArrayList<UiNode>()
        val roots = ArrayList<AccessibilityNodeInfo>()
        try {
            svc.windows?.forEach { w -> w.root?.let { roots.add(it) } }
        } catch (_: Exception) {
        }
        if (roots.isEmpty()) svc.rootInActiveWindow?.let { roots.add(it) }
        val stack = ArrayDeque<AccessibilityNodeInfo>()
        roots.reversed().forEach { stack.addLast(it) }
        while (stack.isNotEmpty() && out.size < limit) {
            val n = stack.removeLast()
            if (!n.isVisibleToUser) continue
            val hasInfo = !n.text.isNullOrEmpty() || !n.contentDescription.isNullOrEmpty() || n.isClickable || n.isEditable
            if (hasInfo) {
                val r = Rect().also { n.getBoundsInScreen(it) }
                if (r.width() > 0 && r.height() > 0) out.add(UiNode(n, out.size))
            }
            for (i in n.childCount - 1 downTo 0) n.getChild(i)?.let { stack.addLast(it) }
        }
        return out
    }

    fun screenText(nodes: List<UiNode> = snapshot()): String =
        nodes.joinToString(" | ") { it.label }.lowercase()

    fun dump(nodes: List<UiNode>): String = nodes.joinToString("\n") { it.describe() }

    /** Tìm phần tử có chữ/mô tả khớp một trong các từ (so khớp không dấu, không phân biệt hoa thường). */
    fun find(nodes: List<UiNode>, words: List<String>, exact: Boolean = true, region: ((Rect) -> Boolean)? = null): UiNode? {
        val keys = words.map { norm(it) }
        for (k in keys) {
            val hit = nodes.firstOrNull { n ->
                val cands = listOf(norm(n.text), norm(n.desc)).filter { it.isNotEmpty() }
                val ok = cands.any { c -> if (exact) c == k else c.contains(k) }
                ok && n.enabled && (region == null || region(n.bounds))
            }
            if (hit != null) return hit
        }
        return null
    }

    fun findId(nodes: List<UiNode>, ids: List<String>): UiNode? =
        nodes.firstOrNull { n -> ids.any { n.viewId.equals(it, true) } }

    /** Bấm: ưu tiên ACTION_CLICK trên phần tử (hoặc cha bấm được), không được thì chạm vào giữa phần tử. */
    fun click(n: UiNode): Boolean {
        var cur: AccessibilityNodeInfo? = n.node
        var depth = 0
        while (cur != null && depth < 6) {
            if (cur.isClickable && cur.isEnabled) {
                if (cur.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true
                break
            }
            cur = cur.parent
            depth++
        }
        return tap(n.bounds.centerX().toFloat(), n.bounds.centerY().toFloat())
    }

    fun tap(x: Float, y: Float): Boolean {
        val p = Path().apply { moveTo(x, y) }
        return gesture(GestureDescription.StrokeDescription(p, 0, 80))
    }

    fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, ms: Long = 350): Boolean {
        val p = Path().apply { moveTo(x1, y1); lineTo(x2, y2) }
        return gesture(GestureDescription.StrokeDescription(p, 0, ms))
    }

    fun scrollDown() = swipe(screenW / 2f, screenH * 0.75f, screenW / 2f, screenH * 0.3f)
    fun scrollUp() = swipe(screenW / 2f, screenH * 0.3f, screenW / 2f, screenH * 0.75f)

    private fun gesture(stroke: GestureDescription.StrokeDescription): Boolean {
        val latch = CountDownLatch(1)
        var ok = false
        val started = svc.dispatchGesture(GestureDescription.Builder().addStroke(stroke).build(),
            object : AccessibilityService.GestureResultCallback() {
                override fun onCompleted(g: GestureDescription?) { ok = true; latch.countDown() }
                override fun onCancelled(g: GestureDescription?) { latch.countDown() }
            }, null)
        if (!started) return false
        latch.await(3, TimeUnit.SECONDS)
        return ok
    }

    /** Điền chữ vào ô nhập. Không được thì dán qua bộ nhớ tạm. */
    fun setText(n: UiNode, value: String): Boolean {
        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, value)
        }
        if (n.node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) return true
        return try {
            n.node.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
            val cm = svc.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
            cm.setPrimaryClip(ClipData.newPlainText("caption", value))
            n.node.performAction(AccessibilityNodeInfo.ACTION_PASTE)
        } catch (e: Exception) {
            false
        }
    }

    fun hideKeyboard(hidden: Boolean) {
        try {
            svc.softKeyboardController.setShowMode(
                if (hidden) AccessibilityService.SHOW_MODE_HIDDEN else AccessibilityService.SHOW_MODE_AUTO)
        } catch (_: Exception) {
        }
    }

    fun back() = svc.performGlobalAction(AccessibilityService.GLOBAL_ACTION_BACK)
    fun home() = svc.performGlobalAction(AccessibilityService.GLOBAL_ACTION_HOME)

    /** Chụp màn hình (Android 11 trở lên). Trả về JPEG hoặc null. */
    fun screenshot(): ByteArray? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return null
        val latch = CountDownLatch(1)
        var out: ByteArray? = null
        val ex = Executors.newSingleThreadExecutor()
        try {
            svc.takeScreenshot(Display.DEFAULT_DISPLAY, ex, object : AccessibilityService.TakeScreenshotCallback {
                override fun onSuccess(res: AccessibilityService.ScreenshotResult) {
                    try {
                        val hw = Bitmap.wrapHardwareBuffer(res.hardwareBuffer, res.colorSpace)
                        val bmp = hw?.copy(Bitmap.Config.ARGB_8888, false)
                        res.hardwareBuffer.close()
                        if (bmp != null) {
                            val scale = 720f / bmp.width.coerceAtLeast(1)
                            val small = if (scale < 1f) Bitmap.createScaledBitmap(bmp, 720, (bmp.height * scale).toInt(), true) else bmp
                            val bos = ByteArrayOutputStream()
                            small.compress(Bitmap.CompressFormat.JPEG, 70, bos)
                            out = bos.toByteArray()
                        }
                    } catch (e: Exception) {
                        AppLog.i("Không chụp được màn hình: ${e.message}")
                    }
                    latch.countDown()
                }

                override fun onFailure(code: Int) {
                    latch.countDown()
                }
            })
            latch.await(5, TimeUnit.SECONDS)
        } catch (e: Exception) {
            AppLog.i("Không chụp được màn hình: ${e.message}")
        } finally {
            ex.shutdown()
        }
        return out
    }

    companion object {
        /** Bỏ dấu tiếng Việt, chữ thường, gọn khoảng trắng: "Tải lên" -> "tai len". */
        fun norm(s: String): String {
            val n = Normalizer.normalize(s.lowercase().replace('đ', 'd'), Normalizer.Form.NFD)
            return n.replace(Regex("\\p{M}+"), "").replace(Regex("\\s+"), " ").trim()
        }
    }
}

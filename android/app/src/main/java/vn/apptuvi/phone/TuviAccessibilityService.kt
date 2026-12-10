package vn.apptuvi.phone

import android.accessibilityservice.AccessibilityService
import android.view.accessibility.AccessibilityEvent

/** Dịch vụ Trợ năng: vừa để tự bấm trong TikTok, vừa giữ máy chủ AppTuVi chạy nền. */
class TuviAccessibilityService : AccessibilityService() {
    companion object {
        @Volatile var running: TuviAccessibilityService? = null
    }

    private var server: Server? = null

    override fun onServiceConnected() {
        super.onServiceConnected()
        running = this
        server = Server(this).also { it.start() }
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}

    override fun onInterrupt() {}

    override fun onDestroy() {
        server?.stop()
        server = null
        if (running === this) running = null
        super.onDestroy()
    }

    override fun onUnbind(intent: android.content.Intent?): Boolean {
        server?.stop()
        server = null
        if (running === this) running = null
        return super.onUnbind(intent)
    }
}

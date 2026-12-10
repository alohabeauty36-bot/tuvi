package vn.apptuvi.phone

import android.app.Activity
import android.app.KeyguardManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper

/** Màn hình trong suốt: bật sáng màn hình, mở khóa (nếu máy không đặt mật khẩu), rồi tự đóng. */
class WakeActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setShowWhenLocked(true)
        setTurnScreenOn(true)
        try {
            (getSystemService(KEYGUARD_SERVICE) as KeyguardManager).requestDismissKeyguard(this, null)
        } catch (_: Exception) {
        }
        Handler(Looper.getMainLooper()).postDelayed({ finish() }, 1500)
    }
}

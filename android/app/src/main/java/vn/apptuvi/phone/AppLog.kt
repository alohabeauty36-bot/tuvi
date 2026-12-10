package vn.apptuvi.phone

import android.util.Log
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Nhật ký ngắn hiện trên màn hình app (giữ 300 dòng gần nhất trong RAM). */
object AppLog {
    private val lines = ArrayDeque<String>()
    private val fmt = SimpleDateFormat("dd/MM HH:mm:ss", Locale.US)
    var listener: (() -> Unit)? = null

    @Synchronized
    fun i(msg: String) {
        Log.i("AppTuVi", msg)
        lines.addLast(fmt.format(Date()) + "  " + msg)
        while (lines.size > 300) lines.removeFirst()
        listener?.invoke()
    }

    @Synchronized
    fun text(): String = lines.reversed().joinToString("\n")
}

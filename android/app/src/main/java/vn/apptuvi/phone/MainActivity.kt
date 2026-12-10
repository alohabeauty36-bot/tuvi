package vn.apptuvi.phone

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

/** Màn hình cài đặt (viết bằng code, không cần thư viện giao diện). */
class MainActivity : Activity() {
    private val red = Color.parseColor("#A3262E")
    private val gold = Color.parseColor("#C9A253")
    private val dark = Color.parseColor("#2A1420")
    private val bg = Color.parseColor("#F3F2F7")

    private lateinit var prefs: Prefs
    private lateinit var statusView: TextView
    private lateinit var logView: TextView
    private lateinit var fBot: EditText
    private lateinit var fPc: EditText
    private lateinit var fKey: EditText
    private lateinit var fModel: EditText
    private lateinit var fBudget: EditText
    private lateinit var fStats: EditText
    private lateinit var cAi: CheckBox
    private val handler = Handler(Looper.getMainLooper())
    private val refresher = object : Runnable {
        override fun run() {
            refresh()
            handler.postDelayed(this, 2000)
        }
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        window.statusBarColor = dark

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(bg)
            setPadding(dp(16), dp(16), dp(16), dp(32))
        }
        root.addView(TextView(this).apply {
            text = "AppTuVi Phone"
            textSize = 24f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(dark)
        })
        root.addView(TextView(this).apply {
            text = "Máy chủ AI trên điện thoại: nhận video từ máy tính qua Telegram, tự đăng TikTok, báo lỗi cho bạn."
            setTextColor(Color.DKGRAY)
            setPadding(0, dp(4), 0, dp(12))
        })

        statusView = TextView(this).apply {
            setTextColor(Color.BLACK)
            textSize = 14f
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = card(Color.WHITE)
        }
        root.addView(statusView)

        root.addView(section("1. Bật quyền"))
        root.addView(help("Bật “AppTuVi tự đăng TikTok” trong Trợ năng. Nếu Android báo “Cài đặt bị hạn chế”: vào Cài đặt > Ứng dụng > AppTuVi Phone > dấu ⋮ > Cho phép cài đặt bị hạn chế, rồi bật lại."))
        root.addView(button("Mở cài đặt Trợ năng", red) { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) })
        root.addView(button("Cho chạy nền không bị tắt (pin)", dark) { askBattery() })

        root.addView(section("2. Telegram"))
        root.addView(help("Tạo một bot MỚI cho điện thoại bằng @BotFather (khác bot của máy tính). Trong @BotFather bật “Bot-to-Bot Communication” cho CẢ HAI bot."))
        fBot = field("Mã bot của điện thoại (token)", prefs.botToken, secret = true)
        root.addView(label("Mã bot của điện thoại")); root.addView(fBot)
        fPc = field("vd. AppTuViPcBot", prefs.pcBot)
        root.addView(label("Tên bot của máy tính (không cần @)")); root.addView(fPc)
        root.addView(button("Thử kết nối Telegram", dark) { testTelegram() })

        root.addView(section("3. AI Claude (tùy chọn)"))
        root.addView(help("Khi TikTok đổi giao diện làm app không tìm thấy nút, AI sẽ đọc màn hình và chọn nút đúng. AI cũng trả lời khi bạn nhắn bot điện thoại."))
        cAi = CheckBox(this).apply { text = "Bật AI"; isChecked = prefs.aiEnabled }
        root.addView(cAi)
        fKey = field("sk-ant-...", prefs.claudeKey, secret = true)
        root.addView(label("API key Claude")); root.addView(fKey)
        fModel = field("claude-haiku-5-5", prefs.aiModel)
        root.addView(label("Model (rẻ nhất: claude-haiku-5-5)")); root.addView(fModel)
        fBudget = field("3", prefs.aiBudget.toString(), number = true)
        root.addView(label("Ngân sách AI mỗi tháng (USD)")); root.addView(fBudget)
        root.addView(button("Thử AI", dark) { testAi() })

        root.addView(section("4. Lịch"))
        fStats = field("21:45", prefs.statsAt)
        root.addView(label("Giờ đọc số liệu kênh mỗi ngày (trước giờ máy tính gửi báo cáo)")); root.addView(fStats)

        root.addView(button("LƯU CÀI ĐẶT", red) { save() })
        root.addView(button("Đọc số liệu kênh ngay", gold) {
            val s = Server.instance
            if (s == null) toast("Hãy bật Trợ năng trước.") else { s.requestStats(); toast("Đã hẹn đọc số liệu.") }
        })
        root.addView(button("Ghép đôi lại với chủ máy", Color.GRAY) {
            prefs.ownerChatId = ""
            toast("Đã xóa chủ máy cũ. Nhắn /start ${prefs.pairCode} cho bot điện thoại.")
        })

        root.addView(section("Nhật ký"))
        logView = TextView(this).apply {
            textSize = 12f
            typeface = Typeface.MONOSPACE
            setTextColor(Color.DKGRAY)
            setPadding(dp(10), dp(10), dp(10), dp(10))
            background = card(Color.WHITE)
        }
        root.addView(logView)

        setContentView(ScrollView(this).apply { addView(root) })
        AppLog.listener = { runOnUiThread { logView.text = AppLog.text() } }
    }

    override fun onResume() {
        super.onResume()
        handler.post(refresher)
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(refresher)
    }

    private fun refresh() {
        val svcOn = TuviAccessibilityService.running != null
        val owner = prefs.ownerChatId
        val tiktok = TikTokFlow.PACKAGES.firstOrNull {
            try { packageManager.getPackageInfo(it, 0); true } catch (e: Exception) { false }
        }
        val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
        val sb = StringBuilder()
        sb.append(if (svcOn) "✅ Trợ năng: đang bật\n" else "❌ Trợ năng: CHƯA BẬT (máy chủ chưa chạy)\n")
        sb.append("Máy chủ: ${if (svcOn) Server.status else "chưa chạy"}\n")
        sb.append(if (tiktok != null) "✅ TikTok: đã cài\n" else "❌ TikTok: chưa cài\n")
        sb.append(if (pm.isIgnoringBatteryOptimizations(packageName)) "✅ Chạy nền: được phép\n" else "⚠️ Chạy nền: có thể bị tắt khi tiết kiệm pin\n")
        sb.append(if (prefs.botToken.isNotEmpty()) "✅ Bot điện thoại: đã nhập\n" else "❌ Bot điện thoại: chưa nhập\n")
        sb.append(if (prefs.pcBot.isNotEmpty()) "✅ Bot máy tính: @${prefs.pcBot}\n" else "❌ Bot máy tính: chưa nhập\n")
        if (owner.isNotEmpty()) sb.append("✅ Chủ máy: đã ghép đôi (báo lỗi gửi về đây)")
        else sb.append("👉 Ghép đôi: mở bot điện thoại trong Telegram và gửi  /start ${prefs.pairCode}")
        Server.instance?.let { s ->
            val pend = s.jobs.pending().size
            sb.append("\nVideo đang chờ: $pend")
            if (prefs.paused) sb.append(" (đang tạm dừng)")
        }
        statusView.text = sb.toString()
        logView.text = AppLog.text()
    }

    private fun save() {
        prefs.botToken = fBot.text.toString()
        prefs.pcBot = fPc.text.toString()
        prefs.claudeKey = fKey.text.toString()
        prefs.aiModel = fModel.text.toString()
        prefs.aiEnabled = cAi.isChecked
        prefs.aiBudget = fBudget.text.toString().replace(',', '.').toFloatOrNull() ?: 3f
        val t = fStats.text.toString().trim()
        if (Regex("^([01]\\d|2[0-3]):[0-5]\\d$").matches(t)) prefs.statsAt = t else toast("Giờ đọc số liệu phải dạng 21:45")
        toast("Đã lưu.")
        refresh()
    }

    private fun testTelegram() {
        save()
        Thread {
            val msg = try {
                val me = Telegram(prefs.botToken).me()
                "Kết nối được bot @${me.optString("username")}." +
                    if (prefs.ownerChatId.isEmpty()) " Giờ mở bot này trong Telegram và gửi /start ${prefs.pairCode}" else ""
            } catch (e: Exception) {
                e.message ?: "Lỗi"
            }
            runOnUiThread { toast(msg, long = true); AppLog.i(msg) }
        }.start()
    }

    private fun testAi() {
        save()
        Thread {
            val msg = try {
                val r = Claude(prefs).create("Trả lời đúng 3 từ tiếng Việt.",
                    JSONArray().put(JSONObject().put("role", "user").put("content", "Chào bạn")), maxTokens = 30)
                "AI trả lời: " + Claude.textOf(r)
            } catch (e: Exception) {
                e.message ?: "Lỗi"
            }
            runOnUiThread { toast(msg, long = true); AppLog.i(msg) }
        }.start()
    }

    private fun askBattery() {
        try {
            startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName")))
        } catch (e: Exception) {
            startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
        }
    }

    // ------------------------------------------------------------------ giao diện
    private fun card(color: Int) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(10).toFloat()
    }

    private fun section(t: String) = TextView(this).apply {
        text = t
        textSize = 17f
        setTypeface(typeface, Typeface.BOLD)
        setTextColor(red)
        setPadding(0, dp(20), 0, dp(4))
    }

    private fun help(t: String) = TextView(this).apply {
        text = t
        textSize = 13f
        setTextColor(Color.DKGRAY)
        setPadding(0, 0, 0, dp(6))
    }

    private fun label(t: String) = TextView(this).apply {
        text = t
        textSize = 13f
        setTextColor(dark)
        setPadding(0, dp(8), 0, dp(2))
    }

    private fun field(hint: String, value: String, secret: Boolean = false, number: Boolean = false) = EditText(this).apply {
        this.hint = hint
        setText(value)
        setSingleLine()
        inputType = when {
            secret -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            number -> InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
            else -> InputType.TYPE_CLASS_TEXT
        }
        background = card(Color.WHITE)
        setPadding(dp(12), dp(10), dp(12), dp(10))
    }

    private fun button(t: String, color: Int, onClick: () -> Unit) = Button(this).apply {
        text = t
        setTextColor(Color.WHITE)
        isAllCaps = false
        background = card(color)
        gravity = Gravity.CENTER
        setOnClickListener { onClick() }
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(8) }
    }

    private fun toast(t: String, long: Boolean = false) =
        Toast.makeText(this, t, if (long) Toast.LENGTH_LONG else Toast.LENGTH_SHORT).show()

    @Suppress("unused")
    private fun hide(v: View) { v.visibility = View.GONE }
}

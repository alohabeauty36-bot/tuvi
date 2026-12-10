package vn.apptuvi.phone

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONArray
import org.json.JSONObject
import kotlin.random.Random

/** Cài đặt của app (lưu trong máy, không gửi đi đâu). */
class Prefs(ctx: Context) {
    private val sp: SharedPreferences = ctx.applicationContext.getSharedPreferences("apptuvi", Context.MODE_PRIVATE)

    private fun str(k: String, d: String = "") = sp.getString(k, d) ?: d
    private fun put(k: String, v: String) = sp.edit().putString(k, v).apply()

    /** Mã bot Telegram RIÊNG của điện thoại (tạo bằng @BotFather, khác bot của máy tính). */
    var botToken: String get() = str("bot_token").trim(); set(v) = put("bot_token", v.trim())

    /** Tên bot của máy tính (vd. AppTuViPcBot), không có @. Chỉ nhận lệnh đăng video từ bot này. */
    var pcBot: String get() = str("pc_bot").trim().removePrefix("@"); set(v) = put("pc_bot", v.trim().removePrefix("@"))

    /** Chat ID của chủ máy (người nhận báo lỗi). Tự điền khi chủ nhắn mã ghép đôi cho bot. */
    var ownerChatId: String get() = str("owner_chat"); set(v) = put("owner_chat", v.trim())

    /** Mã ghép đôi 6 số: chủ máy nhắn "/start <mã>" cho bot điện thoại. */
    val pairCode: String
        get() {
            var c = str("pair_code")
            if (c.isEmpty()) {
                c = (100000 + Random.nextInt(900000)).toString()
                put("pair_code", c)
            }
            return c
        }

    var claudeKey: String get() = str("claude_key").trim(); set(v) = put("claude_key", v.trim())
    var aiModel: String get() = str("ai_model", "claude-haiku-5-5"); set(v) = put("ai_model", v.trim().ifEmpty { "claude-haiku-5-5" })
    var aiEnabled: Boolean get() = sp.getBoolean("ai_on", true); set(v) = sp.edit().putBoolean("ai_on", v).apply()

    /** Giờ đọc số liệu kênh mỗi ngày (trước giờ máy tính gửi báo cáo). */
    var statsAt: String get() = str("stats_at", "21:45"); set(v) = put("stats_at", v.trim())

    var paused: Boolean get() = sp.getBoolean("paused", false); set(v) = sp.edit().putBoolean("paused", v).apply()
    var updateOffset: Long get() = sp.getLong("offset", 0); set(v) = sp.edit().putLong("offset", v).apply()
    var lastStatsDay: String get() = str("stats_day"); set(v) = put("stats_day", v)

    /** Chi phí AI tháng này (USD), để không tiêu quá ngân sách. */
    var aiMonth: String get() = str("ai_month"); set(v) = put("ai_month", v)
    var aiUsd: Float get() = sp.getFloat("ai_usd", 0f); set(v) = sp.edit().putFloat("ai_usd", v).apply()
    var aiBudget: Float get() = sp.getFloat("ai_budget", 3f); set(v) = sp.edit().putFloat("ai_budget", v).apply()

    /** Danh sách tài khoản máy tính gửi sang: [{name, handle, nickname}] */
    var accounts: JSONArray
        get() = try { JSONArray(str("accounts", "[]")) } catch (e: Exception) { JSONArray() }
        set(v) = put("accounts", v.toString())

    fun rememberAccount(name: String, handle: String, nickname: String) {
        if (name.isEmpty()) return
        val arr = accounts
        val out = JSONArray()
        var found = false
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("name") == name) {
                found = true
                o.put("handle", handle.ifEmpty { o.optString("handle") })
                o.put("nickname", nickname.ifEmpty { o.optString("nickname") })
            }
            out.put(o)
        }
        if (!found) out.put(JSONObject().put("name", name).put("handle", handle).put("nickname", nickname))
        accounts = out
    }

    fun ready(): Boolean = botToken.isNotEmpty()
}

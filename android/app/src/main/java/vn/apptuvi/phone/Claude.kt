package vn.apptuvi.phone

import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Gọi API Claude (Messages API) trực tiếp từ điện thoại.
 * Dùng cho: (1) xử lý màn hình TikTok lạ khi cách bấm có sẵn không tìm thấy nút,
 * (2) đọc số liệu kênh khi không tự đọc được, (3) trả lời chủ máy nhắn qua Telegram.
 */
class Claude(private val prefs: Prefs) {
    class AiError(msg: String) : Exception(msg)

    // Giá mỗi triệu token (USD): vào, ra. Giống tuvi/agent.py trên máy tính.
    private val prices = mapOf(
        "claude-haiku-5-5" to (0.10 to 0.50),
        "claude-sonnet-5-5" to (2.00 to 10.00),
        "claude-opus-5-5" to (4.00 to 20.00),
    )

    fun available(): Boolean = prefs.aiEnabled && prefs.claudeKey.isNotEmpty() && !overBudget()

    fun overBudget(): Boolean {
        rollMonth()
        return prefs.aiBudget > 0 && prefs.aiUsd >= prefs.aiBudget
    }

    private fun rollMonth() {
        val m = SimpleDateFormat("yyyy-MM", Locale.US).format(Date())
        if (prefs.aiMonth != m) {
            prefs.aiMonth = m
            prefs.aiUsd = 0f
        }
    }

    private fun record(model: String, usage: JSONObject?) {
        if (usage == null) return
        val (pin, pout) = prices[model] ?: (2.0 to 10.0)
        val usd = (usage.optInt("input_tokens") * pin + usage.optInt("output_tokens") * pout +
                usage.optInt("cache_read_input_tokens") * pin * 0.1 +
                usage.optInt("cache_creation_input_tokens") * pin * 1.25) / 1e6
        rollMonth()
        prefs.aiUsd = prefs.aiUsd + usd.toFloat()
    }

    /** Gọi một lần. Trả về JSON phản hồi của Messages API. */
    fun create(system: String, messages: JSONArray, tools: JSONArray? = null, toolChoice: JSONObject? = null,
               maxTokens: Int = 800): JSONObject {
        if (prefs.claudeKey.isEmpty()) throw AiError("Chưa có API key Claude trong app điện thoại.")
        if (overBudget()) throw AiError("AI đã dùng hết ngân sách tháng (${prefs.aiBudget} USD).")
        val model = prefs.aiModel
        val body = JSONObject()
            .put("model", model)
            .put("max_tokens", maxTokens)
            .put("system", system)
            .put("messages", messages)
        if (tools != null) body.put("tools", tools)
        if (toolChoice != null) body.put("tool_choice", toolChoice)
        // Tắt "suy nghĩ" để không trả tiền token suy nghĩ (Haiku: disabled, Sonnet 5.5: between_tools)
        when {
            model.startsWith("claude-haiku") -> body.put("thinking", JSONObject().put("type", "disabled"))
            model.startsWith("claude-sonnet-5-5") -> body.put("thinking", JSONObject().put("type", "between_tools"))
        }
        val headers = mapOf("x-api-key" to prefs.claudeKey, "anthropic-version" to "2023-06-01")
        var (code, text) = Http.postJson("https://api.anthropic.com/v1/messages", body, headers, 120_000, allowError = true)
        if (code == 400 && text.contains("thinking", ignoreCase = true) && body.has("thinking")) {
            body.remove("thinking")
            val r = Http.postJson("https://api.anthropic.com/v1/messages", body, headers, 120_000, allowError = true)
            code = r.first; text = r.second
        }
        if (code !in 200..299) {
            val msg = try { JSONObject(text).optJSONObject("error")?.optString("message") ?: text } catch (e: Exception) { text }
            throw AiError(when (code) {
                401 -> "API key Claude không đúng."
                429 -> "Claude đang quá tải hoặc hết hạn mức, thử lại sau."
                else -> "Claude báo lỗi (mã $code): ${msg.take(160)}"
            })
        }
        val resp = JSONObject(text)
        record(model, resp.optJSONObject("usage"))
        return resp
    }

    companion object {
        fun textOf(resp: JSONObject): String {
            val c = resp.optJSONArray("content") ?: return ""
            val sb = StringBuilder()
            for (i in 0 until c.length()) {
                val b = c.optJSONObject(i) ?: continue
                if (b.optString("type") == "text") sb.append(b.optString("text"))
            }
            return sb.toString().trim()
        }

        fun toolUses(resp: JSONObject): List<JSONObject> {
            val c = resp.optJSONArray("content") ?: return emptyList()
            return (0 until c.length()).mapNotNull { c.optJSONObject(it) }.filter { it.optString("type") == "tool_use" }
        }

        fun tool(name: String, desc: String, props: JSONObject, required: List<String>): JSONObject =
            JSONObject().put("name", name).put("description", desc).put("input_schema",
                JSONObject().put("type", "object").put("properties", props).put("required", JSONArray(required)))

        fun prop(type: String, desc: String, enum: List<String>? = null): JSONObject {
            val o = JSONObject().put("type", type).put("description", desc)
            if (enum != null) o.put("enum", JSONArray(enum))
            return o
        }
    }
}

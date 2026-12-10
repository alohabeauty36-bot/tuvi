package vn.apptuvi.phone

import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Bot Telegram của điện thoại: nhận việc từ bot máy tính, nhận lệnh của chủ máy, báo lỗi. */
class Telegram(private val token: String) {
    class TgError(msg: String) : Exception(msg)

    private fun url(method: String) = "https://api.telegram.org/bot$token/$method"

    fun call(method: String, params: JSONObject, readTimeoutMs: Int = 60_000): Any? {
        if (token.isEmpty()) throw TgError("Chưa có mã bot Telegram của điện thoại.")
        val (code, body) = try {
            Http.postJson(url(method), params, readTimeoutMs = readTimeoutMs, allowError = true)
        } catch (e: Exception) {
            throw TgError("Không kết nối được Telegram: ${e.message?.replace(token, "***")?.take(150)}")
        }
        val d = try { JSONObject(body) } catch (e: Exception) { JSONObject() }
        if (!d.optBoolean("ok")) {
            val desc = d.optString("description", body.take(150))
            if (code == 401) throw TgError("Mã bot điện thoại không đúng. Kiểm tra lại mã @BotFather đưa.")
            throw TgError("Telegram báo lỗi: $desc")
        }
        return d.opt("result")
    }

    fun me(): JSONObject = call("getMe", JSONObject()) as JSONObject

    fun updates(offset: Long, timeoutSec: Int = 50): JSONArray =
        call("getUpdates", JSONObject().put("offset", offset).put("timeout", timeoutSec)
            .put("allowed_updates", JSONArray().put("message")), readTimeoutMs = (timeoutSec + 15) * 1000) as? JSONArray
            ?: JSONArray()

    /** chat có thể là số (chat ID) hoặc "@tenbot". Tin dài tự chia nhỏ. */
    fun send(chat: String, text: String, html: Boolean = false) {
        if (chat.isEmpty()) return
        var rest = text
        while (rest.isNotEmpty()) {
            val part = rest.take(3900)
            rest = rest.drop(3900)
            val p = JSONObject().put("chat_id", chat).put("text", part).put("disable_web_page_preview", true)
            if (html) p.put("parse_mode", "HTML")
            call("sendMessage", p)
        }
    }

    fun sendPhoto(chat: String, jpeg: ByteArray, caption: String) {
        val (_, body) = Http.postMultipart(url("sendPhoto"), mapOf("chat_id" to chat, "caption" to caption.take(1000)),
            "photo", "manhinh.jpg", "image/jpeg", jpeg)
        if (!body.contains("\"ok\":true")) throw TgError("Không gửi được ảnh: ${body.take(150)}")
    }

    /** Tải file video bot nhận được (bot chỉ tải được file tối đa 20 MB). */
    fun download(fileId: String, dest: File) {
        val f = call("getFile", JSONObject().put("file_id", fileId)) as JSONObject
        val path = f.optString("file_path")
        if (path.isEmpty()) throw TgError("Telegram không cho tải file (file quá 20 MB?).")
        Http.download("https://api.telegram.org/file/bot$token/$path", dest)
    }
}

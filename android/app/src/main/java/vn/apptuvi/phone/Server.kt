package vn.apptuvi.phone

import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Environment
import android.os.PowerManager
import android.provider.MediaStore
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Máy chủ AppTuVi trên điện thoại. Chạy bên trong dịch vụ Trợ năng nên luôn sống khi Trợ năng đang bật.
 *
 * - Luồng "telegram": nhận tin từ bot máy tính (video + thông tin đăng) và từ chủ máy (lệnh, hỏi AI).
 * - Luồng "worker": tới giờ thì tự đăng video, mỗi tối đọc số liệu kênh, báo kết quả về máy tính.
 * Lỗi nào cũng nhắn chủ máy qua Telegram, kèm ảnh chụp màn hình nếu có.
 */
class Server(private val svc: TuviAccessibilityService) : FlowEvents {
    companion object {
        const val VERSION = 1
        @Volatile var instance: Server? = null
        @Volatile var status: String = "Chưa chạy"
        private const val TAG = "#tuvi"
    }

    private val ctx: Context = svc.applicationContext
    val prefs = Prefs(ctx)
    val jobs = JobStore(ctx)
    private val ai = Claude(prefs)
    private val robot = Robot(svc)
    private val flow = TikTokFlow(ctx, robot, ai, this)
    @Volatile private var running = false
    @Volatile private var statsRequested = false
    @Volatile private var busy = false
    private var lastHello = 0L
    private val chat = ArrayList<JSONObject>() // trò chuyện gần đây với chủ máy (cho AI)

    private fun tg() = Telegram(prefs.botToken)

    fun start() {
        if (running) return
        running = true
        instance = this
        Thread({ pollLoop() }, "tuvi-telegram").start()
        Thread({ workLoop() }, "tuvi-worker").start()
        AppLog.i("Máy chủ AppTuVi đã chạy.")
    }

    fun requestStats() {
        statsRequested = true
    }

    fun stop() {
        running = false
        if (instance === this) instance = null
        status = "Đã dừng"
    }

    // ================================================================== Telegram
    private fun pollLoop() {
        var warned = false
        while (running) {
            if (!prefs.ready()) {
                status = "Chưa có mã bot Telegram"
                Thread.sleep(5000)
                continue
            }
            try {
                val ups = tg().updates(prefs.updateOffset + 0, 50)
                status = if (busy) "Đang làm việc" else "Đang chờ việc"
                warned = false
                for (i in 0 until ups.length()) {
                    val u = ups.getJSONObject(i)
                    prefs.updateOffset = u.optLong("update_id") + 1
                    u.optJSONObject("message")?.let { m ->
                        try { handle(m) } catch (e: Exception) { AppLog.i("Lỗi xử lý tin: ${e.message}") }
                    }
                }
            } catch (e: Exception) {
                status = "Mất kết nối Telegram"
                if (!warned) AppLog.i("Telegram: ${e.message}")
                warned = true
                Thread.sleep(10_000)
            }
        }
    }

    private fun handle(m: JSONObject) {
        val from = m.optJSONObject("from") ?: return
        val chatObj = m.optJSONObject("chat") ?: return
        val chatId = chatObj.optLong("id").toString()
        val text = m.optString("text").ifEmpty { m.optString("caption") }.trim()

        // 1) Tin từ bot máy tính
        if (from.optBoolean("is_bot")) {
            if (prefs.pcBot.isNotEmpty() && from.optString("username").equals(prefs.pcBot, true)) handlePc(m, text)
            return
        }
        if (chatObj.optString("type") != "private") return

        // 2) Ghép đôi chủ máy
        if (prefs.ownerChatId.isEmpty()) {
            val code = text.removePrefix("/start").removePrefix("/pair").trim()
            if (code == prefs.pairCode) {
                prefs.ownerChatId = chatId
                AppLog.i("Đã ghép đôi với chủ máy (chat $chatId).")
                tg().send(chatId, "✅ Đã ghép đôi. Điện thoại sẽ báo lỗi về đây.\n\n" + helpText())
            } else {
                tg().send(chatId, "Đây là bot riêng của AppTuVi. Hãy gửi: /start <mã ghép đôi hiện trong app trên điện thoại>")
            }
            return
        }
        if (chatId != prefs.ownerChatId) return // người lạ: bỏ qua

        // 3) Lệnh của chủ máy
        handleOwner(text)
    }

    private fun handlePc(m: JSONObject, text: String) {
        if (!text.startsWith(TAG)) return
        val d = try { JSONObject(text.removePrefix(TAG).trim()) } catch (e: Exception) { return }
        when (d.optString("t")) {
            "job" -> {
                val j = jobs.getOrNew(d.optLong("id"))
                if (j.status in setOf("xong", "dang_dang")) return
                j.account = d.optString("account")
                j.handle = d.optString("handle")
                j.nickname = d.optString("nickname")
                j.caption = d.optString("caption")
                j.title = d.optString("title")
                j.postAt = d.optLong("post_at") * 1000
                j.expiresAt = d.optLong("expires_at") * 1000
                j.hasInfo = true
                j.attempts = 0; j.error = ""; j.retryAt = 0
                if (j.status in setOf("loi", "het_han")) j.status = "chua_du"
                prefs.rememberAccount(j.account, j.handle, j.nickname)
                checkComplete(j)
            }
            "file" -> {
                val doc = m.optJSONObject("document") ?: m.optJSONObject("video") ?: return
                val j = jobs.getOrNew(d.optLong("id"))
                if (j.status in setOf("xong", "dang_dang")) return
                j.fileId = doc.optString("file_id")
                if (j.status in setOf("loi", "het_han")) j.status = "chua_du"
                checkComplete(j)
            }
            "accounts" -> {
                val arr = d.optJSONArray("items") ?: JSONArray()
                for (i in 0 until arr.length()) arr.optJSONObject(i)?.let {
                    prefs.rememberAccount(it.optString("name"), it.optString("handle"), it.optString("nickname"))
                }
                AppLog.i("Máy tính gửi danh sách ${arr.length()} tài khoản.")
            }
            "stats_request" -> statsRequested = true
            "ping" -> { lastHello = 0; AppLog.i("Máy tính hỏi thăm.") }
            "cancel" -> jobs.get(d.optLong("id"))?.let {
                if (it.status != "dang_dang") { it.status = "het_han"; it.error = "Máy tính đã hủy"; jobs.save() }
            }
        }
    }

    private fun checkComplete(j: Job) {
        if (j.hasInfo && j.fileId.isNotEmpty() && j.status == "chua_du") {
            j.status = "san_sang"
            AppLog.i("Nhận video #${j.id} cho ${j.account}, đăng lúc ${fmtTime(j.postAt)}.")
            toPc(JSONObject().put("t", "ack").put("id", j.id))
        }
        jobs.save()
    }

    private fun toPc(d: JSONObject) {
        if (prefs.pcBot.isEmpty()) return
        try {
            tg().send("@" + prefs.pcBot, "$TAG $d")
        } catch (e: Exception) {
            AppLog.i("Không gửi được về máy tính: ${e.message}")
        }
    }

    /** Nhắn chủ máy (kèm ảnh chụp màn hình nếu có). */
    fun alert(text: String, shot: ByteArray? = null) {
        AppLog.i(text.lines().first())
        val owner = prefs.ownerChatId
        if (owner.isEmpty()) return
        try {
            if (shot != null) {
                tg().sendPhoto(owner, shot, text.take(1000))
                if (text.length > 1000) tg().send(owner, text.drop(1000))
            } else tg().send(owner, text)
        } catch (e: Exception) {
            AppLog.i("Không nhắn được chủ máy: ${e.message}")
        }
    }

    override fun onCaptcha(account: String, shot: ByteArray?) {
        alert("🧩 TikTok hiện captcha ở tài khoản $account.\nHãy cầm điện thoại kéo/ghép hình giúp. Mình chờ 15 phút rồi làm tiếp.", shot)
    }

    override fun onProgress(msg: String) {
        status = "Đang làm: $msg"
        AppLog.i(msg)
    }

    // ================================================================== lệnh của chủ máy
    private fun helpText() = "Lệnh:\n/status - tình trạng\n/queue - video đang chờ\n/stats - đọc số liệu kênh ngay\n" +
        "/pause - tạm dừng đăng\n/resume - đăng lại\n/retry - đăng lại video lỗi gần nhất (hoặc /retry <số>)\n" +
        "Hoặc nhắn tự do, AI sẽ trả lời."

    private fun handleOwner(text: String) {
        val cmd = text.split(" ").first().lowercase().substringBefore("@")
        val arg = text.substringAfter(" ", "").trim()
        val reply: String = when (cmd) {
            "/start", "/help" -> helpText()
            "/status" -> statusText()
            "/queue" -> queueText()
            "/stats" -> { statsRequested = true; "Sẽ đọc số liệu các kênh ngay khi rảnh." }
            "/pause" -> { prefs.paused = true; "⏸ Đã tạm dừng đăng. Gửi /resume để đăng lại." }
            "/resume" -> { prefs.paused = false; "▶️ Đã bật đăng lại." }
            "/retry" -> retry(arg.toLongOrNull())
            else -> aiChat(text)
        }
        tg().send(prefs.ownerChatId, reply)
    }

    fun statusText(): String {
        val pend = jobs.pending()
        val next = pend.filter { it.status == "san_sang" }.minByOrNull { it.postAt }
        val failed = jobs.all().count { it.status == "loi" && System.currentTimeMillis() - it.createdAt < 86_400_000 }
        return "📱 AppTuVi Phone v${Server.VERSION}\nTrạng thái: $status${if (prefs.paused) " (đang tạm dừng)" else ""}\n" +
            "Trợ năng: đang bật\nVideo chờ: ${pend.size}${next?.let { ", video tới: #${it.id} ${it.account} lúc ${fmtTime(it.postAt)}" } ?: ""}\n" +
            "Lỗi 24 giờ qua: $failed\nTikTok: ${flow.installedPackage() ?: "chưa cài"}\n" +
            "AI: ${if (ai.available()) prefs.aiModel else "tắt/chưa có key"}, tháng này ${"%.3f".format(prefs.aiUsd)} USD"
    }

    private fun queueText(): String {
        val list = jobs.all().takeLast(10).reversed()
        if (list.isEmpty()) return "Chưa có video nào."
        return list.joinToString("\n") { "#${it.id} ${it.account} ${fmtTime(it.postAt)} - ${statusVi(it.status)}${if (it.error.isNotEmpty()) ": ${it.error.take(60)}" else ""}" }
    }

    private fun statusVi(s: String) = when (s) {
        "chua_du" -> "đang nhận file"; "san_sang" -> "chờ đăng"; "dang_dang" -> "đang đăng"
        "xong" -> "đã đăng"; "loi" -> "lỗi"; "het_han" -> "hết hạn"; else -> s
    }

    private fun retry(id: Long?): String {
        val j = (if (id != null) jobs.get(id) else jobs.all().lastOrNull { it.status == "loi" })
            ?: return "Không thấy video lỗi nào để đăng lại."
        if (j.localPath.isEmpty() && j.fileId.isEmpty()) return "Video #${j.id} không còn file."
        j.status = "san_sang"; j.retryAt = 0; j.attempts = 0; j.error = ""
        j.postAt = System.currentTimeMillis(); j.expiresAt = System.currentTimeMillis() + 6 * 3600_000
        jobs.save()
        return "🔁 Sẽ đăng lại video #${j.id} (${j.account}) ngay."
    }

    /** Chủ máy nhắn tự do: AI Claude trả lời, có thể xem trạng thái, đăng lại, tạm dừng... */
    private fun aiChat(text: String): String {
        if (!ai.available()) return "Chưa bật AI (thiếu API key Claude trong app điện thoại).\n\n" + helpText()
        val tools = JSONArray()
            .put(Claude.tool("get_status", "Xem tình trạng máy chủ điện thoại và hàng đợi video", JSONObject(), listOf()))
            .put(Claude.tool("retry_video", "Đăng lại một video lỗi", JSONObject().put("id", Claude.prop("integer", "Số video, bỏ trống = video lỗi gần nhất")), listOf()))
            .put(Claude.tool("read_stats", "Đọc số liệu các kênh TikTok ngay", JSONObject(), listOf()))
            .put(Claude.tool("set_paused", "Tạm dừng hoặc bật lại việc tự đăng", JSONObject().put("paused", Claude.prop("boolean", "true = tạm dừng")), listOf("paused")))
        val sys = "Bạn là trợ lý AI chạy trên điện thoại Android của chủ kênh TikTok tử vi (AppTuVi Phone). " +
            "Điện thoại nhận video từ máy tính qua Telegram và tự đăng lên TikTok. Trả lời ngắn gọn bằng tiếng Việt, dễ hiểu. " +
            "Dùng công cụ khi cần xem hoặc thay đổi trạng thái. Không bịa số liệu."
        chat.add(JSONObject().put("role", "user").put("content", text))
        while (chat.size > 8) chat.removeAt(0)
        while (chat.isNotEmpty() && chat[0].optString("role") != "user") chat.removeAt(0)
        val msgs = JSONArray()
        chat.forEach { msgs.put(it) }
        try {
            repeat(4) {
                val resp = ai.create(sys, msgs, tools, null, 700)
                val uses = Claude.toolUses(resp)
                msgs.put(JSONObject().put("role", "assistant").put("content", resp.getJSONArray("content")))
                if (uses.isEmpty() || resp.optString("stop_reason") != "tool_use") {
                    val answer = Claude.textOf(resp).ifEmpty { "(AI không trả lời)" }
                    chat.add(JSONObject().put("role", "assistant").put("content", answer))
                    return answer
                }
                val results = JSONArray()
                for (u in uses) {
                    val inp = u.optJSONObject("input") ?: JSONObject()
                    val out = when (u.optString("name")) {
                        "get_status" -> statusText() + "\n\n" + queueText()
                        "retry_video" -> retry(if (inp.has("id")) inp.optLong("id") else null)
                        "read_stats" -> { statsRequested = true; "Đã hẹn đọc số liệu ngay khi rảnh." }
                        "set_paused" -> { prefs.paused = inp.optBoolean("paused"); if (prefs.paused) "Đã tạm dừng" else "Đã bật lại" }
                        else -> "Không có công cụ này"
                    }
                    results.put(JSONObject().put("type", "tool_result").put("tool_use_id", u.optString("id")).put("content", out))
                }
                msgs.put(JSONObject().put("role", "user").put("content", results))
            }
            return "AI chưa trả lời xong, thử hỏi lại ngắn hơn."
        } catch (e: Exception) {
            chat.clear()
            return "AI lỗi: ${e.message}"
        }
    }

    // ================================================================== làm việc
    private fun workLoop() {
        Thread.sleep(3000)
        while (running) {
            try {
                tick()
            } catch (e: Exception) {
                AppLog.i("Lỗi vòng làm việc: ${e.message}")
            }
            Thread.sleep(5000)
        }
    }

    private fun tick() {
        val now = System.currentTimeMillis()
        if (prefs.ready() && now - lastHello > 30 * 60_000) {
            lastHello = now
            toPc(JSONObject().put("t", "hello").put("version", VERSION).put("queue", jobs.pending().size)
                .put("paused", prefs.paused).put("tiktok", flow.installedPackage() ?: "")
                .put("ai_usd", prefs.aiUsd.toDouble()))
        }
        // Hết hạn
        for (j in jobs.all()) {
            if (j.status in setOf("san_sang", "chua_du") && j.expiresAt in 1 until now) {
                j.status = "het_han"
                j.error = "Quá giờ đăng"
                jobs.save()
                cleanupFiles(j)
                toPc(JSONObject().put("t", "result").put("id", j.id).put("ok", false).put("msg", "Điện thoại nhận quá trễ, video hết hạn"))
            }
        }
        // Tải trước file video về bộ nhớ riêng của app
        jobs.all().firstOrNull { it.status == "san_sang" && it.localPath.isEmpty() && it.retryAt <= now }?.let { download(it) }
        if (prefs.paused) return
        // Đọc số liệu kênh mỗi ngày
        val today = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())
        val hm = SimpleDateFormat("HH:mm", Locale.US).format(Date())
        if (statsRequested || (prefs.lastStatsDay != today && hm >= prefs.statsAt)) {
            statsRequested = false
            prefs.lastStatsDay = today
            readAllStats()
            return
        }
        val j = jobs.nextDue(now) ?: return
        if (j.localPath.isEmpty()) return
        postJob(j)
    }

    private fun download(j: Job) {
        try {
            val dir = File(ctx.filesDir, "videos").apply { mkdirs() }
            val f = File(dir, "video_${j.id}.mp4")
            AppLog.i("Đang tải video #${j.id} từ Telegram...")
            tg().download(j.fileId, f)
            j.localPath = f.absolutePath
            jobs.save()
            AppLog.i("Đã tải xong video #${j.id} (${f.length() / 1024 / 1024} MB).")
        } catch (e: Exception) {
            j.attempts++
            j.error = "Không tải được video: ${e.message}"
            if (j.attempts >= 3) {
                j.status = "loi"
                alert("⚠️ Không tải được video #${j.id} (${j.account}) từ Telegram.\n${e.message}")
                toPc(JSONObject().put("t", "result").put("id", j.id).put("ok", false).put("msg", j.error))
            } else j.retryAt = System.currentTimeMillis() + 5 * 60_000
            jobs.save()
        }
    }

    private fun postJob(j: Job) {
        busy = true
        j.status = "dang_dang"
        jobs.save()
        AppLog.i("Bắt đầu đăng #${j.id} lên ${j.account} ${j.handle}")
        var uri: Uri? = null
        val wl = wake()
        try {
            uri = toGallery(j)
            robot.sleep(2500)
            flow.post(j.account, j.handle, j.nickname, j.caption)
            j.status = "xong"
            j.doneAt = System.currentTimeMillis()
            j.error = ""
            jobs.save()
            AppLog.i("✅ Đã đăng #${j.id} lên ${j.account}")
            toPc(JSONObject().put("t", "result").put("id", j.id).put("ok", true))
            cleanupFiles(j)
        } catch (e: Exception) {
            val kind = (e as? FlowError)?.kind ?: "loi"
            val msg = e.message ?: e.toString()
            val shot = robot.screenshot()
            j.attempts++
            j.error = msg
            val final = j.attempts >= 2 || kind in setOf("logout", "quyen") ||
                (j.expiresAt > 0 && System.currentTimeMillis() + 10 * 60_000 > j.expiresAt)
            if (final) {
                j.status = "loi"
                toPc(JSONObject().put("t", "result").put("id", j.id).put("ok", false).put("msg", msg.take(300)))
                alert("⚠️ Đăng video lỗi: ${j.account} ${j.handle}\n${j.title}\nLý do: $msg\n\nSửa xong gửi /retry ${j.id} để đăng lại.", shot)
            } else {
                j.status = "san_sang"
                j.retryAt = System.currentTimeMillis() + 10 * 60_000
                alert("⚠️ Đăng video #${j.id} (${j.account}) lỗi, 10 phút nữa thử lại.\nLý do: $msg", shot)
            }
            jobs.save()
        } finally {
            uri?.let { try { ctx.contentResolver.delete(it, null, null) } catch (_: Exception) {} }
            j.mediaUri = ""
            try { robot.home() } catch (_: Exception) {}
            try { wl?.release() } catch (_: Exception) {}
            busy = false
        }
    }

    private fun readAllStats() {
        val accs = prefs.accounts
        if (accs.length() == 0) return
        busy = true
        val wl = wake()
        val errs = ArrayList<String>()
        var shot: ByteArray? = null
        try {
            for (i in 0 until accs.length()) {
                val a = accs.optJSONObject(i) ?: continue
                val name = a.optString("name")
                try {
                    val s = flow.readStats(name, a.optString("handle"), a.optString("nickname"))
                    val d = JSONObject().put("t", "stats").put("account", name).put("handle", a.optString("handle"))
                    s.followers?.let { d.put("followers", it) }
                    s.following?.let { d.put("following", it) }
                    s.likes?.let { d.put("likes", it) }
                    toPc(d)
                    AppLog.i("Số liệu $name: ${s.followers} follower, ${s.likes} thích")
                } catch (e: Exception) {
                    errs.add("$name: ${e.message}")
                    if (shot == null) shot = robot.screenshot()
                }
            }
        } finally {
            try { robot.home() } catch (_: Exception) {}
            try { wl?.release() } catch (_: Exception) {}
            busy = false
        }
        if (errs.isNotEmpty()) alert("⚠️ Không đọc được số liệu kênh:\n" + errs.joinToString("\n"), shot)
    }

    // ================================================================== tiện ích
    /** Bật sáng màn hình và giữ sáng trong lúc tự bấm. */
    @Suppress("DEPRECATION")
    private fun wake(): PowerManager.WakeLock? {
        return try {
            val pm = ctx.getSystemService(Context.POWER_SERVICE) as PowerManager
            val wl = pm.newWakeLock(PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ACQUIRE_CAUSES_WAKEUP, "apptuvi:post")
            wl.acquire(15 * 60_000L)
            ctx.startActivity(Intent(ctx, WakeActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            Thread.sleep(2500)
            wl
        } catch (e: Exception) {
            AppLog.i("Không bật sáng màn hình được: ${e.message}")
            null
        }
    }

    /** Chép video vào thư viện (Movies/AppTuVi) ngay trước khi đăng, để nó là video mới nhất. */
    private fun toGallery(j: Job): Uri {
        val src = File(j.localPath)
        if (!src.exists()) throw FlowError("Không còn file video trong điện thoại.")
        val now = System.currentTimeMillis()
        val v = ContentValues().apply {
            put(MediaStore.Video.Media.DISPLAY_NAME, "tuvi_${j.id}_$now.mp4")
            put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
            put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/AppTuVi")
            put(MediaStore.Video.Media.DATE_TAKEN, now)
            put(MediaStore.Video.Media.IS_PENDING, 1)
        }
        val r = ctx.contentResolver
        val uri = r.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, v) ?: throw FlowError("Không lưu được video vào thư viện.")
        r.openOutputStream(uri)?.use { o -> src.inputStream().use { it.copyTo(o) } }
        r.update(uri, ContentValues().apply { put(MediaStore.Video.Media.IS_PENDING, 0) }, null, null)
        j.mediaUri = uri.toString()
        jobs.save()
        return uri
    }

    private fun cleanupFiles(j: Job) {
        if (j.localPath.isNotEmpty()) File(j.localPath).delete()
        j.localPath = ""
        jobs.save()
    }

    private fun fmtTime(ms: Long): String =
        if (ms <= 0) "?" else SimpleDateFormat("HH:mm dd/MM", Locale.US).format(Date(ms))
}

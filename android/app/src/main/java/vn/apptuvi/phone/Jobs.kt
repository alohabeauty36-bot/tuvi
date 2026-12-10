package vn.apptuvi.phone

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Một video cần đăng (máy tính gửi sang). id = id video bên máy tính. */
data class Job(
    val id: Long,
    var account: String = "",
    var handle: String = "",
    var nickname: String = "",
    var caption: String = "",
    var title: String = "",
    var postAt: Long = 0,
    var expiresAt: Long = 0,
    var fileId: String = "",
    var hasInfo: Boolean = false,
    var localPath: String = "",
    var mediaUri: String = "",
    /** chua_du | san_sang | dang_dang | xong | loi | het_han */
    var status: String = "chua_du",
    var attempts: Int = 0,
    var retryAt: Long = 0,
    var error: String = "",
    var createdAt: Long = System.currentTimeMillis(),
    var doneAt: Long = 0,
) {
    fun toJson(): JSONObject = JSONObject()
        .put("id", id).put("account", account).put("handle", handle).put("nickname", nickname)
        .put("caption", caption).put("title", title).put("post_at", postAt).put("expires_at", expiresAt)
        .put("file_id", fileId).put("has_info", hasInfo).put("local", localPath).put("media", mediaUri)
        .put("status", status).put("attempts", attempts).put("retry_at", retryAt).put("error", error)
        .put("created", createdAt).put("done_at", doneAt)

    companion object {
        fun from(o: JSONObject) = Job(
            id = o.optLong("id"), account = o.optString("account"), handle = o.optString("handle"),
            nickname = o.optString("nickname"), caption = o.optString("caption"), title = o.optString("title"),
            postAt = o.optLong("post_at"), expiresAt = o.optLong("expires_at"), fileId = o.optString("file_id"),
            hasInfo = o.optBoolean("has_info"), localPath = o.optString("local"), mediaUri = o.optString("media"),
            status = o.optString("status", "chua_du"), attempts = o.optInt("attempts"), retryAt = o.optLong("retry_at"),
            error = o.optString("error"), createdAt = o.optLong("created"), doneAt = o.optLong("done_at"),
        )
    }
}

/** Hàng đợi video, lưu trong file jobs.json của app (giữ được khi tắt máy). */
class JobStore(ctx: Context) {
    private val file = File(ctx.filesDir, "jobs.json")
    private val jobs = linkedMapOf<Long, Job>()

    init {
        try {
            if (file.exists()) {
                val arr = JSONArray(file.readText())
                for (i in 0 until arr.length()) Job.from(arr.getJSONObject(i)).let { jobs[it.id] = it }
            }
        } catch (e: Exception) {
            AppLog.i("Không đọc được hàng đợi cũ: ${e.message}")
        }
    }

    @Synchronized
    fun save() {
        // Chỉ giữ 200 việc gần nhất
        while (jobs.size > 200) jobs.remove(jobs.keys.first())
        val arr = JSONArray()
        jobs.values.forEach { arr.put(it.toJson()) }
        val tmp = File(file.parentFile, "jobs.json.tmp")
        tmp.writeText(arr.toString())
        tmp.renameTo(file)
    }

    @Synchronized
    fun getOrNew(id: Long): Job = jobs.getOrPut(id) { Job(id) }

    @Synchronized
    fun get(id: Long): Job? = jobs[id]

    @Synchronized
    fun all(): List<Job> = jobs.values.toList()

    /** Việc tới giờ đăng tiếp theo. */
    @Synchronized
    fun nextDue(now: Long): Job? = jobs.values
        .filter { it.status == "san_sang" && it.postAt <= now && it.retryAt <= now }
        .minByOrNull { it.postAt }

    @Synchronized
    fun pending(): List<Job> = jobs.values.filter { it.status in setOf("chua_du", "san_sang", "dang_dang") }
}

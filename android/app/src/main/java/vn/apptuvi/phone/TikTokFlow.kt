package vn.apptuvi.phone

import android.content.Context
import android.content.Intent
import android.graphics.Rect
import org.json.JSONArray
import org.json.JSONObject

/** Lỗi khi tự bấm. kind: captcha | logout | quyen | loi */
class FlowError(msg: String, val kind: String = "loi") : Exception(msg)

/** Báo ra ngoài khi gặp captcha (để nhắn chủ máy) và tiến độ. */
interface FlowEvents {
    fun onCaptcha(account: String, shot: ByteArray?)
    fun onProgress(msg: String)
}

data class Stats(val followers: Long?, val following: Long?, val likes: Long?, val handle: String)

/**
 * Tự bấm trong app TikTok: đổi tài khoản, đăng video mới nhất trong thư viện, đọc số liệu kênh.
 *
 * Mỗi bước có "cách bấm có sẵn" (tìm nút theo chữ tiếng Việt/Anh). Nếu sau vài giây không xong,
 * AI Claude đọc danh sách phần tử trên màn hình và chọn thao tác tiếp theo (nếu đã cài API key).
 * Không bao giờ tự giải captcha: gặp captcha thì chụp màn hình báo chủ máy và chờ người kéo.
 */
class TikTokFlow(
    private val ctx: Context,
    private val robot: Robot,
    private val ai: Claude,
    private val events: FlowEvents,
) {
    companion object {
        val PACKAGES = listOf("com.ss.android.ugc.trill", "com.zhiliaoapp.musically", "com.zhiliaoapp.musically.go")

        private val CAPTCHA = listOf("xac minh de tiep tuc", "xac minh ban la", "verify to continue", "captcha",
            "drag the slider", "drag the puzzle", "keo thanh truot", "keo manh ghep", "keo de ghep",
            "chon 2 doi tuong", "select 2 objects", "complete the puzzle", "hoan thanh cau do")
        private val LOGOUT = listOf("dang nhap vao tiktok", "log in to tiktok", "sign up for tiktok", "dang ky tiktok")
        private val PERMISSION_PKGS = listOf("com.google.android.permissioncontroller", "com.android.permissioncontroller")

        private val PROFILE_TAB = listOf("Hồ sơ", "Profile", "Tôi", "Me")
        private val CREATE_BTN = listOf("Tạo", "Create", "Đăng video", "Quay video", "Thêm", "Add", "Post video")
        private val UPLOAD_BTN = listOf("Tải lên", "Upload")
        private val GALLERY_MARK = listOf("Gần đây", "Recents", "Tất cả", "All", "Album", "Thư viện", "Gallery")
        private val NEXT_BTN = listOf("Tiếp", "Next", "Tiếp tục", "Continue")
        private val POST_BTN = listOf("Đăng", "Post", "Đăng ngay", "Post now")
        private val CONFIRM_BTN = listOf("Đăng ngay", "Post now", "Vẫn đăng", "Post anyway", "Đăng bây giờ")
        private val UPLOAD_FAIL = listOf("khong the dang", "dang khong thanh cong", "upload failed", "couldn't upload",
            "couldn't post", "tai len that bai", "dang that bai", "video upload failed")
        private val UPLOAD_OK = listOf("da dang", "your video has been posted", "video da duoc dang", "posted", "da tai len")
    }

    var pkg: String = ""
    private var account: String = ""
    private val history = ArrayList<String>()

    fun installedPackage(): String? = PACKAGES.firstOrNull {
        try { ctx.packageManager.getPackageInfo(it, 0); true } catch (e: Exception) { false }
    }

    // ------------------------------------------------------------------ mở app
    fun launch(fresh: Boolean = true) {
        pkg = installedPackage() ?: throw FlowError("Điện thoại chưa cài app TikTok.")
        val it = ctx.packageManager.getLaunchIntentForPackage(pkg) ?: throw FlowError("Không mở được app TikTok.")
        it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (fresh) it.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TASK)
        ctx.startActivity(it)
        robot.sleep(6000)
    }

    // ------------------------------------------------------------------ kiểm tra chung mỗi nhịp
    private fun guard(nodes: List<UiNode>) {
        val cur = robot.currentPackage()
        if (cur in PERMISSION_PKGS) {
            throw FlowError("TikTok đang xin quyền (máy ảnh/micro/ảnh). Hãy mở TikTok trên điện thoại, tự đăng 1 video và bấm Cho phép, rồi gửi lệnh /retry.", "quyen")
        }
        val txt = Robot.norm(robot.screenText(nodes))
        if (CAPTCHA.any { txt.contains(it) }) waitCaptcha()
        if (LOGOUT.any { txt.contains(it) }) {
            throw FlowError("Tài khoản TikTok trên điện thoại đã bị đăng xuất. Hãy đăng nhập lại trong app TikTok.", "logout")
        }
    }

    /** Gặp captcha: chụp màn hình báo chủ máy, chờ tối đa 15 phút cho người tự kéo. */
    private fun waitCaptcha() {
        AppLog.i("[$account] Gặp captcha, chờ người kéo...")
        events.onCaptcha(account, robot.screenshot())
        val until = System.currentTimeMillis() + 15 * 60_000
        while (System.currentTimeMillis() < until) {
            robot.sleep(10_000)
            val txt = Robot.norm(robot.screenText())
            if (CAPTCHA.none { txt.contains(it) }) {
                AppLog.i("[$account] Captcha đã xong, làm tiếp.")
                robot.sleep(2000)
                return
            }
        }
        throw FlowError("TikTok hiện captcha và không ai kéo trong 15 phút nên chưa đăng được.", "captcha")
    }

    // ------------------------------------------------------------------ bộ chạy từng bước
    /**
     * Chạy một bước cho tới khi `done` đúng.
     * heuristic trả về true nếu đã bấm/điền gì đó. Sau `aiAfterMs` mà chưa xong thì nhờ AI.
     */
    private fun step(name: String, goal: String, maxMs: Long = 40_000, aiAfterMs: Long = 9_000,
                     done: (List<UiNode>) -> Boolean, heuristic: (List<UiNode>) -> Boolean) {
        events.onProgress(name)
        val start = System.currentTimeMillis()
        var aiSteps = 0
        var relaunched = false
        while (true) {
            val nodes = robot.snapshot()
            guard(nodes)
            if (done(nodes)) return
            val elapsed = System.currentTimeMillis() - start
            if (elapsed > maxMs) throw FlowError("Không làm được bước \"$name\" (đã thử ${maxMs / 1000} giây).")
            val cur = robot.currentPackage()
            if (pkg.isNotEmpty() && cur != pkg && cur != "com.android.systemui" && cur.isNotEmpty()) {
                if (!relaunched) {
                    AppLog.i("Đang ở app khác ($cur), mở lại TikTok")
                    launch(fresh = false)
                    relaunched = true
                    continue
                }
            }
            if (elapsed < aiAfterMs || !ai.available()) {
                if (heuristic(nodes)) robot.sleep(1800) else robot.sleep(1200)
                continue
            }
            if (aiSteps >= 8) throw FlowError("AI cũng không làm được bước \"$name\".")
            aiSteps++
            aiAct(goal, nodes)
            robot.sleep(1800)
        }
    }

    /** Hỏi Claude nên bấm gì trên màn hình này, rồi làm theo. */
    private fun aiAct(goal: String, nodes: List<UiNode>) {
        val tool = Claude.tool("act", "Thực hiện MỘT thao tác trên màn hình điện thoại.", JSONObject()
            .put("action", Claude.prop("string", "Thao tác", listOf("click", "type", "back", "scroll_down", "scroll_up", "wait", "done", "fail")))
            .put("index", Claude.prop("integer", "Số [index] của phần tử (cho click/type)"))
            .put("text", Claude.prop("string", "Chữ cần điền (cho type)"))
            .put("reason", Claude.prop("string", "Lý do ngắn, tiếng Việt")), listOf("action", "reason"))
        val sys = "Bạn điều khiển app TikTok trên điện thoại Android của chủ kênh (qua Trợ năng) để đăng video tử vi " +
            "lên chính tài khoản của họ. Mỗi lượt bạn nhận mục tiêu và danh sách phần tử đang hiện " +
            "([index] loại text desc id clickable @(x,y)). Hãy gọi công cụ act với ĐÚNG MỘT thao tác đưa tới mục tiêu. " +
            "Chọn done khi mục tiêu đã đạt. Chọn fail nếu không thể làm được (giải thích trong reason). " +
            "Tuyệt đối không giải captcha/xác minh (gặp thì fail với reason 'captcha'), không xóa video, không đăng xuất, " +
            "không đổi cài đặt tài khoản, không mua gì, không nhắn tin. Đóng các hộp thoại quảng cáo/gợi ý bằng nút Bỏ qua/Để sau/Đóng hoặc back."
        val user = "Mục tiêu: $goal\n\nCác thao tác đã làm: ${history.takeLast(6).joinToString("; ").ifEmpty { "chưa có" }}\n\n" +
            "Màn hình (${robot.screenW}x${robot.screenH}):\n${robot.dump(nodes)}"
        val resp = try {
            ai.create(sys, JSONArray().put(JSONObject().put("role", "user").put("content", user)),
                JSONArray().put(tool), JSONObject().put("type", "tool").put("name", "act"), 300)
        } catch (e: Exception) {
            AppLog.i("AI lỗi: ${e.message}")
            return
        }
        val use = Claude.toolUses(resp).firstOrNull() ?: return
        val inp = use.optJSONObject("input") ?: return
        val action = inp.optString("action")
        val idx = inp.optInt("index", -1)
        val reason = inp.optString("reason")
        AppLog.i("AI: $action ${if (idx >= 0) "[$idx]" else ""} - $reason")
        history.add("$action ${if (idx >= 0) nodes.getOrNull(idx)?.label?.take(20) ?: idx.toString() else ""}")
        when (action) {
            "click" -> nodes.getOrNull(idx)?.let { robot.click(it) }
            "type" -> nodes.getOrNull(idx)?.let { robot.setText(it, inp.optString("text")) }
            "back" -> robot.back()
            "scroll_down" -> robot.scrollDown()
            "scroll_up" -> robot.scrollUp()
            "wait" -> robot.sleep(3000)
            "done" -> Unit
            "fail" -> {
                if (reason.contains("captcha", true)) waitCaptcha()
                else throw FlowError("AI dừng lại: $reason")
            }
        }
    }

    // ------------------------------------------------------------------ tiện ích tìm nút
    private fun bottom(r: Rect) = r.centerY() > robot.screenH * 0.82
    private fun top(r: Rect) = r.centerY() < robot.screenH * 0.14

    private fun clickWord(nodes: List<UiNode>, words: List<String>, exact: Boolean = true, region: ((Rect) -> Boolean)? = null): Boolean {
        val n = robot.find(nodes, words, exact, region) ?: return false
        return robot.click(n)
    }

    private fun hasWord(nodes: List<UiNode>, words: List<String>, exact: Boolean = true) = robot.find(nodes, words, exact) != null

    private fun isProfile(nodes: List<UiNode>): Boolean {
        val t = Robot.norm(robot.screenText(nodes))
        return (t.contains("follower") || t.contains("nguoi theo doi")) && (t.contains("following") || t.contains("dang follow") || t.contains("dang theo doi"))
    }

    private fun showsHandle(nodes: List<UiNode>, handle: String): Boolean {
        val h = Robot.norm(handle.removePrefix("@"))
        if (h.isEmpty()) return true
        return nodes.any { val t = Robot.norm(it.text).removePrefix("@"); t == h }
    }

    // ------------------------------------------------------------------ đổi tài khoản
    fun openProfile() {
        step("Mở trang Hồ sơ", "Mở tab Hồ sơ (Profile) ở thanh dưới cùng của TikTok",
            done = { isProfile(it) },
            heuristic = { clickWord(it, PROFILE_TAB, region = ::bottom) })
    }

    fun switchTo(handle: String, nickname: String) {
        openProfile()
        if (handle.isEmpty() || showsHandle(robot.snapshot(), handle)) return
        val h = handle.removePrefix("@")
        step("Đổi sang tài khoản @$h",
            "Đổi sang tài khoản TikTok @$h (tên hiển thị: ${nickname.ifEmpty { "không rõ" }}). " +
                "Trên trang Hồ sơ, bấm vào tên tài khoản ở trên cùng để mở danh sách tài khoản đã đăng nhập rồi chọn @$h. " +
                "Không thêm tài khoản mới. Mục tiêu đạt khi trang Hồ sơ hiện @$h.",
            maxMs = 60_000,
            done = { isProfile(it) && showsHandle(it, h) },
            heuristic = { nodes ->
                // Danh sách tài khoản đang mở: chọn đúng tài khoản
                val hn = Robot.norm(h)
                val inList = nodes.firstOrNull { n -> Robot.norm(n.text).removePrefix("@") == hn && !top(n.bounds) }
                    ?: if (nickname.isNotEmpty()) nodes.firstOrNull { n -> Robot.norm(n.text) == Robot.norm(nickname) && !top(n.bounds) } else null
                when {
                    inList != null -> robot.click(inList)
                    isProfile(nodes) -> {
                        // Bấm tên tài khoản ở giữa phía trên để mở danh sách
                        val title = nodes.firstOrNull { n -> top(n.bounds) && n.text.isNotEmpty() &&
                            kotlin.math.abs(n.bounds.centerX() - robot.screenW / 2) < robot.screenW / 4 }
                        title?.let { robot.click(it) } ?: false
                    }
                    else -> clickWord(nodes, PROFILE_TAB, region = ::bottom)
                }
            })
        AppLog.i("Đã chuyển sang @$h")
    }

    // ------------------------------------------------------------------ đăng video
    /** Đăng video mới nhất trong thư viện ảnh (app vừa lưu vào) với caption. */
    fun post(acc: String, handle: String, nickname: String, caption: String) {
        account = acc
        history.clear()
        launch(fresh = true)
        switchTo(handle, nickname)
        robot.hideKeyboard(true) // bàn phím không che nút Đăng
        try {
            postSteps(acc, caption)
        } finally {
            robot.hideKeyboard(false)
        }
    }

    private fun postSteps(acc: String, caption: String) {
        step("Mở màn hình tạo video", "Bấm nút tạo video (dấu + ở giữa thanh dưới cùng) để mở màn hình quay/tải lên",
            done = { hasWord(it, UPLOAD_BTN) || hasWord(it, GALLERY_MARK) },
            heuristic = { nodes ->
                clickWord(nodes, CREATE_BTN, region = ::bottom) || run {
                    // Không thấy chữ: chạm vào giữa thanh dưới (cùng hàng với nút Hồ sơ)
                    val prof = robot.find(nodes, PROFILE_TAB, region = ::bottom)
                    if (prof != null) robot.tap(robot.screenW / 2f, prof.bounds.centerY().toFloat()) else false
                }
            })

        step("Mở thư viện video", "Bấm Tải lên (Upload) để mở thư viện ảnh/video của điện thoại",
            done = { hasWord(it, GALLERY_MARK) && !hasWord(it, UPLOAD_BTN) || galleryGrid(it) != null && hasWord(it, GALLERY_MARK) },
            heuristic = { clickWord(it, UPLOAD_BTN) })

        var videoTab = false
        step("Chọn video mới nhất", "Trong thư viện, chọn video ĐẦU TIÊN (mới nhất, ở góc trên bên trái lưới) rồi để hiện nút Tiếp/Next",
            done = { nodes -> !hasWord(nodes, GALLERY_MARK) && (hasWord(nodes, NEXT_BTN, exact = false) || hasEditable(nodes)) },
            heuristic = { nodes ->
                if (!videoTab && clickWord(nodes, listOf("Video", "Videos"))) {
                    videoTab = true; true
                } else {
                    val first = galleryGrid(nodes)
                    when {
                        first != null && !selectedSomething(nodes) -> robot.click(first)
                        else -> clickWord(nodes, NEXT_BTN, exact = false)
                    }
                }
            })

        step("Sang màn hình đăng", "Bấm Tiếp/Next cho tới màn hình cuối có ô mô tả và nút Đăng/Post",
            maxMs = 60_000,
            done = { isPostScreen(it) },
            heuristic = { nodes ->
                clickWord(nodes, NEXT_BTN, exact = false, region = { it.centerY() > robot.screenH * 0.5 || it.centerX() > robot.screenW * 0.6 })
            })

        val want = Robot.norm(caption).take(14)
        step("Điền mô tả", "Điền mô tả bài đăng vào ô mô tả: $caption",
            done = { nodes -> want.isEmpty() || nodes.any { it.editable && Robot.norm(it.text).contains(want) } },
            heuristic = { nodes ->
                val box = nodes.firstOrNull { it.editable }
                box?.let { robot.setText(it, caption) } ?: false
            })
        robot.sleep(1200)

        var clickedPost = false
        step("Bấm Đăng", "Bấm nút Đăng (Post) màu đỏ ở dưới cùng để đăng video. Không bấm Bản nháp/Drafts. Nếu có hộp thoại xác nhận thì chọn Đăng ngay/Post now.",
            maxMs = 60_000,
            done = { nodes -> clickedPost && !isPostScreen(nodes) },
            heuristic = { nodes ->
                when {
                    clickWord(nodes, CONFIRM_BTN) -> true
                    else -> {
                        val btn = robot.find(nodes, listOf("Đăng", "Post"), region = { it.centerY() > robot.screenH * 0.7 })
                        if (btn != null) { clickedPost = robot.click(btn) || clickedPost; true }
                        else false
                    }
                }
            })

        // Theo dõi tải lên tối đa 2 phút
        val until = System.currentTimeMillis() + 120_000
        while (System.currentTimeMillis() < until) {
            robot.sleep(4000)
            val nodes = robot.snapshot()
            val t = Robot.norm(robot.screenText(nodes))
            if (CAPTCHA.any { t.contains(it) }) waitCaptcha()
            if (UPLOAD_FAIL.any { t.contains(it) }) throw FlowError("TikTok báo đăng không thành công.")
            if (UPLOAD_OK.any { t.contains(it) }) break
        }
        AppLog.i("[$acc] Đã bấm đăng xong.")
    }

    private fun hasEditable(nodes: List<UiNode>) = nodes.any { it.editable }

    private fun isPostScreen(nodes: List<UiNode>): Boolean =
        hasEditable(nodes) && robot.find(nodes, listOf("Đăng", "Post")) != null

    /** Ô video đầu tiên của lưới thư viện (ô vuông bấm được, trên cùng bên trái). */
    private fun galleryGrid(nodes: List<UiNode>): UiNode? {
        val w = robot.screenW
        return nodes.filter { n ->
            n.clickable && n.bounds.width() in (w / 6)..(w / 2) &&
                kotlin.math.abs(n.bounds.width() - n.bounds.height()) < n.bounds.width() * 0.6 &&
                n.bounds.top > robot.screenH * 0.12 && n.bounds.bottom < robot.screenH * 0.95
        }.minWithOrNull(compareBy<UiNode>({ it.bounds.top / 40 }, { it.bounds.left }))
    }

    private fun selectedSomething(nodes: List<UiNode>): Boolean =
        nodes.any { n -> Robot.norm(n.label).let { it.startsWith("tiep") || it.startsWith("next") } && n.enabled }

    // ------------------------------------------------------------------ đọc số liệu kênh
    fun readStats(acc: String, handle: String, nickname: String): Stats {
        account = acc
        history.clear()
        launch(fresh = true)
        switchTo(handle, nickname)
        robot.sleep(2500)
        val nodes = robot.snapshot()
        var s = parseStats(nodes, handle)
        if ((s.followers == null || s.likes == null) && ai.available()) s = aiStats(nodes, handle) ?: s
        if (s.followers == null) throw FlowError("Không đọc được số follower trên trang Hồ sơ.")
        return s
    }

    private fun parseStats(nodes: List<UiNode>, handle: String): Stats {
        fun near(labels: List<String>): Long? {
            val lab = robot.find(nodes, labels) ?: robot.find(nodes, labels, exact = false) ?: return null
            parseCount(lab.label)?.let { return it }
            val cand = nodes.filter { n ->
                n !== lab && parseCount(n.label) != null && n.bounds.bottom <= lab.bounds.top + 10 &&
                    kotlin.math.abs(n.bounds.centerX() - lab.bounds.centerX()) < lab.bounds.width().coerceAtLeast(80)
            }.maxByOrNull { it.bounds.bottom }
            return cand?.let { parseCount(it.label) }
        }
        return Stats(
            followers = near(listOf("Follower", "Followers", "Người theo dõi")),
            following = near(listOf("Đang Follow", "Following", "Đang theo dõi")),
            likes = near(listOf("Thích", "Likes", "Lượt thích")),
            handle = handle,
        )
    }

    private fun aiStats(nodes: List<UiNode>, handle: String): Stats? {
        val tool = Claude.tool("stats", "Ghi số liệu đọc được trên trang Hồ sơ TikTok (số nguyên, bỏ trống nếu không thấy).",
            JSONObject().put("followers", Claude.prop("integer", "Số Follower"))
                .put("following", Claude.prop("integer", "Số Đang Follow"))
                .put("likes", Claude.prop("integer", "Số lượt Thích")), listOf())
        return try {
            val resp = ai.create("Đọc số liệu kênh TikTok từ danh sách phần tử màn hình. 1,2K = 1200; 3,4M hoặc 3,4Tr = 3400000.",
                JSONArray().put(JSONObject().put("role", "user").put("content", robot.dump(nodes))),
                JSONArray().put(tool), JSONObject().put("type", "tool").put("name", "stats"), 200)
            val inp = Claude.toolUses(resp).firstOrNull()?.optJSONObject("input") ?: return null
            fun g(k: String): Long? = if (inp.has(k)) inp.optLong(k) else null
            Stats(g("followers"), g("following"), g("likes"), handle)
        } catch (e: Exception) {
            AppLog.i("AI đọc số liệu lỗi: ${e.message}")
            null
        }
    }

    /** "1,2K" -> 1200, "12.3M" -> 12300000, "1 234" -> 1234, "2,5 Tr" -> 2500000 */
    fun parseCount(raw: String): Long? {
        val s = raw.trim().replace(' ', ' ')
        val m = Regex("^([0-9]+(?:[.,][0-9]+)*)\\s*([KkNnMmBbTt]r?|Tr|tr)?$").find(s) ?: return null
        var num = m.groupValues[1]
        val unit = m.groupValues[2].lowercase()
        val mult = when (unit) {
            "k", "n" -> 1_000L
            "m", "tr", "t" -> 1_000_000L
            "b" -> 1_000_000_000L
            else -> 1L
        }
        return if (mult == 1L) {
            num.replace(".", "").replace(",", "").replace(" ", "").toLongOrNull()
        } else {
            num = num.replace(',', '.')
            if (num.count { it == '.' } > 1) num = num.replace(".", "")
            num.toDoubleOrNull()?.let { (it * mult).toLong() }
        }
    }
}

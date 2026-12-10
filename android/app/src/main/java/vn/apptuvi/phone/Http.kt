package vn.apptuvi.phone

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** Gọi HTTP đơn giản (không cần thư viện ngoài). */
object Http {
    class HttpError(val code: Int, val body: String) : IOException("HTTP $code: ${body.take(300)}")

    private fun open(url: String, readTimeoutMs: Int): HttpURLConnection {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 20_000
        c.readTimeout = readTimeoutMs
        return c
    }

    private fun readAll(c: HttpURLConnection): Pair<Int, String> {
        val code = c.responseCode
        val stream = if (code in 200..299) c.inputStream else (c.errorStream ?: c.inputStream)
        val body = stream?.use { it.readBytes().toString(Charsets.UTF_8) } ?: ""
        return code to body
    }

    fun postJson(url: String, body: JSONObject, headers: Map<String, String> = emptyMap(),
                 readTimeoutMs: Int = 60_000, allowError: Boolean = false): Pair<Int, String> {
        val c = open(url, readTimeoutMs)
        try {
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            headers.forEach { (k, v) -> c.setRequestProperty(k, v) }
            c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            val r = readAll(c)
            if (!allowError && r.first !in 200..299) throw HttpError(r.first, r.second)
            return r
        } finally {
            c.disconnect()
        }
    }

    /** Gửi form multipart có 1 file (ảnh chụp màn hình). */
    fun postMultipart(url: String, fields: Map<String, String>, fileField: String, fileName: String,
                      mime: String, data: ByteArray): Pair<Int, String> {
        val boundary = "----AppTuVi" + System.currentTimeMillis()
        val c = open(url, 60_000)
        try {
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            val out = ByteArrayOutputStream()
            fun w(s: String) = out.write(s.toByteArray(Charsets.UTF_8))
            for ((k, v) in fields) {
                w("--$boundary\r\nContent-Disposition: form-data; name=\"$k\"\r\n\r\n$v\r\n")
            }
            w("--$boundary\r\nContent-Disposition: form-data; name=\"$fileField\"; filename=\"$fileName\"\r\n")
            w("Content-Type: $mime\r\n\r\n")
            out.write(data)
            w("\r\n--$boundary--\r\n")
            c.setFixedLengthStreamingMode(out.size())
            c.outputStream.use { out.writeTo(it) }
            return readAll(c)
        } finally {
            c.disconnect()
        }
    }

    fun download(url: String, dest: File) {
        val c = open(url, 120_000)
        try {
            val code = c.responseCode
            if (code !in 200..299) throw HttpError(code, "")
            dest.outputStream().use { o -> c.inputStream.use { it.copyTo(o) } }
        } finally {
            c.disconnect()
        }
    }
}

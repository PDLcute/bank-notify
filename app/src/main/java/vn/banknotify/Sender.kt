package vn.banknotify

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/**
 * Gửi sự kiện lên máy tính. Nếu máy tính tắt / mất mạng thì lưu vào hàng đợi (file)
 * và gửi lại ở lần kế tiếp.
 */
object Sender {
    private val executor = Executors.newSingleThreadExecutor()
    private const val QUEUE_FILE = "queue.jsonl"
    private const val MAX_QUEUE = 500

    fun enqueue(ctx: Context, payload: JSONObject) {
        val app = ctx.applicationContext
        executor.execute {
            append(app, payload)
            flush(app)
        }
    }

    fun flushAsync(ctx: Context) {
        val app = ctx.applicationContext
        executor.execute { flush(app) }
    }

    /** Gửi thử, trả kết quả qua callback (chạy trên thread nền). */
    fun test(ctx: Context, payload: JSONObject, cb: (String) -> Unit) {
        val app = ctx.applicationContext
        executor.execute {
            cb(try { post(app, payload); "Gửi thử thành công ✔" } catch (e: Exception) { "Lỗi: ${e.message}" })
        }
    }

    private fun file(ctx: Context) = File(ctx.filesDir, QUEUE_FILE)

    private fun append(ctx: Context, payload: JSONObject) {
        val f = file(ctx)
        val lines = if (f.exists()) f.readLines().filter { it.isNotBlank() } else emptyList()
        f.writeText((lines + payload.toString()).takeLast(MAX_QUEUE).joinToString("\n") + "\n")
    }

    private fun flush(ctx: Context) {
        val f = file(ctx)
        if (!f.exists()) return
        val lines = f.readLines().filter { it.isNotBlank() }.toMutableList()
        var sent = 0
        while (lines.isNotEmpty()) {
            try {
                post(ctx, JSONObject(lines.first()))
            } catch (e: Exception) {
                Config.log(ctx, "⚠ Chưa gửi được (${lines.size} đang chờ): ${e.message}")
                break
            }
            lines.removeAt(0)
            sent++
        }
        f.writeText(if (lines.isEmpty()) "" else lines.joinToString("\n") + "\n")
        if (sent > 0) Config.log(ctx, "✔ Đã gửi $sent thông báo lên máy tính")
    }

    private fun post(ctx: Context, payload: JSONObject) {
        val base = Config.serverUrl(ctx).trimEnd('/')
        require(base.isNotEmpty()) { "chưa nhập địa chỉ máy tính" }
        val conn = URL("$base/api/notify").openConnection() as HttpURLConnection
        try {
            conn.requestMethod = "POST"
            conn.connectTimeout = 5000
            conn.readTimeout = 5000
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            conn.setRequestProperty("X-Token", Config.token(ctx))
            conn.setRequestProperty("ngrok-skip-browser-warning", "1") // bỏ trang cảnh báo của ngrok miễn phí
            conn.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            if (code !in 200..299) throw RuntimeException("HTTP $code" + if (code == 401) " (sai mã bí mật)" else "")
        } finally {
            conn.disconnect()
        }
    }
}

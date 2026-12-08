package vn.banknotify

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class BankNotificationListener : NotificationListenerService() {

    /** Chống gửi trùng: app ngân hàng hay cập nhật lại cùng 1 thông báo. */
    private val recent = ArrayDeque<Int>()

    override fun onListenerConnected() {
        Config.log(this, "Dịch vụ đọc thông báo đã kết nối")
        Sender.flushAsync(this)
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        if (sbn.packageName == packageName) return
        val captureAll = Config.captureAll(this)
        if (!captureAll && sbn.packageName !in Config.packages(this)) return
        if (sbn.notification.flags and Notification.FLAG_GROUP_SUMMARY != 0) return

        val ex = sbn.notification.extras
        val title = ex.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val text = (ex.getCharSequence(Notification.EXTRA_BIG_TEXT)
            ?: ex.getCharSequence(Notification.EXTRA_TEXT))?.toString().orEmpty()
        if (title.isBlank() && text.isBlank()) return

        val sig = (sbn.packageName + title + text).hashCode()
        synchronized(recent) {
            if (sig in recent) return
            recent.addLast(sig)
            if (recent.size > 100) recent.removeFirst()
        }

        val appName = try {
            packageManager.getApplicationLabel(packageManager.getApplicationInfo(sbn.packageName, 0)).toString()
        } catch (e: Exception) { sbn.packageName }

        val parsed = Parser.parse("$title\n$text")
        // Ở chế độ "bắt tất cả" chỉ ghi log để dò tên gói, không gửi thông báo không có số tiền
        if (captureAll && sbn.packageName !in Config.packages(this) && parsed.amount == null) {
            Config.log(this, "[dò] ${sbn.packageName} ($appName): ${title.take(40)}")
            return
        }

        val payload = JSONObject()
            .put("package", sbn.packageName)
            .put("app", appName)
            .put("title", title)
            .put("text", text)
            .put("amount", parsed.amount ?: JSONObject.NULL)
            .put("balance", parsed.balance ?: JSONObject.NULL)
            .put("description", parsed.description ?: JSONObject.NULL)
            .put("postedAt", sbn.postTime)
            .put("device", android.os.Build.MODEL)

        val time = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date(sbn.postTime))
        Config.log(this, "$time $appName: ${parsed.amount?.let { "%+,d".format(it) } ?: title.take(40)}")
        Sender.enqueue(this, payload)
    }
}

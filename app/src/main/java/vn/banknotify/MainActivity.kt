package vn.banknotify

import android.app.Activity
import android.content.ComponentName
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.widget.*
import org.json.JSONObject

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var logView: TextView
    private lateinit var url: EditText
    private lateinit var token: EditText
    private lateinit var pkgs: EditText
    private lateinit var all: CheckBox
    private lateinit var restrictHint: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val pad = (16 * resources.displayMetrics.density).toInt()
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }
        fun label(t: String) = TextView(this).apply { text = t; setPadding(0, pad / 2, 0, 0); textSize = 14f }
        fun button(t: String, onClick: () -> Unit) = Button(this).apply { text = t; setOnClickListener { onClick() } }

        status = TextView(this).apply { textSize = 16f; gravity = Gravity.CENTER; setPadding(0, 0, 0, pad / 2) }
        root.addView(status)
        root.addView(button("1. Cấp quyền đọc thông báo") {
            startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        })
        restrictHint = TextView(this).apply {
            textSize = 13f
            text = "Nếu bị báo \"Cài đặt bị hạn chế\" / không bật được: bấm nút dưới → ⋮ (góc trên phải) → " +
                "\"Cho phép cài đặt bị hạn chế\" → quay lại bấm nút 1."
        }
        root.addView(restrictHint)
        root.addView(button("Mở thông tin ứng dụng (gỡ hạn chế)") {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:$packageName")))
        })

        root.addView(label("2. Địa chỉ máy tính (hiện khi chạy server.py):"))
        url = EditText(this).apply {
            hint = "http://192.168.1.10:8787"
            inputType = InputType.TYPE_TEXT_VARIATION_URI
            setText(Config.serverUrl(this@MainActivity))
        }
        root.addView(url)

        root.addView(label("Mã bí mật (giống trên máy tính):"))
        token = EditText(this).apply { setText(Config.token(this@MainActivity)); setSingleLine() }
        root.addView(token)

        root.addView(label("Tên gói app ngân hàng (mỗi dòng 1 gói):"))
        pkgs = EditText(this).apply {
            setText(Config.packagesText(this@MainActivity))
            minLines = 4
            maxLines = 8
            gravity = Gravity.TOP
            textSize = 13f
        }
        root.addView(pkgs)

        all = CheckBox(this).apply {
            text = "Chế độ dò: ghi log tên gói của mọi app (để tìm app ngân hàng của bạn)"
            isChecked = Config.captureAll(this@MainActivity)
        }
        root.addView(all)

        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(button("Lưu") { save(); toast("Đã lưu") }, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(button("Gửi thử") { sendTest() }, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(button("Xoá log") { Config.clearLog(this); refresh() }, LinearLayout.LayoutParams(0, -2, 1f))
        root.addView(row)

        root.addView(label("Nhật ký gần đây:"))
        logView = TextView(this).apply { textSize = 12f; setTextIsSelectable(true) }
        root.addView(logView)

        setContentView(ScrollView(this).apply { addView(root) })
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    private fun save() = Config.save(this, url.text.toString(), token.text.toString(), pkgs.text.toString(), all.isChecked)

    private fun sendTest() {
        save()
        val p = JSONObject()
            .put("package", packageName).put("app", "Bank Notify (gửi thử)")
            .put("title", "Thử kết nối")
            .put("text", "TK 0123xxx|GD: +123,456VND|SD: 9,999,999VND|ND: Day la thong bao thu")
            .put("amount", 123456).put("balance", 9999999).put("description", "Day la thong bao thu")
            .put("postedAt", System.currentTimeMillis()).put("device", android.os.Build.MODEL)
            .put("test", true)
        Sender.test(this, p) { msg -> runOnUiThread { toast(msg); Config.log(this, msg); refresh() } }
    }

    private fun refresh() {
        val enabled = Settings.Secure.getString(contentResolver, "enabled_notification_listeners")
            ?.contains(ComponentName(this, BankNotificationListener::class.java).flattenToString()) == true
        restrictHint.visibility = if (enabled) android.view.View.GONE else android.view.View.VISIBLE
        status.text = if (enabled) "✅ Đang lắng nghe thông báo" else "❌ Chưa cấp quyền đọc thông báo"
        logView.text = Config.logLines(this).joinToString("\n").ifEmpty { "(trống)" }
    }

    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_LONG).show()
}

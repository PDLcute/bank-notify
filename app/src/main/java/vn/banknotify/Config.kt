package vn.banknotify

import android.content.Context
import org.json.JSONArray

/** Cấu hình + nhật ký gần đây, lưu trong SharedPreferences. */
object Config {
    private const val PREFS = "bank_notify"

    /** Tên gói app ngân hàng phổ biến ở VN. Có thể sửa trong app. Kiểm tra lại bằng chế độ "Bắt tất cả". */
    val DEFAULT_PACKAGES = listOf(
        "com.VCB",                          // Vietcombank
        "vn.com.techcombank.bb.app",        // Techcombank
        "com.mbmobile",                     // MB Bank
        "com.vietinbank.ipay",              // VietinBank
        "com.vnpay.bidv",                   // BIDV
        "mobile.acb.com.vn",                // ACB
        "com.tpb.mb.gprsandroid",           // TPBank
        "com.vnpay.vpbankonline",           // VPBank
        "com.mservice.momotransfer",        // MoMo
        "com.google.android.apps.messaging",// Tin nhắn Google (SMS biến động số dư)
        "com.samsung.android.messaging",    // Tin nhắn Samsung
    ).joinToString("\n")

    private fun p(ctx: Context) = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun serverUrl(ctx: Context): String = p(ctx).getString("url", "") ?: ""
    fun token(ctx: Context): String = p(ctx).getString("token", "") ?: ""
    fun packagesText(ctx: Context): String = p(ctx).getString("packages", DEFAULT_PACKAGES) ?: ""
    fun captureAll(ctx: Context): Boolean = p(ctx).getBoolean("capture_all", false)

    fun packages(ctx: Context): Set<String> =
        packagesText(ctx).lines().map { it.substringBefore("//").trim() }.filter { it.isNotEmpty() }.toSet()

    fun save(ctx: Context, url: String, token: String, packages: String, captureAll: Boolean) {
        p(ctx).edit()
            .putString("url", url.trim())
            .putString("token", token.trim())
            .putString("packages", packages)
            .putBoolean("capture_all", captureAll)
            .apply()
    }

    // ---- nhật ký hiển thị trên màn hình chính ----
    @Synchronized
    fun log(ctx: Context, line: String) {
        val arr = JSONArray(p(ctx).getString("log", "[]"))
        val out = JSONArray().put(line)
        for (i in 0 until minOf(arr.length(), 49)) out.put(arr.getString(i))
        p(ctx).edit().putString("log", out.toString()).apply()
    }

    fun logLines(ctx: Context): List<String> {
        val arr = JSONArray(p(ctx).getString("log", "[]"))
        return (0 until arr.length()).map { arr.getString(it) }
    }

    fun clearLog(ctx: Context) = p(ctx).edit().putString("log", "[]").apply()

}

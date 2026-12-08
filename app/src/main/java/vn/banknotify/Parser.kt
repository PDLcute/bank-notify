package vn.banknotify

/**
 * Tách số tiền giao dịch, số dư, nội dung từ thông báo biến động số dư.
 * Không ngân hàng nào giống ai nên chỉ là "cố gắng hết sức"; nội dung gốc luôn được gửi kèm.
 */
object Parser {
    data class Result(val amount: Long?, val balance: Long?, val description: String?)

    private const val NUM = """(\d{1,3}(?:[.,]\d{3})+|\d+)"""
    private const val NUM_SEP = """(\d{1,3}(?:[.,]\d{3})+)""" // bắt buộc có dấu phân cách, tránh nhầm số tài khoản
    private const val CUR = """(?:VND|VNĐ|đ|₫|dong)"""

    // "+500,000 VND", "GD: -1.200.000VND", "+ 2,000,000 đ"
    private val signed = Regex("""([+-])\s?$NUM\s?$CUR""", RegexOption.IGNORE_CASE)
    // "tăng 500,000 VND" / "giảm 200.000đ"
    private val word = Regex("""(tăng|tang|nhận|nhan|giảm|giam|trừ|tru)\s*:?\s*$NUM\s?$CUR""", RegexOption.IGNORE_CASE)
    private val balanceRe = Regex("""(?:SD|Số dư|So du|Số dư cuối|SDC|Balance)\s*(?:TK)?\s*[:：]?\s*$NUM_SEP""", RegexOption.IGNORE_CASE)
    private val descRe = Regex("""(?:ND|Nội dung|Noi dung|ND GD|Mô tả|Mo ta|Description)\s*[:：]\s*(.+)""", RegexOption.IGNORE_CASE)

    fun toLong(s: String): Long? = s.replace(".", "").replace(",", "").toLongOrNull()

    fun parse(text: String): Result {
        var amount: Long? = null
        signed.find(text)?.let { m ->
            amount = toLong(m.groupValues[2])?.let { if (m.groupValues[1] == "-") -it else it }
        }
        if (amount == null) word.find(text)?.let { m ->
            val neg = m.groupValues[1].lowercase().let { it.startsWith("gi") || it.startsWith("tr") }
            amount = toLong(m.groupValues[2])?.let { if (neg) -it else it }
        }
        val balance = balanceRe.find(text)?.let { toLong(it.groupValues[1]) }
        val desc = descRe.find(text)?.groupValues?.get(1)?.trim()?.trimEnd('|', '.')?.take(300)
        return Result(amount, balance, desc)
    }
}

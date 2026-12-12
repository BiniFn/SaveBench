package com.garlictransfer.android.session

import android.content.Context
import java.math.BigInteger

/**
 * PSN Account IDs as people paste them: decimal (as the PS5 shows it), or the
 * 16 hexadecimal characters the desktop app lists, with or without "0x".
 * The last one typed for each PS5 is kept so the next browse is one tap.
 */
object AccountIds {
    private val MAX = BigInteger("18446744073709551615")
    private const val PREFERENCES = "console_accounts"

    /** Decimal string for the power request, or null when the value is not an Account ID. */
    fun decimal(value: String): String? {
        val text = value.trim().filterNot { it.isWhitespace() || it == '-' }
        if (text.isEmpty()) return null
        val number = when {
            text.startsWith("0x", ignoreCase = true) -> text.drop(2).takeIf { it.matches(Regex("[0-9a-fA-F]{1,16}")) }?.let { BigInteger(it, 16) }
            text.length == 16 && text.matches(Regex("[0-9a-fA-F]{16}")) -> BigInteger(text, 16)
            text.matches(Regex("[0-9]{1,20}")) -> BigInteger(text)
            else -> null
        } ?: return null
        if (number.signum() <= 0 || number > MAX) return null
        return number.toString()
    }

    fun remembered(context: Context, hostId: String): String =
        context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE).getString(hostId.uppercase(), "").orEmpty()

    fun remember(context: Context, hostId: String, value: String) {
        if (decimal(value) == null) return
        context.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE).edit().putString(hostId.uppercase(), value).apply()
    }
}

package com.garlictransfer.android.session

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AccountIdsTest {
    @Test
    fun decimalIdsStayAsTheyAre() {
        assertEquals("1234567890123456789", AccountIds.decimal(" 1234567890123456789 "))
        assertEquals("18446744073709551615", AccountIds.decimal("18446744073709551615"))
    }

    @Test
    fun hexIdsFromTheDesktopAppBecomeDecimal() {
        assertEquals("11651590505119483672", AccountIds.decimal("a1b2c3d4e5f60718"))
        assertEquals("11651590505119483672", AccountIds.decimal("A1B2-C3D4-E5F6-0718"))
        assertEquals("255", AccountIds.decimal("0xff"))
    }

    @Test
    fun anythingElseIsRefused() {
        assertNull(AccountIds.decimal(""))
        assertNull(AccountIds.decimal("0"))
        assertNull(AccountIds.decimal("18446744073709551616"))
        assertNull(AccountIds.decimal("12ab"))
        assertNull(AccountIds.decimal("0x"))
        assertNull(AccountIds.decimal("g1b2c3d4e5f60718"))
    }
}

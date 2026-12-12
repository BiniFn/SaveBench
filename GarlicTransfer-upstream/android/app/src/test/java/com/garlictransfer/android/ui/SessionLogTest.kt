package com.garlictransfer.android.ui

import com.garlictransfer.android.ui.screens.LogLine
import com.garlictransfer.android.ui.screens.failureDetails
import com.garlictransfer.android.ui.screens.visibleLog
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.SocketException

class SessionLogTest {
    private val log = listOf(
        LogLine("Approving Data Transfer"),
        LogLine("[channel] connecting to 192.168.1.20:1004", detail = true),
        LogLine("Error: Connection reset"),
    )

    @Test
    fun technicalLinesOnlyWhenTicked() {
        assertEquals(listOf("Approving Data Transfer", "Error: Connection reset"), visibleLog(log, showDetails = false))
        assertEquals(log.map { it.text }, visibleLog(log, showDetails = true))
    }

    @Test
    fun failureDetailsNameTheExceptionAndItsCause() {
        val failure = IllegalStateException("The PS5 closed the channel", SocketException("Connection reset"))
        val lines = failureDetails(failure)
        assertEquals("[error] java.lang.IllegalStateException: The PS5 closed the channel", lines[0])
        assertEquals("[error] caused by java.net.SocketException: Connection reset", lines[1])
        assertTrue(lines.drop(2).all { it.startsWith("[error]   at ") })
    }
}

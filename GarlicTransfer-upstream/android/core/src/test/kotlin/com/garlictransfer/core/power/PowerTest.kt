package com.garlictransfer.core.power

import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.Assertions.assertEquals

class PowerTest {
    private fun read32(body: ByteArray, offset: Int): Int =
        ByteBuffer.wrap(body, offset, 4).order(ByteOrder.LITTLE_ENDIAN).int

    @Test
    fun productCodeFollowsTheFirmware() {
        // Same rule as the PC (dt_backend) and iOS (DownloadWire): 0x284 from 14.22 on.
        assertEquals(0x282, read32(Power.buildPowerRequestBody(0x13600007, 2), 48))
        assertEquals(0x282, read32(Power.buildPowerRequestBody(0x14200007, 3), 48))
        assertEquals(0x284, read32(Power.buildPowerRequestBody(0x14220000, 3), 48))
        assertEquals(0x284, read32(Power.buildPowerRequestBody(0x14400005, 3), 48))
        assertEquals(0x284, read32(Power.buildPowerRequestBody(0x15000000, 3), 48))
    }

    @Test
    fun firmwareAndHardwareAreWritten() {
        val body = Power.buildPowerRequestBody(0x14400005, 3, "C0151B1C2EAE")
        assertEquals(0x14400005, read32(body, 76))
        assertEquals(0x14400005, read32(body, 84))
        assertEquals(3, read32(body, 44))
    }
}

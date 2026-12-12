package com.garlictransfer.core.channel

import com.garlictransfer.core.DtException
import com.garlictransfer.core.crypto.BODY_CHUNK_SIZE
import com.garlictransfer.core.crypto.CommandHeader
import com.garlictransfer.core.crypto.RecordLayer
import com.garlictransfer.core.crypto.SessionKeys
import com.garlictransfer.core.oracle.KeyDeriver
import com.garlictransfer.core.util.recvExact
import java.io.ByteArrayOutputStream
import java.net.ConnectException
import java.net.InetSocketAddress
import java.net.Socket
import java.security.SecureRandom

data class CommandResult(val result: Long, val body: ByteArray) {
    override fun equals(other: Any?): Boolean =
        other is CommandResult && result == other.result && body.contentEquals(other.body)

    override fun hashCode(): Int = result.hashCode()
}

/** Where a channel failed while opening, so the app can say it and try again when it is safe. */
enum class ChannelStep { Connect, Hello, Keys, Confirm }

/** A channel that failed while opening, with the [step] it reached. */
class ChannelException(val step: ChannelStep, message: String, cause: Throwable) : DtException(message, cause)

/**
 * Client side of one encrypted Data Transfer channel (AE handshake, then
 * 16-byte command headers + record-chunked bodies).
 */
class DtChannel(
    val host: String,
    val port: Int,
    private val deriver: KeyDeriver,
    val version: Int = 0x130,
    private val connectTimeoutMs: Int = 10_000,
    private val ioTimeoutMs: Int = 310_000,
    /** Technical lines (English) for the session log's details. */
    private val trace: (String) -> Unit = {},
) : AutoCloseable {

    private val random = SecureRandom()
    private var socket: Socket? = null
    private var layer: RecordLayer? = null
    private var keys: SessionKeys? = null
    private var sendSequence = 0L
    private var recvSequence = 0L
    private var sub = 1

    val isConnected: Boolean
        get() = socket?.let { it.isConnected && !it.isClosed } == true

    /** Performs the TCP connect, 64-byte AE exchange, key derivation, and the empty seq-0 completion record. */
    @Synchronized
    fun connect() {
        if (isConnected) return
        val target = "$host:$port"
        val newSocket = Socket()
        var step = ChannelStep.Connect
        val started = System.currentTimeMillis()
        try {
            trace("[channel] connecting to $target")
            newSocket.connect(InetSocketAddress(host, port), connectTimeoutMs)
            newSocket.soTimeout = ioTimeoutMs
            trace("[channel] connected to $target in ${System.currentTimeMillis() - started} ms")
            step = ChannelStep.Hello
            val clientValue = ByteArray(16).also { random.nextBytes(it) }
            val output = newSocket.getOutputStream()
            output.write(clientValue + ByteArray(48))
            output.flush()
            val helloStarted = System.currentTimeMillis()
            val serverValue = recvExact(newSocket.getInputStream(), 64).copyOf(16)
            trace("[channel] PS5 hello received in ${System.currentTimeMillis() - helloStarted} ms")
            step = ChannelStep.Keys
            val keysStarted = System.currentTimeMillis()
            trace("[channel] deriving the channel keys (${deriver.javaClass.simpleName})")
            val derived = deriver.derive(clientValue, serverValue)
            trace("[channel] keys derived in ${(System.currentTimeMillis() - keysStarted) / 1000.0} s")
            step = ChannelStep.Confirm
            val newLayer = RecordLayer(newSocket.getInputStream(), output)
            newLayer.send(derived.sendKey, derived.sendNoncePrefix, 0, ByteArray(0))
            trace("[channel] keys confirmed to the PS5; channel open")
            socket = newSocket
            keys = derived
            layer = newLayer
            sendSequence = 1
            recvSequence = 0
            sub = 1
        } catch (failure: Exception) {
            runCatching { newSocket.close() }
            trace("[channel] failed at step ${step.name.lowercase()} on $target after ${System.currentTimeMillis() - started} ms: ${failure.javaClass.name}: ${failure.message}")
            // Key derivation errors already say what to do; network errors get the step.
            if (step == ChannelStep.Keys || failure is ChannelException) throw failure
            val reason = failure.message?.takeIf { it.isNotBlank() } ?: failure.javaClass.simpleName
            val message = when (step) {
                ChannelStep.Connect ->
                    if (failure is ConnectException) "The PS5 refused the Data Transfer channel on $target ($reason)."
                    else "Could not reach the PS5 Data Transfer channel on $target ($reason)."
                ChannelStep.Hello ->
                    "The PS5 closed the Data Transfer channel on $target before its hello ($reason)."
                else ->
                    "The PS5 closed the Data Transfer channel on $target when the keys were sent ($reason). " +
                        "It may have stopped waiting for them, or did not accept them."
            }
            throw ChannelException(step, message, failure)
        }
    }

    companion object {
        /** True when the failure happened before any key was asked for: trying again costs nothing. */
        fun beforeKeys(failure: Throwable): Boolean =
            failure is ChannelException && (failure.step == ChannelStep.Connect || failure.step == ChannelStep.Hello)

        /** The PS5 is not listening (yet) on the port. */
        fun refused(failure: Throwable): Boolean =
            failure is ChannelException && failure.step == ChannelStep.Connect && failure.cause is ConnectException
    }

    /** Sends a command header + record-chunked body; returns the sub id to match responses against. */
    @Synchronized
    fun request(cmd: Int, body: ByteArray = ByteArray(0)): Int {
        val activeLayer = layer ?: throw DtException("channel is not connected")
        val activeKeys = keys ?: throw DtException("channel is not connected")
        val usedSub = sub
        sub = (sub + 1) and 0xFF
        activeLayer.send(
            activeKeys.sendKey,
            activeKeys.sendNoncePrefix,
            sendSequence,
            CommandHeader(cmd, usedSub, version, 0, body.size.toLong()).pack(),
        )
        sendSequence++
        var offset = 0
        while (offset < body.size) {
            val end = minOf(offset + BODY_CHUNK_SIZE, body.size)
            activeLayer.send(activeKeys.sendKey, activeKeys.sendNoncePrefix, sendSequence, body.copyOfRange(offset, end))
            sendSequence++
            offset = end
        }
        return usedSub
    }

    /** Reads one command response (header record + body records) for [cmd]/[sub]. */
    @Synchronized
    fun response(cmd: Int, sub: Int): CommandResult {
        val headerBytes = recvRecord()
        if (headerBytes.size != CommandHeader.SIZE) {
            throw DtException("unexpected response record: ${headerBytes.size} bytes")
        }
        val header = CommandHeader.parse(headerBytes)
        if (header.cmd != cmd || header.sub != sub) {
            throw DtException(
                "response mismatch: 0x${header.cmd.toString(16)}/${header.sub} != 0x${cmd.toString(16)}/$sub",
            )
        }
        val body = ByteArrayOutputStream()
        while (body.size().toLong() < header.bodySize) {
            val chunk = recvRecord()
            if (chunk.size.toLong() > header.bodySize - body.size()) {
                throw DtException("body exceeds declared size: ${body.size() + chunk.size} > ${header.bodySize}")
            }
            body.write(chunk)
        }
        return CommandResult(header.result, body.toByteArray())
    }

    /** Next record from the console in receive order; used by the GFP5 entry stream in Downloads. */
    @Synchronized
    internal fun recvRecord(): ByteArray {
        val activeLayer = layer ?: throw DtException("channel is not connected")
        val activeKeys = keys ?: throw DtException("channel is not connected")
        val data = activeLayer.recv(activeKeys.recvKey, activeKeys.recvNoncePrefix, recvSequence)
        recvSequence++
        return data
    }

    @Synchronized
    override fun close() {
        val current = socket
        socket = null
        layer = null
        keys = null
        if (current != null) runCatching { current.close() }
    }
}

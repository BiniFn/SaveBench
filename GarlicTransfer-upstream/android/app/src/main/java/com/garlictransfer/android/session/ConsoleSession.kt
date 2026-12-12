package com.garlictransfer.android.session

import com.garlictransfer.android.settings.AppSettings
import com.garlictransfer.core.ConsoleUser
import com.garlictransfer.core.DiscoveredConsole
import com.garlictransfer.core.DtException
import com.garlictransfer.core.EntryKind
import com.garlictransfer.core.SaveEntry
import com.garlictransfer.core.TransferEvent
import com.garlictransfer.core.TransferListener
import com.garlictransfer.core.channel.Downloads
import com.garlictransfer.core.channel.ChannelException
import com.garlictransfer.core.channel.DtChannel
import com.garlictransfer.core.ddp.Ddp
import com.garlictransfer.core.metadata.Metadata
import com.garlictransfer.core.metadata.SqlDbFactory
import com.garlictransfer.core.oracle.HtosDeriver
import com.garlictransfer.core.oracle.KeyDeriver
import com.garlictransfer.core.oracle.LocalPskDeriver
import com.garlictransfer.core.oracle.OracleDeriver
import com.garlictransfer.core.power.Power
import com.garlictransfer.core.power.powerResultHint
import com.garlictransfer.core.util.hexToBytes
import java.io.EOFException
import java.io.File
import java.net.Inet6Address
import java.net.InetAddress
import java.net.SocketException
import java.net.SocketTimeoutException

enum class IdentityChoice { AccountId, PairingPrefix, MetadataOwner }

/**
 * Port of poc/dt_backend.py's download flow: launch + 0x91 approval on the command
 * channel, metadata + entry downloads on the data channel, 0x94 to finish. All methods
 * block; call them from Dispatchers.IO. Events stream to [listener].
 */
class ConsoleSession(
    private val console: DiscoveredConsole,
    private val settings: AppSettings,
    private val profileDir: File,
    private val dbFactory: SqlDbFactory,
    private val listener: TransferListener,
) {
    var firmwareVersion: Int = 0
        private set
    var hostId: String = console.hostId
        private set

    private var command: DtChannel? = null
    private var data: DtChannel? = null
    private var entries: List<SaveEntry> = emptyList()
    private var users: List<ConsoleUser> = emptyList()

    val isOpen: Boolean
        get() = command?.isConnected == true || data?.isConnected == true

    private fun emit(event: TransferEvent) = listener.onEvent(event)

    private fun log(message: String) = emit(TransferEvent.Log(message))

    /** Technical line (English), shown when the session log's details are on. */
    private fun detail(message: String) = emit(TransferEvent.Log(message, detail = true))

    fun browse(choice: IdentityChoice, accountId: String, prefixFile: File?) {
        close()
        emit(TransferEvent.Status("launch", "Waking ${console.name} for Data Transfer"))
        detail(
            "[settings] keys: " +
                (if (settings.useRemoteOracle) "GarlicSaves (${settings.serverUrl}, key ${if (settings.workerKey.isBlank()) "missing" else "set"})"
                else "local oracle ${settings.oracleHost}:${settings.oraclePort}") +
                "; hardware ID setting ${settings.hardware}; prefer IPv6 ${settings.preferIpv6}",
        )
        detail("[ddp] discovery and LAUNCH4 to ${console.host}:${Ddp.DEFAULT_PORT}")
        val response = Ddp.launchConsole(console.host)
        val replies = response.split("HTTP/1.1 ").filter { it.isNotBlank() }
        detail("[ddp] discovery: ${replies.firstOrNull()?.lineSequence()?.firstOrNull()?.trim().orEmpty()}; " +
            listOf("host-type", "system-version", "host-request-port")
                .joinToString(", ") { "$it=${Ddp.field(replies.firstOrNull().orEmpty(), it) ?: "-"}" })
        detail(
            if (replies.size > 1) "[ddp] LAUNCH4 answered: ${replies[1].lineSequence().firstOrNull()?.trim().orEmpty()}"
            else "[ddp] LAUNCH4 got no answer; using the Data Transfer listener already open",
        )
        val (protocol, firmware) = Ddp.discoveryVersions(response)
        firmwareVersion = firmware
        hostId = Ddp.field(response, "host-id") ?: console.hostId
        val host = channelHost(response)
        // The PC app (poc/dt_backend.py) always opens the command channel on
        // 1004 and the data channel on 1005, whatever host-request-port says.
        val advertised = Ddp.field(response, "host-request-port")
        if (advertised != null && advertised != COMMAND_PORT.toString()) {
            detail("[ddp] the PS5 advertised host-request-port $advertised; using $COMMAND_PORT like the PC app")
        }
        log("Encrypted channel: $host")
        log("Protocol version: 0x${protocol.toString(16)}; body firmware: 0x${firmware.toString(16)}")

        val prefix = resolvePrefix(choice, accountId, prefixFile)
        if (prefix == null && !hostId.equals(Power.LEGACY_BODY_HOST_ID, ignoreCase = true)) {
            throw DtException(
                "This console needs its owner's PSN account ID for the first browse: the legacy " +
                    "captured identity belongs to ${Power.LEGACY_BODY_HOST_ID}, not to $hostId. " +
                    "Enter the decimal account ID or pair this PS5 once.",
            )
        }
        val hardware = Power.hardwareId(hostId, settings.hardware)
        log("Power request hardware ID: $hardware")
        val body = Power.buildPowerRequestBody(firmware, hardware, hostId, prefix)

        emit(TransferEvent.Status("power", "Approving Data Transfer"))
        try {
            val commandChannel = openCommandChannel(host, protocol)
            command = commandChannel
            detail("[cmd] sending the power request (0x91, ${body.size} bytes)")
            val sub = commandChannel.request(0x91, body)
            var result = try {
                commandChannel.response(0x91, sub).result
            } catch (failure: java.io.IOException) {
                throw DtException(
                    "The PS5 ended the Data Transfer channel during the power request " +
                        "(${failure.message ?: failure.javaClass.simpleName}). Check that the PS5 user and its " +
                        "Account ID are right, then try again.",
                    failure,
                )
            }
            detail("[cmd] power request result: 0x${result.toString(16)}")
            if (result == 33L) {
                emit(TransferEvent.PowerRequired("Briefly press the console power button until it beeps"))
                emit(TransferEvent.Status("power", "Waiting for the console power button"))
                result = try {
                    commandChannel.response(0x91, sub).result
                } catch (timeout: SocketTimeoutException) {
                    throw DtException(
                        "The PS5 did not answer after the power button request. Press the power button " +
                            "briefly once (one beep), keep the phone on the same Wi-Fi, then browse again.",
                    )
                }
            }
            if (result != 0L) throw DtException(powerResultHint(result, hostId))

            emit(TransferEvent.Status("metadata", "Downloading save metadata"))
            val dataChannel = openDataChannel(host, protocol)
            data = dataChannel
            Downloads.downloadMetadata(dataChannel, profileDir) { status -> log(status) }
            refreshInventory()
            emit(TransferEvent.Ready("Select saves to download on the open Data Transfer session"))
        } catch (failure: Exception) {
            close()
            throw failure
        }
    }

    fun downloadEntries(entryIds: List<Long>) {
        val channel = data ?: throw DtException("the Data Transfer session is not open")
        if (entryIds.isEmpty()) throw DtException("select at least one save entry to download")
        entryIds.forEachIndexed { index, id ->
            val entry = entries.firstOrNull { it.id == id }
            emit(TransferEvent.Status("download", "Downloading ${entry?.title ?: id} (${index + 1}/${entryIds.size})"))
            Downloads.downloadEntry(channel, id, profileDir, packageOnly = entry?.kind == EntryKind.APP)
            log("Saved entry $id")
        }
        emit(TransferEvent.Downloaded(entryIds))
        refreshInventory()
        emit(TransferEvent.Ready("Select more saves or finish the session"))
    }

    fun finishAndReboot() {
        val commandChannel = command
        try {
            if (commandChannel?.isConnected == true) {
                log("Sending DisconnectPS5; the console will reboot")
                val sub = commandChannel.request(0x94, ByteArray(8))
                val result = try {
                    commandChannel.response(0x94, sub).result
                } catch (eof: EOFException) {
                    0L
                } catch (reset: SocketException) {
                    0L
                }
                if (result != 0L) throw DtException("DisconnectPS5 failed with result 0x${result.toString(16)}")
            }
            emit(TransferEvent.Done("Disconnect sent. The console is rebooting."))
        } finally {
            close()
        }
    }

    fun close() {
        runCatching { data?.close() }
        runCatching { command?.close() }
        data = null
        command = null
    }

    private fun refreshInventory() {
        val downloaded = Downloads.indexDownloadedManifests(profileDir)
        val db = dbFactory.open(File(profileDir, "metadata.db"))
        try {
            val (foundEntries, foundUsers) = Metadata.readInventory(db, downloaded)
            entries = foundEntries
            users = foundUsers
        } finally {
            runCatching { db.close() }
        }
        emit(TransferEvent.Entries(entries, users))
    }

    /**
     * Command channel on 1004. A refusal or a reset before any key was asked
     * for (the listener was still starting after LAUNCH4) is tried twice more.
     */
    private fun openCommandChannel(host: String, protocol: Int): DtChannel {
        var attempt = 1
        while (true) {
            val channel = channel(host, COMMAND_PORT, protocol)
            try {
                channel.connect()
                return channel
            } catch (failure: ChannelException) {
                if (!DtChannel.beforeKeys(failure) || attempt >= 3) throw failure
                detail("[cmd] ${failure.message} Trying again in 2 s ($attempt/2)")
                Thread.sleep(2000)
                attempt++
            }
        }
    }

    /**
     * Data channel on 1005, like poc/dt_backend.py open_data_channel: the port
     * can still be closed while the PS5 shows "Preparing", and a PS5 can take
     * the command channel over IPv6 but the data channel only over IPv4.
     */
    private fun openDataChannel(host: String, protocol: Int): DtChannel {
        val candidates = if (host == console.host) listOf(host) else listOf(host, console.host)
        val deadline = System.currentTimeMillis() + DATA_PORT_WAIT_MS
        while (true) {
            var lastFailure: ChannelException? = null
            for (candidate in candidates) {
                val channel = channel(candidate, DATA_PORT, protocol)
                try {
                    channel.connect()
                    if (candidate != host) log("Data channel refused over IPv6; using IPv4.")
                    return channel
                } catch (failure: ChannelException) {
                    if (!DtChannel.beforeKeys(failure)) throw failure
                    lastFailure = failure
                }
            }
            if (System.currentTimeMillis() >= deadline) throw lastFailure!!
            log("Data port not open yet; retrying.")
            detail("[data] ${lastFailure?.message}")
            Thread.sleep(2000)
        }
    }

    private fun channel(host: String, port: Int, protocol: Int) =
        DtChannel(host, port, deriver(host), version = protocol, trace = ::detail)

    private fun resolvePrefix(choice: IdentityChoice, accountId: String, prefixFile: File?): ByteArray? =
        when (choice) {
            IdentityChoice.AccountId -> {
                val trimmed = accountId.trim()
                require(trimmed.matches(Regex("[0-9]+"))) { "account ID must be a decimal string" }
                log("Power request identity: PSN account ID")
                Power.accountHashPrefix(trimmed)
            }
            IdentityChoice.PairingPrefix -> {
                val file = prefixFile ?: throw DtException("no pairing prefix is saved for this console")
                log("Power request identity: paired console")
                Power.loadPrefixFile(file)
            }
            IdentityChoice.MetadataOwner -> {
                log("Power request identity: prior metadata")
                val db = dbFactory.open(File(profileDir, "metadata.db"))
                try {
                    Power.prefixFromMetadata(db)
                        ?: throw DtException("metadata.db has no single online owner to identify with")
                } finally {
                    runCatching { db.close() }
                }
            }
        }

    private fun channelHost(response: String): String {
        if (':' in console.host) return console.host
        if (settings.preferIpv6) {
            val hex = Ddp.field(response, "host-address")
            if (hex != null && hex.length == 32) {
                runCatching {
                    val address = InetAddress.getByAddress(hex.hexToBytes())
                    if (address is Inet6Address) return address.hostAddress
                }
            }
        }
        return console.host
    }

    private fun deriver(host: String): KeyDeriver = when {
        ':' in host -> LocalPskDeriver()
        settings.useRemoteOracle ->
            HtosDeriver(settings.serverUrl, settings.workerKey, onLog = { log(it) }, onDetail = ::detail)
        else -> OracleDeriver(settings.oracleHost, settings.oraclePort, trace = ::detail)
    }

    private companion object {
        const val COMMAND_PORT = 1004
        const val DATA_PORT = 1005
        const val DATA_PORT_WAIT_MS = 120_000L
    }
}

package com.garlictransfer.core.oracle

import com.garlictransfer.core.DtException
import com.garlictransfer.core.crypto.SessionKeys
import com.garlictransfer.core.crypto.deriveKeys
import com.garlictransfer.core.util.hexToBytes
import com.garlictransfer.core.util.recvExact
import com.garlictransfer.core.util.toHex
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Socket
import java.net.URL
import java.util.UUID

/** Derives session keys from the 16-byte client/server handshake values. */
fun interface KeyDeriver {
    fun derive(clientValue: ByteArray, serverValue: ByteArray): SessionKeys
}

/** Local PSK KDF for IPv6 channels and loopback emulation; no oracle needed. */
class LocalPskDeriver : KeyDeriver {
    override fun derive(clientValue: ByteArray, serverValue: ByteArray): SessionKeys = deriveKeys(clientValue, serverValue)
}

/** Kernel PPR oracle on a jailbroken console: 32 bytes in, 40 bytes out over TCP. */
class OracleDeriver(
    val host: String,
    val port: Int = 9022,
    val connectTimeoutMs: Int = 5000,
    val readTimeoutMs: Int = 30000,
    /** Technical lines (English) for the session log's details. */
    val trace: (String) -> Unit = {},
) : KeyDeriver {
    override fun derive(clientValue: ByteArray, serverValue: ByteArray): SessionKeys {
        val socket = Socket()
        val started = System.currentTimeMillis()
        try {
            trace("[oracle] local key oracle $host:$port (GarlicWorker)")
            try {
                socket.connect(InetSocketAddress(host, port), connectTimeoutMs)
            } catch (failure: java.io.IOException) {
                throw DtException(
                    "Could not reach the local key oracle at $host:$port (GarlicWorker on a jailbroken PS5): " +
                        "${failure.message}. Without a jailbroken PS5, turn on Use remote oracle in Settings " +
                        "to get the keys from GarlicSaves.",
                    failure,
                )
            }
            socket.soTimeout = readTimeoutMs
            val output = socket.getOutputStream()
            output.write(clientValue + serverValue)
            output.flush()
            val response = try {
                recvExact(socket.getInputStream(), 40)
            } catch (failure: java.io.EOFException) {
                val got = Regex("after (\\d+)/40").find(failure.message.orEmpty())?.groupValues?.get(1) ?: "0"
                throw DtException(
                    "The key oracle closed the connection without keys ($got/40 bytes). Check that GarlicWorker " +
                        "runs on your jailbroken PS5 at $host, or turn on Use remote oracle in Settings.",
                    failure,
                )
            } catch (failure: java.io.IOException) {
                // A reset or a timeout while waiting: the oracle never sent the keys.
                throw DtException(
                    "The key oracle at $host:$port stopped without keys (${failure.message ?: failure.javaClass.simpleName}). " +
                        "Check that GarlicWorker runs on your jailbroken PS5, or turn on Use remote oracle in Settings.",
                    failure,
                )
            }
            trace("[oracle] local keys received in ${System.currentTimeMillis() - started} ms")
            return SessionKeys(
                response.copyOfRange(0, 16),
                response.copyOfRange(16, 32),
                response.copyOfRange(32, 36),
                response.copyOfRange(36, 40),
            )
        } finally {
            runCatching { socket.close() }
        }
    }
}

/** Minimal synchronous HTTP surface so the HTOS client is testable and platform-neutral. */
interface HttpTransport {
    /** POST multipart form fields; returns the response body. Throws on HTTP errors. */
    fun postMultipart(url: String, headers: Map<String, String>, fields: Map<String, String>): String

    /** GET; returns the response body. Throws on HTTP errors. */
    fun get(url: String, headers: Map<String, String>): String
}

/** HttpURLConnection-based transport (works on the JVM and on Android). */
class HttpUrlConnectionTransport(val timeoutMs: Int = 30000) : HttpTransport {
    override fun postMultipart(url: String, headers: Map<String, String>, fields: Map<String, String>): String {
        val boundary = "----GarlicTransferBoundary" + UUID.randomUUID().toString().replace("-", "")
        val body = buildString {
            for ((name, value) in fields) {
                append("--").append(boundary).append("\r\n")
                append("Content-Disposition: form-data; name=\"").append(name).append("\"\r\n\r\n")
                append(value).append("\r\n")
            }
            append("--").append(boundary).append("--\r\n")
        }.toByteArray(Charsets.UTF_8)
        val connection = URL(url).openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = timeoutMs
            connection.readTimeout = timeoutMs
            connection.requestMethod = "POST"
            connection.doOutput = true
            for ((name, value) in headers) connection.setRequestProperty(name, value)
            connection.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            connection.outputStream.use { it.write(body) }
            return readResponse(connection, "POST", url)
        } finally {
            connection.disconnect()
        }
    }

    override fun get(url: String, headers: Map<String, String>): String {
        val connection = URL(url).openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = timeoutMs
            connection.readTimeout = timeoutMs
            connection.requestMethod = "GET"
            for ((name, value) in headers) connection.setRequestProperty(name, value)
            return readResponse(connection, "GET", url)
        } finally {
            connection.disconnect()
        }
    }

    private fun readResponse(connection: HttpURLConnection, method: String, url: String): String {
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val text = stream?.readBytes()?.toString(Charsets.UTF_8) ?: ""
        if (code !in 200..299) throw DtException("HTOS $method $url failed with HTTP $code: ${text.take(200)}")
        return text
    }
}

/**
 * HTOS volunteer worker oracle (GarlicSaves), the same exchange as the PC
 * relay (electron/remote_oracle.cjs) and the iOS port. Submits one ppr_derive
 * job per derivation: POST {serverUrl}/api/v1/jobs (X-Worker-Key header,
 * fields operation/client_value/server_value), polls GET /api/v1/jobs/{id}
 * with the job token (X-Job-Token) until done/failed, then reads
 * GET /api/v1/jobs/{id}/result: JSON {key1, key2, nonce1, nonce2} (hex).
 * The queue position and the worker messages go to [onLog]; gateway errors,
 * rate limits and short network cuts are tried again.
 */
class HtosDeriver(
    val serverUrl: String,
    val workerKey: String,
    val transport: HttpTransport = HttpUrlConnectionTransport(),
    val pollIntervalMs: Long = 1000,
    val deadlineMs: Long = 600000,
    val onLog: (String) -> Unit = {},
    val sleeper: (Long) -> Unit = { Thread.sleep(it) },
    /** Technical lines (English) for the session log's details. */
    val onDetail: (String) -> Unit = {},
) : KeyDeriver {
    override fun derive(clientValue: ByteArray, serverValue: ByteArray): SessionKeys {
        require(clientValue.size == 16 && serverValue.size == 16) { "client/server values are 16 bytes" }
        // Without a key GarlicSaves answers "HTTP 401: Missing X-Worker-Key header":
        // say what to do before the request instead.
        if (workerKey.isBlank()) throw DtException(MISSING_KEY)
        val base = serverUrl.trimEnd('/')
        val keyHeader = mapOf("X-Worker-Key" to workerKey)
        onLog("Getting the transfer keys from GarlicSaves")
        val submit = parseObject(
            try {
                withRetries("job submission", attempts = 3, statuses = GATEWAY_STATUS, retryIo = ::neverSent) {
                    transport.postMultipart(
                        "$base/api/v1/jobs",
                        keyHeader,
                        linkedMapOf(
                            "operation" to "ppr_derive",
                            "client_value" to clientValue.toHex(),
                            "server_value" to serverValue.toHex(),
                        ),
                    )
                }
            } catch (failure: Exception) {
                if (httpStatus(failure) in setOf(401, 403)) throw DtException(REFUSED_KEY, failure)
                throw failure
            },
        )
        raiseOnError(submit)
        val jobId = submit["job_id"]?.jsonPrimitive?.contentOrNull
            ?: throw DtException("HTOS did not return a job ID")
        val token = submit["job_token"]?.jsonPrimitive?.contentOrNull.orEmpty()
        val headers = if (token.isEmpty()) keyHeader else keyHeader + ("X-Job-Token" to token)
        onLog("[oracle] submitted PPR job")
        onDetail("[oracle] GarlicSaves job $jobId at $base (job token ${if (token.isEmpty()) "missing" else "received"})")
        var lastStatus = ""

        var completed = false
        var logCount = 0
        var queuePosition = 0L
        val deadline = System.currentTimeMillis() + deadlineMs
        while (System.currentTimeMillis() < deadline) {
            val job = parseObject(
                withRetries("job status", attempts = 5, statuses = TRANSIENT_STATUS, retryIo = { true }) {
                    transport.get("$base/api/v1/jobs/$jobId", headers)
                },
            )
            raiseOnError(job)
            val logs = (job["logs"] as? JsonArray)
                ?.mapNotNull { (it as? JsonObject)?.get("msg")?.jsonPrimitive?.contentOrNull }
                ?: emptyList()
            logs.drop(logCount).forEach { onLog("[worker] $it") }
            logCount = maxOf(logCount, logs.size)
            val status = job["status"]?.jsonPrimitive?.contentOrNull
            if (status != null && status != lastStatus) {
                onDetail("[oracle] job status: $status")
                lastStatus = status
            }
            val position = job["queue_position"]?.jsonPrimitive?.contentOrNull?.toLongOrNull() ?: 0L
            val total = job["queue_total"]?.jsonPrimitive?.contentOrNull?.toLongOrNull() ?: 0L
            if (status == "queued" && position > 0 && position != queuePosition) {
                queuePosition = position
                onLog("Waiting for a GarlicSaves worker: position $position of $total")
            }
            when (status) {
                "done" -> {
                    completed = true
                    break
                }
                "failed" -> {
                    val detail = logs.joinToString("; ").ifEmpty {
                        job["error"]?.jsonPrimitive?.contentOrNull ?: "the volunteer worker failed"
                    }
                    throw DtException("HTOS derivation failed: $detail")
                }
            }
            sleeper(pollIntervalMs)
        }
        if (!completed) {
            throw DtException(
                "No GarlicSaves worker finished the transfer keys within ${deadlineMs / 60000} minutes " +
                    "(job $jobId). Try again later.",
            )
        }

        val result = parseObject(
            withRetries("job result", attempts = 3, statuses = TRANSIENT_STATUS, retryIo = { true }) {
                transport.get("$base/api/v1/jobs/$jobId/result", headers)
            },
        )
        raiseOnError(result)
        onLog("Transfer keys received from GarlicSaves")
        return SessionKeys(
            hexField(result, "key1", 32),
            hexField(result, "key2", 32),
            hexField(result, "nonce1", 8),
            hexField(result, "nonce2", 8),
        )
    }

    /** Runs [request], trying again on the given HTTP statuses and network errors. */
    private fun withRetries(
        label: String,
        attempts: Int,
        statuses: Set<Int>,
        retryIo: (Exception) -> Boolean,
        request: () -> String,
    ): String {
        var attempt = 1
        while (true) {
            try {
                return request()
            } catch (failure: Exception) {
                val status = httpStatus(failure)
                val retryable = if (status != null) status in statuses else failure is java.io.IOException && retryIo(failure)
                if (!retryable || attempt >= attempts) throw failure
                val delay = minOf(1000L shl (attempt - 1), 15000L)
                val reason = status?.let { "HTTP $it" } ?: "network error"
                onDetail("[oracle] GarlicSaves $label failed: ${failure.javaClass.name}: ${failure.message}")
                onLog("[oracle] GarlicSaves $label: $reason, retrying in ${delay / 1000} s ($attempt/${attempts - 1})")
                sleeper(delay)
                attempt++
            }
        }
    }

    private fun parseObject(body: String): JsonObject {
        val element = try {
            Json.parseToJsonElement(body)
        } catch (failure: Exception) {
            throw DtException("HTOS returned a non-JSON response: ${body.take(200)}", failure)
        }
        return element as? JsonObject
            ?: throw DtException("HTOS returned a non-object response: ${body.take(200)}")
    }

    private fun raiseOnError(obj: JsonObject) {
        val error = obj["error"]?.jsonPrimitive?.contentOrNull
        if (!error.isNullOrEmpty()) throw DtException("HTOS error: $error")
    }

    private fun hexField(obj: JsonObject, name: String, length: Int): ByteArray {
        val value = obj[name]?.jsonPrimitive?.contentOrNull
            ?: throw DtException("worker result is missing $name")
        if (value.length != length || !value.matches(hexFieldPattern)) {
            throw DtException("worker returned an invalid $name")
        }
        return value.hexToBytes()
    }

    companion object {
        /** Statuses that mean "try again": rate limit, server or gateway trouble. */
        val TRANSIENT_STATUS = setOf(429, 500, 502, 503, 504)
        /** A gateway status means the job server never saw the request: safe to submit again. */
        val GATEWAY_STATUS = setOf(429, 502, 503, 504)

        /** The HTTP status in a transport error ("... failed with HTTP 503: ..."), or null. */
        fun httpStatus(failure: Throwable): Int? =
            Regex("HTTP (\\d{3})\\b").find(failure.message.orEmpty())?.groupValues?.get(1)?.toIntOrNull()

        /** Connection failures before any byte reached the server: a POST is safe to repeat. */
        fun neverSent(failure: Exception): Boolean =
            failure is java.net.ConnectException || failure is java.net.UnknownHostException ||
                failure is java.net.NoRouteToHostException

        const val MISSING_KEY = "No GarlicSaves key yet. Enter your GarlicSaves worker key in Settings, then try again."
        const val REFUSED_KEY = "GarlicSaves refused the saved worker key. Check it in Settings, then try again."
        private val hexFieldPattern = Regex("[0-9a-fA-F]+")
    }
}

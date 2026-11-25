package com.qualizeal.desk

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI

data class Reply(val status: Int, val body: String)

/** One HTTP exchange. The app uses [UrlConnectionTransport]; the tests use a fake desk with the real desk's replies. */
fun interface Transport {
    @Throws(IOException::class)
    fun send(method: String, url: String, headers: Map<String, String>, body: String?): Reply
}

/** HttpURLConnection is on Android and on every JDK, so the client needs no HTTP library. */
class UrlConnectionTransport(private val timeoutMs: Int = 30_000) : Transport {
    override fun send(method: String, url: String, headers: Map<String, String>, body: String?): Reply {
        val c = URI(url).toURL().openConnection() as HttpURLConnection
        try {
            c.requestMethod = method
            c.connectTimeout = timeoutMs
            c.readTimeout = timeoutMs * 3
            headers.forEach { (k, v) -> c.setRequestProperty(k, v) }
            if (body != null) {
                c.doOutput = true
                c.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            }
            val status = c.responseCode
            val stream = if (status >= 400) c.errorStream else c.inputStream
            return Reply(status, stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: "")
        } finally {
            c.disconnect()
        }
    }
}

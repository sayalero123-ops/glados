package es.saya.portal

import android.app.Service
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.Uri
import android.os.Environment
import android.os.IBinder
import android.provider.MediaStore
import android.util.Log
import java.io.BufferedInputStream
import java.io.IOException
import java.io.InputStream
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URLDecoder
import java.net.URLEncoder
import java.security.MessageDigest
import java.util.concurrent.Executors
import java.util.concurrent.Semaphore
import kotlin.concurrent.thread

/**
 * El lado del móvil. Siempre llama el PC: así no hay que abrirle ningún puerto a él.
 * Solo se atiende a Tailscale y al cable (adb forward llega como localhost), y con la clave
 * que el PC deja al emparejar por cable. Ambos caminos ya van cifrados o no salen del cable.
 */
class Escucha : Service() {
    private var servidor: ServerSocket? = null
    private val hilos = Executors.newCachedThreadPool()
    private val plazas = Semaphore(12)

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, flags: Int, id: Int): Int {
        startForeground(Avisos.ESCUCHA, Avisos.escucha(this), ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        i?.getStringExtra("clave")?.takeIf { it.length >= 32 }?.let { Almacen.clave = it }
        if (servidor == null) abrir()
        return START_STICKY
    }

    override fun onDestroy() {
        servidor?.close()
        hilos.shutdownNow()
    }

    private fun abrir() {
        val s = try {
            ServerSocket().apply {
                reuseAddress = true
                bind(java.net.InetSocketAddress(PUERTO))
            }
        } catch (e: IOException) {
            Log.e("Portal", "Puerto ocupado", e)
            return stopSelf()
        }
        servidor = s
        thread(name = "portal") {
            while (!s.isClosed) {
                val c = try { s.accept() } catch (e: IOException) { break }
                if (!deCasa(c.inetAddress) || !plazas.tryAcquire()) { c.close(); continue }
                hilos.execute {
                    try { c.use(::atender) } catch (e: Exception) { Log.w("Portal", "Conexión cortada: $e") } finally { plazas.release() }
                }
            }
        }
    }

    private fun deCasa(a: InetAddress): Boolean {
        val b = a.address
        return a.isLoopbackAddress || b.size == 4 && b[0].toInt() == 100 && (b[1].toInt() and 0xC0) == 64
    }

    private class Fallo(val codigo: Int, texto: String) : Exception(texto)

    private fun atender(c: Socket) {
        c.soTimeout = 30_000
        c.keepAlive = true
        val e = BufferedInputStream(c.getInputStream(), 1 shl 16)
        val (metodo, ruta) = linea(e).split(" ").also { if (it.size < 3) return }
        val cab = HashMap<String, String>()
        while (true) {
            val l = linea(e)
            if (l.isEmpty()) break
            if (cab.size > 40) return
            cab[l.substringBefore(":").lowercase()] = l.substringAfter(":").trim()
        }
        fun dato(n: String) = URLDecoder.decode(cab["x-$n"] ?: "", "UTF-8")
        try {
            val clave = Almacen.clave
            if (clave.isEmpty() || !MessageDigest.isEqual(clave.toByteArray(), (cab["x-clave"] ?: "").toByteArray()))
                throw Fallo(401, "Sin emparejar: conecta el cable y ejecuta glados --emparejar")
            Almacen.saludo()
            when ("$metodo $ruta") {
                "GET /hola" -> responder(c, 200, android.os.Build.MODEL.toByteArray())
                "POST /entra" -> {
                    val largo = cab["content-length"]?.toLongOrNull() ?: throw Fallo(411, "Falta el tamaño")
                    val x = recibir(e, largo, dato("clase"), dato("nombre"), dato("tipo"), dato("frase"))
                    Almacen.poner(x)
                    Avisos.llegada(this)
                    responder(c, 200, "ok".toByteArray())
                }
                "GET /sale" -> {
                    val x = Almacen.siguiente(110_000) ?: return responder(c, 204, ByteArray(0))
                    val f = Almacen.fichero(x.id)
                    if (!f.exists()) { Almacen.lista(x.id); return responder(c, 204, ByteArray(0)) }
                    f.inputStream().use { responder(c, 200, it, f.length(), x.nombre, x.tipo, x.clase, x.id) }
                }
                "POST /recibido" -> { Almacen.lista(dato("id")); responder(c, 200, "ok".toByteArray()) }
                "GET /foto" -> ultimaFoto(c)
                else -> throw Fallo(404, "No existe")
            }
        } catch (f: Fallo) {
            responder(c, f.codigo, f.message!!.toByteArray())
        }
    }

    private fun linea(e: InputStream): String {
        val b = StringBuilder()
        while (true) {
            val x = e.read()
            if (x < 0) throw IOException("cortado")
            if (x == '\n'.code) return b.toString().trimEnd('\r')
            if (b.length > 8192) throw IOException("cabecera enorme")
            b.append(x.toChar())
        }
    }

    private fun recibir(e: InputStream, largo: Long, clase: String, nombre: String, tipo: String, frase: String): Cosa {
        if (clase != "archivo") {
            if (largo > 200_000) throw Fallo(413, "Demasiado texto")
            val b = ByteArray(largo.toInt())
            java.io.DataInputStream(e).readFully(b)
            return Cosa(entra = true, clase = if (clase == "enlace") "enlace" else "texto", nombre = nombre, texto = String(b), frase = frase)
        }
        // Directo a Descargas/Portal; hasta que llega entero nadie más lo ve.
        val limpio = nombre.substringAfterLast('/').trim().ifEmpty { "cosa" }
        val mime = tipo.ifEmpty { "application/octet-stream" }
        val uri = contentResolver.insert(
            MediaStore.Downloads.EXTERNAL_CONTENT_URI,
            ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, limpio)
                put(MediaStore.Downloads.MIME_TYPE, mime)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Portal")
                put(MediaStore.Downloads.IS_PENDING, 1)
            },
        ) ?: throw Fallo(500, "El móvil no deja guardar el archivo")
        try {
            contentResolver.openOutputStream(uri)!!.use { s ->
                val b = ByteArray(1 shl 16)
                var falta = largo
                while (falta > 0) {
                    val n = e.read(b, 0, minOf(falta, b.size.toLong()).toInt())
                    if (n < 0) throw IOException("se ha cortado a medias")
                    s.write(b, 0, n)
                    falta -= n
                }
            }
            contentResolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        } catch (x: Exception) {
            contentResolver.delete(uri, null, null)
            if (x.message?.contains("ENOSPC") == true) throw Fallo(507, "El móvil no tiene sitio")
            throw x
        }
        return Cosa(entra = true, clase = "archivo", nombre = limpio, tipo = mime, uri = uri.toString(), frase = frase)
    }

    private fun ultimaFoto(c: Socket) {
        if (checkSelfPermission(android.Manifest.permission.READ_MEDIA_IMAGES) != android.content.pm.PackageManager.PERMISSION_GRANTED)
            throw Fallo(403, "Abre Portal en el móvil y dale permiso para ver las fotos")
        val base = MediaStore.Images.Media.EXTERNAL_CONTENT_URI
        contentResolver.query(
            base, arrayOf(MediaStore.Images.Media._ID, MediaStore.Images.Media.DISPLAY_NAME, MediaStore.Images.Media.MIME_TYPE),
            // Las que mandó el propio PC no cuentan.
            "${MediaStore.Images.Media.RELATIVE_PATH} NOT LIKE ?", arrayOf("%/Portal/%"),
            "${MediaStore.Images.Media.DATE_ADDED} DESC",
        )?.use { q ->
            if (!q.moveToFirst()) throw Fallo(404, "No hay fotos en el móvil")
            val uri: Uri = ContentUris.withAppendedId(base, q.getLong(0))
            contentResolver.openAssetFileDescriptor(uri, "r")!!.use { d ->
                d.createInputStream().use { responder(c, 200, it, d.length, q.getString(1), q.getString(2), "archivo", "") }
            }
        } ?: throw Fallo(500, "No puedo leer las fotos")
    }

    private fun responder(c: Socket, codigo: Int, cuerpo: ByteArray) =
        responder(c, codigo, cuerpo.inputStream(), cuerpo.size.toLong())

    private fun responder(
        c: Socket, codigo: Int, cuerpo: InputStream, largo: Long,
        nombre: String = "", tipo: String = "", clase: String = "", id: String = "",
    ) {
        fun cod(s: String) = URLEncoder.encode(s, "UTF-8")
        val s = c.getOutputStream()
        s.write(
            ("HTTP/1.1 $codigo Portal\r\nContent-Length: $largo\r\nConnection: close\r\nX-Nombre: ${cod(nombre)}\r\n" +
                "X-Tipo: ${cod(tipo)}\r\nX-Clase: $clase\r\nX-Id: $id\r\n\r\n").toByteArray()
        )
        cuerpo.copyTo(s, 1 shl 16)
        s.flush()
    }

    companion object {
        const val PUERTO = 8766
        fun arrancar(c: Context) {
            try { c.startForegroundService(Intent(c, Escucha::class.java)) } catch (e: Exception) { Log.w("Portal", "$e") }
        }
    }
}

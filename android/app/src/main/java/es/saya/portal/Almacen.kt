package es.saya.portal

import android.content.Context
import android.net.Uri
import kotlinx.coroutines.flow.MutableStateFlow
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID

/** Algo que ha cruzado el portal. clase: archivo, enlace o texto. */
data class Cosa(
    val id: String = UUID.randomUUID().toString(),
    val entra: Boolean,
    val clase: String,
    val nombre: String,
    val tipo: String = "",
    val texto: String = "",
    val uri: String = "",
    val frase: String = "",
    val hora: Long = System.currentTimeMillis(),
    /** Si entra: ya ha caído en pantalla. Si sale: el PC ya la tiene. */
    val lista: Boolean = false,
)

/** Historial y cola de salida, en un JSON dentro de la app. */
object Almacen {
    private const val MAXIMO = 60
    private lateinit var archivo: File
    private lateinit var salida: File
    private val candado = Object()
    private lateinit var prefs: android.content.SharedPreferences

    val cosas = MutableStateFlow<List<Cosa>>(emptyList())
    val pcVisto = MutableStateFlow(0L)

    var clave: String
        get() = prefs.getString("clave", "")!!
        set(v) = prefs.edit().putString("clave", v).apply()

    fun abrir(c: Context) {
        archivo = File(c.filesDir, "cosas.json")
        salida = File(c.filesDir, "salida").apply { mkdirs() }
        prefs = c.getSharedPreferences("portal", Context.MODE_PRIVATE)
        pcVisto.value = prefs.getLong("visto", 0)
        cosas.value = runCatching {
            val a = JSONArray(archivo.readText())
            List(a.length()) { leer(a.getJSONObject(it)) }
        }.getOrDefault(emptyList())
        val vivas = cosas.value.map { it.id }.toSet()
        salida.listFiles()?.filter { it.name !in vivas }?.forEach { it.delete() }
    }

    fun saludo() {
        val t = System.currentTimeMillis()
        if (t - pcVisto.value > 20_000) prefs.edit().putLong("visto", t).apply()
        pcVisto.value = t
    }

    /** Dónde se guarda el contenido de algo que sale, hasta que el PC lo recoge. */
    fun fichero(id: String) = File(salida, id)

    fun poner(x: Cosa) = cambiar { lista ->
        // Lo pendiente no se pierde por antiguo.
        val (fijas, viejas) = (listOf(x) + lista).partition { !it.lista }
        (fijas + viejas.take(MAXIMO)).sortedByDescending { it.hora }
    }

    fun lista(id: String) {
        cambiar { l -> l.map { if (it.id == id) it.copy(lista = true) else it } }
        fichero(id).delete()
    }

    fun vistas() = cambiar { l -> l.map { if (it.entra) it.copy(lista = true) else it } }

    fun borrar() {
        cambiar { emptyList() }
        salida.listFiles()?.forEach { it.delete() }
    }

    /** La siguiente que sale, esperando como mucho [espera] ms a que haya alguna. */
    fun siguiente(espera: Long): Cosa? = synchronized(candado) {
        val fin = System.currentTimeMillis() + espera
        while (true) {
            cosas.value.lastOrNull { !it.entra && !it.lista }?.let { return it }
            val falta = fin - System.currentTimeMillis()
            if (falta <= 0) return null
            candado.wait(falta)
        }
        @Suppress("UNREACHABLE_CODE") null
    }

    private fun cambiar(f: (List<Cosa>) -> List<Cosa>) = synchronized(candado) {
        cosas.value = f(cosas.value)
        val nuevo = File(archivo.path + ".nuevo")
        nuevo.writeText(JSONArray(cosas.value.map(::escribir)).toString())
        nuevo.renameTo(archivo)
        candado.notifyAll()
    }

    private fun escribir(x: Cosa) = JSONObject().put("id", x.id).put("entra", x.entra).put("clase", x.clase)
        .put("nombre", x.nombre).put("tipo", x.tipo).put("texto", x.texto).put("uri", x.uri)
        .put("frase", x.frase).put("hora", x.hora).put("lista", x.lista)

    private fun leer(o: JSONObject) = Cosa(
        o.getString("id"), o.getBoolean("entra"), o.getString("clase"), o.getString("nombre"), o.getString("tipo"),
        o.getString("texto"), o.getString("uri"), o.getString("frase"), o.getLong("hora"), o.getBoolean("lista"),
    )
}

val Cosa.direccion: Uri get() = Uri.parse(uri)

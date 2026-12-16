package es.saya.portal

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.IntentCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Compartir → Portal: lo que sea sube al portal azul y queda en la cola que recoge el PC. */
class EnviarActivity : ComponentActivity() {
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        enableEdgeToEdge()
        Escucha.arrancar(this)
        val uris = when (intent.action) {
            Intent.ACTION_SEND -> listOfNotNull(IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java))
            Intent.ACTION_SEND_MULTIPLE ->
                IntentCompat.getParcelableArrayListExtra(intent, Intent.EXTRA_STREAM, Uri::class.java).orEmpty()
            else -> emptyList()
        // Otra app no debe poder colar archivos internos de esta.
        }.filter { it.scheme == "content" && it.authority?.startsWith(packageName) != true }
        val texto = intent.getStringExtra(Intent.EXTRA_TEXT)?.trim().orEmpty()
        if (uris.isEmpty() && texto.isEmpty()) return finish()
        val cosas = if (uris.isNotEmpty()) uris.map(::deUri) else listOf(deTexto(texto))
        setContent { Subida(cosas, { guardar(cosas, texto) }, ::finish) }
    }

    private fun deTexto(t: String): Cosa {
        val enlace = Regex("https?://\\S+").matchEntire(t) != null
        return Cosa(entra = false, clase = if (enlace) "enlace" else "texto", nombre = t.lineSequence().first().take(60), texto = t)
    }

    private fun deUri(u: Uri): Cosa {
        val nombre = runCatching {
            contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
        }.getOrNull()
        return Cosa(
            entra = false, clase = "archivo", nombre = nombre ?: u.lastPathSegment?.substringAfterLast('/') ?: "cosa",
            tipo = contentResolver.getType(u).orEmpty(), uri = u.toString(),
        )
    }

    /** Copia todo a la cola: el permiso sobre lo compartido se acaba con esta pantalla. */
    private suspend fun guardar(cosas: List<Cosa>, texto: String): Boolean = withContext(Dispatchers.IO) {
        cosas.map { x ->
            val f = Almacen.fichero(x.id)
            runCatching {
                if (x.clase == "archivo") contentResolver.openInputStream(x.direccion)!!.use { e -> f.outputStream().use { e.copyTo(it) } }
                else f.writeText(texto)
                Almacen.poner(x)
            }.onFailure { f.delete() }.isSuccess
        }.all { it }
    }
}

@Composable
private fun Subida(cosas: List<Cosa>, guardar: suspend () -> Boolean, cerrar: () -> Unit) {
    val c = LocalContext.current
    val velo = remember { Animatable(0f) }
    val abre = remember { Animatable(0f) }
    val sube = remember { Animatable(0f) }
    val pincel = remember { Pincel(Azul) }
    val t by reloj()
    var foto by remember { mutableStateOf<ImageBitmap?>(null) }
    var dice by remember { mutableStateOf("") }

    BoxWithConstraints(Modifier.fillMaxSize().drawBehind { drawRect(Color.Black, alpha = .62f * velo.value) }) {
        val d = LocalDensity.current
        val w = constraints.maxWidth.toFloat()
        val h = constraints.maxHeight.toFloat()
        val centro = Offset(w / 2, h * .155f)
        val radios = Size(w * .36f, w * .115f)
        val lado = w * .5f

        LaunchedEffect(Unit) {
            val copia = async { guardar() }
            launch { velo.animateTo(1f, tween(220)) }
            foto = miniatura(c, cosas[0])
            abre.animateTo(1f, spring(dampingRatio = .55f, stiffness = Spring.StiffnessMediumLow))
            sube.animateTo(1f, tween(620, easing = FastOutSlowInEasing))
            if (!copia.isCompleted) dice = "Copiando…"
            if (!copia.await()) Toast.makeText(c, "No he podido leer todo lo que has compartido.", Toast.LENGTH_LONG).show()
            // «Conectado» si el PC tiene una petición abierta, que renueva cada dos minutos.
            dice = if (System.currentTimeMillis() - Almacen.pcVisto.value < 130_000) "En camino a GLaDOS" else "Caerá cuando GLaDOS esté despierta"
            abre.animateTo(0f, tween(300))
            delay(900)
            velo.animateTo(0f, tween(200))
            cerrar()
        }

        Box(Modifier.fillMaxSize().drawBehind { pincel.pintar(this, centro, radios, t, abre.value) })
        Box(
            Modifier.fillMaxSize().drawWithContent {
                val hueco = Path().apply {
                    val r = Size(radios.width * .95f, radios.height * .95f)
                    addOval(Rect(centro.x - r.width, centro.y - r.height, centro.x + r.width, centro.y + r.height))
                    addRect(Rect(0f, centro.y, size.width, size.height))
                }
                clipPath(hueco) { this@drawWithContent.drawContent() }
            }
        ) {
            cosas.take(3).indices.reversed().forEach { i ->
                Ficha(
                    cosas[i], if (i == 0) foto else null,
                    Modifier.graphicsLayer {
                        val k = sube.value
                        translationX = w / 2 - lado / 2
                        translationY = h * .56f + (centro.y - lado * 1.35f - h * .56f) * k + i * 14
                        rotationZ = (1 - k) * i * 6f
                        alpha = if (k >= 1f) 0f else velo.value
                    }.size(with(d) { lado.toDp() }),
                )
            }
        }
        Text(dice, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(40.dp), color = Tinta, fontSize = 16.sp)
    }
}

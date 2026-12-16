package es.saya.portal

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.util.Size
import android.widget.Toast
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

val Tinta = Color(0xFFE8EAEB)
val Apagado = Color(0xFF9AA4AB)
val Fondo = Color(0xFF14181B)
val Panel = Color(0xFF1F2529)

suspend fun miniatura(c: Context, x: Cosa): ImageBitmap? = withContext(Dispatchers.IO) {
    if (x.uri.isEmpty()) null
    else runCatching { c.contentResolver.loadThumbnail(x.direccion, Size(900, 900), null).asImageBitmap() }.getOrNull()
}

/** Cómo se ve una cosa mientras cae: la foto tal cual, o una hoja con lo que es. */
@Composable
fun Ficha(x: Cosa, foto: ImageBitmap?, modifier: Modifier) {
    val forma = RoundedCornerShape(10.dp)
    if (foto != null) {
        Image(
            foto, x.nombre, contentScale = ContentScale.Crop,
            modifier = modifier.shadow(14.dp, forma).clip(forma).border(4.dp, Color(0xFFF4F5F2), forma),
        )
        return
    }
    Box(modifier.shadow(14.dp, forma).clip(forma).background(Color(0xFFF1F2EE))) {
        Column(Modifier.fillMaxSize().padding(14.dp), verticalArrangement = Arrangement.SpaceBetween) {
            if (x.clase == "archivo") {
                Text(
                    x.nombre.substringAfterLast('.', "").take(5).uppercase().ifEmpty { "ARCHIVO" },
                    color = Color(0xFFB65F00), fontSize = 26.sp, fontWeight = FontWeight.Black, maxLines = 1,
                )
                Text(x.nombre, color = Color(0xFF23292D), fontSize = 13.sp, lineHeight = 17.sp, maxLines = 4, overflow = TextOverflow.Ellipsis)
            } else {
                Text(
                    if (x.clase == "enlace") "Enlace" else "Texto",
                    color = Color(0xFFB65F00), fontSize = 15.sp, fontWeight = FontWeight.Bold,
                )
                Text(
                    if (x.clase == "enlace") x.texto.substringAfter("://").removePrefix("www.") else x.texto,
                    color = Color(0xFF23292D), fontSize = 14.sp, lineHeight = 18.sp, maxLines = 6, overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

fun abrir(c: Context, x: Cosa) {
    if (x.clase == "texto") return copiar(c, x)
    val i = if (x.clase == "enlace") Intent(Intent.ACTION_VIEW, android.net.Uri.parse(x.texto))
    else Intent(Intent.ACTION_VIEW).setDataAndType(x.direccion, x.tipo).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    try {
        c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    } catch (e: ActivityNotFoundException) {
        Toast.makeText(c, "No hay ninguna app para abrir esto. Está en Descargas/Portal.", Toast.LENGTH_LONG).show()
    } catch (e: Exception) {
        Toast.makeText(c, "Ya no está donde cayó.", Toast.LENGTH_LONG).show()
    }
}

fun copiar(c: Context, x: Cosa) {
    c.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("Portal", x.texto))
}

fun compartir(c: Context, l: List<Cosa>) {
    val archivos = ArrayList(l.filter { it.clase == "archivo" }.map { it.direccion })
    val i = when {
        archivos.isEmpty() -> Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, l.joinToString("\n") { it.texto })
        archivos.size == 1 -> Intent(Intent.ACTION_SEND).setType(l.first { it.clase == "archivo" }.tipo).putExtra(Intent.EXTRA_STREAM, archivos[0])
        else -> Intent(Intent.ACTION_SEND_MULTIPLE).setType("*/*").putParcelableArrayListExtra(Intent.EXTRA_STREAM, archivos)
    }
    c.startActivity(Intent.createChooser(i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), null))
}

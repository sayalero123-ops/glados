package es.saya.portal

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.text.format.DateUtils
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import kotlinx.coroutines.delay

class MainActivity : ComponentActivity() {
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        enableEdgeToEdge()
        Escucha.arrancar(this)
        setContent { Inicio() }
    }
}

private fun tiene(c: Context, p: String) = c.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

@SuppressLint("BatteryLife")
@Composable
private fun Inicio() {
    val c = LocalContext.current
    val cosas by Almacen.cosas.collectAsState()
    val visto by Almacen.pcVisto.collectAsState()
    var ahora by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var vez by remember { mutableIntStateOf(0) } // para volver a mirar los permisos
    LifecycleResumeEffect(Unit) { vez++; onPauseOrDispose { } }
    LaunchedEffect(Unit) { while (true) { delay(5000); ahora = System.currentTimeMillis() } }
    val pide = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { vez++ }
    val elige = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { l ->
        if (l.isNotEmpty()) c.startActivity(
            Intent(c, EnviarActivity::class.java).setAction(Intent.ACTION_SEND_MULTIPLE)
                .putParcelableArrayListExtra(Intent.EXTRA_STREAM, ArrayList(l))
        )
    }
    val permisos = remember(vez) {
        buildList {
            if (!tiene(c, Manifest.permission.POST_NOTIFICATIONS))
                add(Triple("Notificaciones", "Sin ellas no te enteras de que ha llegado algo.") { pide.launch(Manifest.permission.POST_NOTIFICATIONS) })
            if (!c.getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(c.packageName))
                add(Triple("Batería sin restricciones", "Para que el sistema no cierre el portal con la pantalla apagada.") {
                    c.startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + c.packageName)))
                })
            if (!tiene(c, Manifest.permission.READ_MEDIA_IMAGES))
                add(Triple("Fotos (opcional)", "Para pedirle a GLaDOS «pásame la última foto». Elige «Permitir todas».") { pide.launch(Manifest.permission.READ_MEDIA_IMAGES) })
        }
    }
    val unido = ahora - visto < 130_000

    LazyColumn(
        Modifier.fillMaxSize().background(Fondo),
        contentPadding = WindowInsets.systemBars.asPaddingValues(),
    ) {
        item {
            Galeria(Modifier.fillMaxWidth().height(370.dp)) { elige.launch(arrayOf("*/*")) }
            Column(Modifier.padding(horizontal = 24.dp)) {
                Text("Portal", color = Tinta, fontSize = 34.sp, fontWeight = FontWeight.Black)
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 4.dp)) {
                    Box(Modifier.size(9.dp).clip(CircleShape).background(if (unido) Color(0xFF6BD68A) else Apagado))
                    Spacer(Modifier.width(9.dp))
                    Text(
                        when {
                            unido -> "GLaDOS está al otro lado"
                            Almacen.clave.isEmpty() -> "Sin emparejar. Conecta el cable y ejecuta glados --emparejar"
                            visto == 0L -> "Esperando a GLaDOS"
                            else -> "GLaDOS, vista " + DateUtils.getRelativeTimeSpanString(visto, ahora, DateUtils.MINUTE_IN_MILLIS)
                        },
                        color = Apagado, fontSize = 15.sp,
                    )
                }
                Spacer(Modifier.height(22.dp))
            }
        }
        items(permisos) { (titulo, porque, accion) ->
            Row(
                Modifier.padding(horizontal = 24.dp, vertical = 5.dp).fillMaxWidth().clip(RoundedCornerShape(16.dp))
                    .background(Panel).clickable(onClick = accion).padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f)) {
                    Text(titulo, color = Tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                    Text(porque, color = Apagado, fontSize = 14.sp, lineHeight = 18.sp)
                }
                Text("Activar", color = Naranja, fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 12.dp))
            }
        }
        item {
            Row(
                Modifier.fillMaxWidth().padding(start = 24.dp, end = 12.dp, top = 18.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text("Lo que ha cruzado", color = Tinta, fontSize = 18.sp, fontWeight = FontWeight.Bold)
                if (cosas.isNotEmpty()) TextButton(onClick = { Almacen.borrar(); Avisos.quitar(c) }) { Text("Vaciar lista", color = Apagado) }
            }
            if (cosas.isEmpty()) Text(
                "Nada todavía. Arrastra un archivo hasta GLaDOS en el PC, o comparte algo desde otra app y elige Portal.",
                color = Apagado, fontSize = 15.sp, lineHeight = 20.sp, modifier = Modifier.padding(24.dp, 8.dp),
            )
        }
        items(cosas, key = { it.id }) { x ->
            Row(
                Modifier.fillMaxWidth().clickable(enabled = x.entra) {
                    c.startActivity(Intent(c, CaeActivity::class.java).putExtra("id", x.id))
                }.padding(horizontal = 24.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.size(20.dp, 9.dp).clip(CircleShape).background(if (x.entra) Naranja else Azul))
                Column(Modifier.padding(start = 16.dp)) {
                    Text(x.nombre, color = Tinta, fontSize = 16.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(
                        (if (x.entra) "Del PC" else if (x.lista) "Al PC" else "Esperando al PC") + " · " +
                            (if (ahora - x.hora < 60_000) "ahora" else DateUtils.getRelativeTimeSpanString(x.hora, ahora, DateUtils.MINUTE_IN_MILLIS)),
                        color = Apagado, fontSize = 13.sp,
                    )
                }
            }
        }
        item { Spacer(Modifier.height(24.dp)) }
    }
}

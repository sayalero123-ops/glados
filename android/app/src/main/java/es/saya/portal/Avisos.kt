package es.saya.portal

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.util.Size

object Avisos {
    const val ESCUCHA = 1
    private const val LLEGADA = 2

    private fun gestor(c: Context) = c.getSystemService(NotificationManager::class.java)

    fun canales(c: Context) = gestor(c).createNotificationChannels(
        listOf(
            NotificationChannel("llega", "Cosas que llegan", NotificationManager.IMPORTANCE_HIGH),
            NotificationChannel("escucha", "Portal abierto", NotificationManager.IMPORTANCE_MIN)
                .apply { setShowBadge(false) },
        )
    )

    fun escucha(c: Context): Notification = Notification.Builder(c, "escucha")
        .setSmallIcon(R.drawable.ic_aviso)
        .setContentTitle("Portal a la espera")
        .setContentIntent(abre(c, MainActivity::class.java))
        .setOngoing(true)
        .build()

    /** Una sola notificación para todo lo que aún no ha caído. */
    fun llegada(c: Context) {
        val nuevas = Almacen.cosas.value.filter { it.entra && !it.lista }
        val x = nuevas.firstOrNull() ?: return quitar(c)
        val b = Notification.Builder(c, "llega")
            .setSmallIcon(R.drawable.ic_aviso)
            .setColor(0xFFFF9A1F.toInt())
            .setContentTitle(if (nuevas.size == 1) x.nombre else "${nuevas.size} cosas por el portal")
            .setContentText(x.frase.ifEmpty { "Toca para que caiga" })
            .setStyle(Notification.BigTextStyle().bigText(x.frase.ifEmpty { "Toca para que caiga" }))
            .setSubText("de GLaDOS")
            .setContentIntent(abre(c, CaeActivity::class.java))
            .setDeleteIntent(PendingIntent.getBroadcast(c, 0, Intent(c, Descartado::class.java), PendingIntent.FLAG_IMMUTABLE))
            .setAutoCancel(true)
        if (x.tipo.startsWith("image/")) runCatching {
            b.setLargeIcon(c.contentResolver.loadThumbnail(x.direccion, Size(256, 256), null))
        }
        gestor(c).notify(LLEGADA, b.build())
    }

    fun quitar(c: Context) = gestor(c).cancel(LLEGADA)

    private fun abre(c: Context, clase: Class<*>) = PendingIntent.getActivity(
        c, 0, Intent(c, clase).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
    )
}

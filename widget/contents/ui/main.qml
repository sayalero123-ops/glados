import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: "GLaDOS"
    toolTipSubText: "Clic para despertarla o mandarla a dormir"

    // Fuera del grupo de plasmashell: así reiniciar la barra no la cierra
    function glados(opcion) {
        ejecutar.connectSource("systemd-run --user --quiet --collect $HOME/.local/bin/glados " + opcion)
    }

    Plasmoid.contextualActions: [
        PlasmaCore.Action { text: "Quitar o poner la voz"; icon.name: "audio-volume-muted"; onTriggered: root.glados("--mudo") },
        PlasmaCore.Action { text: "Olvidar la conversación"; icon.name: "edit-clear-history"; onTriggered: root.glados("--olvidar") },
        PlasmaCore.Action { text: "Cerrar GLaDOS del todo"; icon.name: "application-exit"; onTriggered: root.glados("--salir") }
    ]

    P5Support.DataSource {
        id: ejecutar
        engine: "executable"
        onNewData: orden => disconnectSource(orden)
    }

    fullRepresentation: Item {
        Layout.minimumWidth: height
        Layout.maximumWidth: height
        Kirigami.Icon {  // la tarta de los carteles de Portal, del color de los demás iconos
            anchors.centerIn: parent
            height: Math.round(Math.min(parent.height, 32) * 0.78)
            width: height
            roundToIconSize: false
            source: Qt.resolvedUrl("tarta.png")
            isMask: true
            color: Kirigami.Theme.textColor
            scale: zona.pressed ? 0.88 : zona.containsMouse ? 1.1 : 1
            Behavior on scale { NumberAnimation { duration: 100 } }
        }
        MouseArea {
            id: zona
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.glados("")
        }
    }
}

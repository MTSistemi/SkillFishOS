import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: 1920; height: 1080
    color: "#160f06"

    property color brass: "#d8a849"
    property color brassHi: "#f6e2a0"
    property color copper: "#b9722f"
    property color cream: "#f1e3c6"
    property color dark: "#0d0903"
    property color surf: "#20180b"

    /*
     * The two texts of the login screen were hard-wired in ITALIAN ("Accedi") even
     * in a Polish or Ukrainian installation: it is the very first thing seen of the
     * system, and it spoke the wrong language to anyone who was not Italian.
     *
     * An SDDM theme could use Qt's .qm catalogues, but that would mean bringing in
     * lupdate/lrelease for two strings. This uses the same mechanism already at work
     * in the Calamares slideshow: it reads Qt.locale(), which in the greeter comes
     * from the system locale set by the installation. If the language is not one of
     * ours it falls back to English, never to Italian.
     */
    property string lang: {
        var n = Qt.locale().name;          // es. "pl_PL"
        if (n.indexOf("it") === 0) return "it";
        if (n.indexOf("pl") === 0) return "pl";
        if (n.indexOf("uk") === 0 || n.indexOf("ua") === 0) return "uk";
        if (n.indexOf("ru") === 0) return "ru";
        if (n.indexOf("es") === 0) return "es";
        if (n.indexOf("pt") === 0) return "pt";
        if (n.indexOf("de") === 0) return "de";
        if (n.indexOf("fr") === 0) return "fr";
        return "en";
    }
    function tr(s) { return s[root.lang] !== undefined ? s[root.lang] : s["en"]; }

    property var txtLogin: {
        "en": "Log in", "it": "Accedi", "pl": "Zaloguj się", "uk": "Увійти", "ru": "Войти",
        "es": "Entrar", "pt": "Entrar", "de": "Anmelden", "fr": "Se connecter"
    }
    property var txtPassword: {
        "en": "Password", "it": "Password", "pl": "Hasło", "uk": "Пароль", "ru": "Пароль",
        "es": "Contraseña", "pt": "Senha", "de": "Kennwort", "fr": "Mot de passe"
    }
    property var txtShutdown: {
        "en": "Shut down", "it": "Spegni", "pl": "Wyłącz", "uk": "Вимкнути", "ru": "Выключить",
        "es": "Apagar", "pt": "Desligar", "de": "Herunterfahren", "fr": "Éteindre"
    }
    property var txtReboot: {
        "en": "Restart", "it": "Riavvia", "pl": "Uruchom ponownie", "uk": "Перезавантажити", "ru": "Перезагрузить",
        "es": "Reiniciar", "pt": "Reiniciar", "de": "Neu starten", "fr": "Redémarrer"
    }

    // background image (brass wallpaper) with dark overlay
    Image {
        id: bg
        anchors.fill: parent
        source: "background.png"
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        clip: true
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#cc160f06" }
            GradientStop { position: 1.0; color: "#e6080502" }
        }
    }

    // SkillFishOS mechanical fish (cut-out, transparent bg), above the clock
    Image {
        id: fish
        source: "fish.png"
        fillMode: Image.PreserveAspectFit
        height: root.height * 0.26
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: root.height * 0.06
        smooth: true
    }

    // clock (below the fish)
    Text {
        id: clock
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: fish.bottom
        anchors.topMargin: 6
        color: brassHi
        font.pixelSize: 56
        font.bold: true
        function upd() { text = Qt.formatTime(new Date(), "HH:mm") }
        Component.onCompleted: upd()
    }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: clock.upd() }

    // login panel
    Rectangle {
        id: panel
        width: 460; height: 280
        radius: 18
        anchors.centerIn: parent
        anchors.verticalCenterOffset: root.height * 0.12
        color: "#e620180b"
        border.color: brass
        border.width: 2

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 28
            spacing: 16

            Text {
                text: "SkillFishOS"
                color: cream
                font.pixelSize: 22; font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            // user
            ComboBox {
                id: userBox
                Layout.fillWidth: true
                model: userModel
                textRole: "name"
                height: 44
                Component.onCompleted: currentIndex = userModel.lastIndex
            }

            // password
            TextField {
                id: pw
                Layout.fillWidth: true
                echoMode: TextInput.Password
                placeholderText: root.tr(root.txtPassword)
                focus: true
                color: cream
                background: Rectangle {
                    color: "#0d0903"; radius: 8
                    border.color: brass; border.width: 1
                }
                onAccepted: sddm.login(userBox.currentText, pw.text, sessionBox.currentIndex)
            }

            // login button
            Button {
                Layout.fillWidth: true
                height: 46
                text: root.tr(root.txtLogin)
                contentItem: Text {
                    text: parent.text; color: dark
                    font.bold: true; font.pixelSize: 16
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: 8
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: brassHi }
                        GradientStop { position: 1.0; color: brass }
                    }
                }
                onClicked: sddm.login(userBox.currentText, pw.text, sessionBox.currentIndex)
            }
        }
    }

    // session selector (bottom-left) + power (bottom-right)
    ComboBox {
        id: sessionBox
        width: 240
        anchors.left: parent.left; anchors.bottom: parent.bottom
        anchors.margins: 24
        model: sessionModel
        textRole: "name"
        Component.onCompleted: currentIndex = sessionModel.lastIndex
    }

    Row {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.margins: 24
        spacing: 16
        // The two buttons are only symbols: without a tooltip, whoever does not
        // recognize them cannot tell which one powers off and which one restarts,
        // and a wrong click here powers off the machine.
        Button {
            text: "⏻"
            onClicked: sddm.powerOff()
            contentItem: Text { text: parent.text; color: copper; font.pixelSize: 24 }
            background: Rectangle { color: "transparent" }
            hoverEnabled: true
            ToolTip.visible: hovered
            ToolTip.text: root.tr(root.txtShutdown)
        }
        Button {
            text: "⟳"
            onClicked: sddm.reboot()
            contentItem: Text { text: parent.text; color: brass; font.pixelSize: 24 }
            background: Rectangle { color: "transparent" }
            hoverEnabled: true
            ToolTip.visible: hovered
            ToolTip.text: root.tr(root.txtReboot)
        }
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            pw.text = ""
            pw.placeholderText = "Password errata, riprova"
        }
    }
}

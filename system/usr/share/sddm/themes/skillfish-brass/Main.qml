import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: 1920; height: 1080
    color: ground

    // The colours come from theme.conf, or from the theme.conf.user that
    // skillfish-login-theme writes when the last user has another of our themes.
    function of(key, otherwise) { return config[key] ? config[key] : otherwise; }
    property color ground: of("ground", "#160f06")
    property color card: of("card", "#20180b")
    property color field: of("field", "#0d0903")
    property color words: of("text", "#f1e3c6")
    property color words2: of("text2", "#b9a27a")
    property color accent: of("accent", "#d8a849")
    property color accentHi: of("accentHi", "#f6e2a0")
    // not "onAccent": a name that begins like a signal handler is never read, and the
    // words on the button stayed black in the light theme too
    property color overAccent: of("onAccent", "#0d0903")
    property color power: of("power", "#b9722f")
    property color bad: of("bad", "#e8806a")
    function veil(c, a) { return Qt.rgba(c.r, c.g, c.b, a); }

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

    property var txtWrong: {
        "en": "Wrong password, try again", "it": "Password errata, riprova", "pl": "Błędne hasło, spróbuj ponownie",
        "uk": "Неправильний пароль, спробуйте ще раз", "ru": "Неверный пароль, попробуйте ещё раз",
        "es": "Contraseña incorrecta, inténtalo de nuevo", "pt": "Senha incorreta, tente novamente",
        "de": "Falsches Kennwort, versuch es noch einmal", "fr": "Mot de passe incorrect, réessayez"
    }
    property var txtCaps: {
        "en": "Caps Lock is on", "it": "Il blocco maiuscole è attivo", "pl": "Caps Lock jest włączony",
        "uk": "Увімкнено Caps Lock", "ru": "Включён Caps Lock", "es": "El bloqueo de mayúsculas está activado",
        "pt": "O Caps Lock está ativado", "de": "Die Feststelltaste ist aktiv", "fr": "Le verrouillage des majuscules est activé"
    }

    // the wallpaper of the theme, under a veil that lets the words be read
    Image {
        anchors.fill: parent
        source: root.of("background", "background.png")
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        clip: true
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: root.veil(root.ground, Number(root.of("veilTop", 0.8))) }
            GradientStop { position: 1.0; color: root.veil(root.ground, Number(root.of("veilBottom", 0.9))) }
        }
    }

    // SkillFishOS mechanical fish (cut-out, transparent bg), above the clock
    Image {
        id: fish
        source: "fish.png"
        fillMode: Image.PreserveAspectFit
        height: root.height * 0.24
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: root.height * 0.05
        smooth: true
    }

    // clock and day (below the fish)
    Text {
        id: clock
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: fish.bottom
        anchors.topMargin: 4
        color: accentHi
        font.pixelSize: 56
        font.bold: true
    }
    Text {
        id: day
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: clock.bottom
        color: words
        font.pixelSize: 18
    }
    Timer {
        interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: {
            var now = new Date();
            clock.text = Qt.formatTime(now, "HH:mm");
            day.text = now.toLocaleDateString(Qt.locale(), Locale.LongFormat);
        }
    }

    // login panel
    Rectangle {
        id: panel
        width: 460; height: 306
        radius: 18
        anchors.centerIn: parent
        anchors.verticalCenterOffset: root.height * 0.15
        color: root.veil(root.card, 0.92)
        border.color: accent
        border.width: 2

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 28
            anchors.bottomMargin: 16
            spacing: 14

            Text {
                text: "SkillFishOS"
                color: words
                font.pixelSize: 22; font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            Choice {
                id: userBox
                Layout.fillWidth: true
                field: root.field; line: root.accent; words: root.words
                chosen: root.accent; chosenWords: root.overAccent
                model: userModel
                Component.onCompleted: currentIndex = userModel.lastIndex
                onActivated: pw.forceActiveFocus()
            }

            TextField {
                id: pw
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                leftPadding: 14
                echoMode: TextInput.Password
                placeholderText: root.tr(root.txtPassword)
                placeholderTextColor: words2
                focus: true
                color: words
                selectionColor: accent; selectedTextColor: overAccent
                font.pixelSize: 15
                background: Rectangle {
                    color: root.field; radius: 8
                    border.color: accent; border.width: pw.activeFocus ? 2 : 1
                }
                onTextEdited: said.wrong = false
                onAccepted: sddm.login(userBox.currentText, pw.text, sessionBox.currentIndex)
            }

            Button {
                id: enter
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                text: root.tr(root.txtLogin)
                contentItem: Text {
                    text: enter.text; color: overAccent
                    font.bold: true; font.pixelSize: 16
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: 8
                    border.color: words; border.width: enter.activeFocus ? 2 : 0
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: enter.hovered ? Qt.lighter(accentHi, 1.06) : accentHi }
                        GradientStop { position: 1.0; color: accent }
                    }
                }
                onClicked: sddm.login(userBox.currentText, pw.text, sessionBox.currentIndex)
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
            }

            // what went wrong, in the place kept for it: the panel does not jump
            Text {
                id: said
                property bool wrong: false
                text: wrong ? root.tr(root.txtWrong) : (keyboard && keyboard.capsLock ? root.tr(root.txtCaps) : " ")
                color: wrong ? bad : words2
                font.pixelSize: 14
                Layout.alignment: Qt.AlignHCenter
            }
        }
    }

    // session selector (bottom-left) + power (bottom-right)
    Choice {
        id: sessionBox
        width: 260
        anchors.left: parent.left; anchors.bottom: parent.bottom
        anchors.margins: 24
        field: root.field; line: root.accent; words: root.words
        chosen: root.accent; chosenWords: root.overAccent
        model: sessionModel
        Component.onCompleted: currentIndex = sessionModel.lastIndex
    }

    Row {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.margins: 24
        spacing: 10
        // A symbol alone does not tell which one powers off and which one restarts,
        // and a wrong click here powers off the machine: the words stand next to it.
        Repeater {
            model: [{ "sign": "⟳", "words": root.txtReboot, "off": false }, { "sign": "⏻", "words": root.txtShutdown, "off": true }]
            Button {
                id: key
                required property var modelData
                height: 42
                leftPadding: 14; rightPadding: 16
                contentItem: Row {
                    spacing: 8
                    Text { text: key.modelData.sign; color: key.modelData.off ? power : accent; font.pixelSize: 20; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: root.tr(key.modelData.words); color: words; font.pixelSize: 15; anchors.verticalCenter: parent.verticalCenter }
                }
                background: Rectangle {
                    radius: 8
                    color: root.veil(root.field, key.hovered ? 1 : 0.7)
                    border.color: key.modelData.off ? power : accent
                    border.width: key.hovered || key.activeFocus ? 2 : 1
                }
                onClicked: modelData.off ? sddm.powerOff() : sddm.reboot()
            }
        }
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            pw.text = "";
            said.wrong = true;
            pw.forceActiveFocus();
        }
    }
}

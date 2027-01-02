import QtQuick 2.15
import QtQuick.Controls 2.15

// A drop-down in the colours of the login screen: the one of Qt is white in every theme.
ComboBox {
    id: box
    property color field
    property color line
    property color words
    property color chosen
    property color chosenWords

    textRole: "name"
    implicitHeight: 42
    font.pixelSize: 15

    contentItem: Text {
        leftPadding: 14; rightPadding: 30
        text: box.displayText; font: box.font; color: box.words
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Text {
        x: box.width - width - 12; y: (box.height - height) / 2
        text: "▾"; color: box.line; font.pixelSize: 16
    }
    background: Rectangle {
        radius: 8
        color: box.field
        border.color: box.line
        border.width: box.activeFocus ? 2 : 1
    }
    delegate: ItemDelegate {
        id: row
        required property var model
        required property int index
        width: box.width
        height: 38
        highlighted: box.highlightedIndex === index
        contentItem: Text {
            leftPadding: 6
            text: row.model.name; font: box.font
            color: row.highlighted ? box.chosenWords : box.words
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle { radius: 6; color: row.highlighted ? box.chosen : "transparent" }
    }
    popup: Popup {
        // above, when there is no room below: the list of sessions sits at the bottom
        y: box.mapToItem(null, 0, box.height).y + implicitHeight > box.Window.height ? -implicitHeight - 4 : box.height + 4
        width: box.width
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 320)
        padding: 4
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: box.popup.visible ? box.delegateModel : null
            currentIndex: box.highlightedIndex
        }
        background: Rectangle { radius: 8; color: box.field; border.color: box.line; border.width: 1 }
    }
}

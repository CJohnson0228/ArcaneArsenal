pragma Singleton
import QtQuick

// Colours shared with the web app (Tailwind stone + amber), and the list of games.
QtObject {
    readonly property color background: "#0c0a09"   // stone-950
    readonly property color surface: "#1c1917"      // stone-900
    readonly property color border: "#292524"       // stone-800
    readonly property color text: "#f5f5f4"         // stone-100
    readonly property color muted: "#a8a29e"        // stone-400
    readonly property color accent: "#f59e0b"       // amber-500
    readonly property color accentBright: "#fbbf24" // amber-400
    readonly property color danger: "#f87171"       // red-400

    // User-facing names avoid publishers' trademarks: the SRD allows "5E compatible", and
    // Chaosium asks ORC users to credit "Powered by BRP". Internal IDs are unaffected.
    readonly property var games: [
        {
            id: "dnd-5.2",
            name: qsTr("Fifth Edition"),
            subtitle: qsTr("SRD 5.2.1 · 2024 rules · 5E compatible"),
            description: qsTr("Build, level and play fifth-edition characters, with homebrew species, classes, spells and more."),
            available: true
        },
        {
            id: "brp-uge",
            name: qsTr("Universal Game Engine"),
            subtitle: qsTr("Powered by BRP · d100"),
            description: qsTr("Design your own tabletop RPG in any genre, then create and play characters in it."),
            available: false
        }
    ]

    function game(id) {
        for (const g of games)
            if (g.id === id)
                return g
        return { id: id, name: id, subtitle: "", description: "", available: false }
    }
}

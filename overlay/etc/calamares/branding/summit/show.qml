import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation {
    id: presentation
    function onActivate() { presentation.currentSlide = 0; }
    function onLeave() { }

    Timer {
        interval: 8000; repeat: true
        running: presentation.activatedInCalamares
        onTriggered: presentation.goToNextSlide()
    }

    Image { anchors.fill: parent; source: "slide-bg.jpg"; fillMode: Image.PreserveAspectCrop; z: -2 }
    Rectangle { anchors.fill: parent; color: "#1b1240"; opacity: 0.35; z: -1 }

    Slide { Card { glyph: "🏔️"; title: "Welcome to Summit"
                   body: "Installing takes 10 to 20 minutes. Your new desktop is almost ready." } }
    Slide { Card { glyph: "🎨"; title: "Make it yours"
                   body: "Your picture and name, an accent colour that can follow your wallpaper, Light, Dark or Auto at sunset: Settings → Personalize." } }
    Slide { Card { glyph: "💧"; title: "Glass"
                   body: "The menu bar, Dock, menus, Search and Control Center are translucent glass that picks up your wallpaper." } }
    Slide { Card { glyph: "♻️"; title: "Made for the computer you have"
                   body: "Compressed memory and the drive work together so a few gigabytes of memory go further, and Summit runs only what it uses." } }
    Slide { Card { glyph: "🔒"; title: "Private by design"
                   body: "The firewall is on, home folders can be encrypted, and every Summit update is signed. Summit collects nothing about you." } }
    Slide { Card { glyph: "💻"; title: "Works with your Mac"
                   body: "File Sharing in Finder, AirPlay to this screen, Time Machine backups and keyboard sharing, all in Settings → Sharing." } }
    Slide { Card { glyph: "💽"; title: "Got a second drive?"
                   body: "After you sign in, Settings → Storage can turn a second internal drive into extra space for your files and backups." } }
    Slide { Card { glyph: "⌘"; title: "Shortcuts to know"
                   body: "⌘ Space  Search      ⌘ A  Apps\n⌘ ⇧ 4  Screenshot      ⌘ Q  Close a window\nOn a PC keyboard, ⌘ is the Windows key." } }
}

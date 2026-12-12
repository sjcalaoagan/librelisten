"""Linux desktop media controls using the existing Qt session bus."""

from PySide6.QtCore import ClassInfo, QMetaType, QObject, Property, Signal, Slot
from PySide6.QtDBus import QDBusAbstractAdaptor, QDBusArgument, QDBusConnection, QDBusMessage, QDBusObjectPath


PATH = "/org/mpris/MediaPlayer2"
ROOT = "org.mpris.MediaPlayer2"
PLAYER = ROOT + ".Player"
SERVICE = ROOT + ".LibreListen"
NO_TRACK = PATH + "/TrackList/NoTrack"
RATES = (.75, 1., 1.25, 1.5, 2.)


def string_array(values):
    argument = QDBusArgument()
    argument.beginArray(QMetaType.Type.QString)
    for value in values:
        argument.appendVariant(value)
    argument.endArray()
    return argument


@ClassInfo(**{"D-Bus Interface": ROOT})
class ApplicationAdaptor(QDBusAbstractAdaptor):
    def __init__(self, service, window):
        super().__init__(service)
        self.window = window

    @Slot()
    def Raise(self):
        self.window.show()
        self.window.requestActivate()

    @Slot()
    def Quit(self):
        self.window.close()

    @Property(bool, constant=True)
    def CanRaise(self):
        return True

    @Property(bool, constant=True)
    def CanQuit(self):
        return True

    @Property(bool, constant=True)
    def HasTrackList(self):
        return False

    @Property(str, constant=True)
    def Identity(self):
        return "LibreListen"

    @Property("QStringList", constant=True)
    def SupportedUriSchemes(self):
        return []

    @Property("QStringList", constant=True)
    def SupportedMimeTypes(self):
        return []


@ClassInfo(**{"D-Bus Interface": PLAYER})
class PlayerAdaptor(QDBusAbstractAdaptor):
    Seeked = Signal("qlonglong")

    def __init__(self, service, controller):
        super().__init__(service)
        self.controller = controller
        self.media = controller.playback
        self.published = {}
        controller.audioChanged.connect(self.publish)
        controller.chapterChanged.connect(self.publish)
        controller.prefsChanged.connect(self.publish)
        controller.narrationSeeked.connect(self._seeked)

    def _metadata(self):
        book, segment = self.controller.book, self.media.segment
        if not book or not segment or segment.revision != book["revision"]:
            return NO_TRACK, "", "", "", 0
        path = f"{PATH}/track/book_{book['id']}/chapter_{segment.chapter}/sentence_{segment.sentence}"
        title = book["title"]
        chapter = self.controller.chapters[segment.chapter].title
        length = (self.media.loaded_audio.duration if self.media.loaded_audio else
                  next((size for index, _, size in self.media.timeline if index == self.media.index), 0))
        return path, title, chapter, book["author"], length * 1000

    @Property("QVariantMap")
    def Metadata(self):
        path, title, chapter, author, _ = self._metadata()
        values = {"mpris:trackid": QDBusObjectPath(path)}
        if title:
            values["xesam:title"] = chapter or title
            values["xesam:album"] = title
        if author:
            values["xesam:artist"] = string_array([author])
        return values

    @Property(str)
    def PlaybackStatus(self):
        if self.media.intent:
            return "Playing"
        return "Paused" if self.media.status == "Paused" else "Stopped"

    @Property("qlonglong")
    def Position(self):
        return self.media.offset * 1000

    @Property(float)
    def Rate(self):
        return float(self.controller.prefs["speed"])

    @Rate.setter
    def Rate(self, value):
        if RATES[0] <= value <= RATES[-1]:
            self.controller.setSetting("speed", min(RATES, key=lambda rate: abs(rate - value)))

    @Property(float)
    def Volume(self):
        return self.controller.prefs["volume"] / 100

    @Volume.setter
    def Volume(self, value):
        if value >= 0:
            self.controller.setSetting("volume", min(value, 1.0) * 100)

    @Property(float, constant=True)
    def MinimumRate(self):
        return RATES[0]

    @Property(float, constant=True)
    def MaximumRate(self):
        return RATES[-1]

    @Property(bool, constant=True)
    def CanControl(self):
        return True

    @Property(bool)
    def CanPlay(self):
        return self.media.segment is not None

    @Property(bool)
    def CanPause(self):
        return self.CanPlay

    @Property(bool)
    def CanGoNext(self):
        return self.CanPlay and self.media.index + 1 < len(self.media.segments)

    @Property(bool)
    def CanGoPrevious(self):
        return self.media.index > 0

    @Property(bool)
    def CanSeek(self):
        return self.CanPlay and (bool(self.media.timeline) or self.media.player.isSeekable())

    @Slot()
    def Play(self):
        self.controller.playNarration()

    @Slot()
    def Pause(self):
        self.controller.pauseNarration()

    @Slot()
    def PlayPause(self):
        self.controller.togglePlayback()

    @Slot()
    def Stop(self):
        self.controller.stopNarration()

    @Slot()
    def Next(self):
        if self.CanGoNext:
            self.controller.skipSentence(1)

    @Slot()
    def Previous(self):
        if self.CanGoPrevious:
            self.controller.skipSentence(-1)

    @Slot("qlonglong")
    def Seek(self, offset):
        if self.CanSeek:
            self.controller.seekRelative(round(offset / 1000))

    @Slot(QDBusObjectPath, "qlonglong")
    def SetPosition(self, track, position):
        if self.CanSeek and track.path() == self._metadata()[0] and 0 <= position < self._metadata()[-1]:
            self.controller.seek(position // 1000)

    @Slot(str)
    def OpenUri(self, uri):
        # Opening an arbitrary resource is outside this media-control interface.
        pass

    @Slot()
    def _seeked(self):
        self.Seeked.emit(self.Position)

    def publish(self):
        if not self.parent().registered:
            return
        snapshot = {name: getattr(self, name) for name in ("PlaybackStatus", "Rate", "Volume",
                    "CanSeek", "CanPlay", "CanPause", "CanGoNext", "CanGoPrevious")}
        snapshot["Metadata"] = self._metadata()
        delta = {key: self.Metadata if key == "Metadata" else value for key, value in snapshot.items()
                 if key not in self.published or self.published[key] != value}
        self.published = snapshot
        if delta:
            signal = QDBusMessage.createSignal(PATH, "org.freedesktop.DBus.Properties", "PropertiesChanged")
            signal.setArguments([PLAYER, delta, string_array([])])
            QDBusConnection.sessionBus().send(signal)


class MediaControls(QObject):
    def __init__(self, controller, window):
        super().__init__(window)
        self.bus = QDBusConnection.sessionBus()
        self.application = ApplicationAdaptor(self, window)
        self.player = PlayerAdaptor(self, controller)
        self.registered = self.bus.registerService(SERVICE)
        if self.registered and not self.bus.registerObject(PATH, self, QDBusConnection.RegisterOption.ExportAdaptors):
            self.bus.unregisterService(SERVICE)
            self.registered = False

    def close(self):
        if self.registered:
            self.bus.unregisterObject(PATH)
            self.bus.unregisterService(SERVICE)
            self.registered = False

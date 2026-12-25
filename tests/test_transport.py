"""播放控制条：播放暂停、静音、音量与进度互不串扰。"""

from __future__ import annotations

from pytestqt.qtbot import QtBot

from psi6.ui.transport import TransportBar


def test_play_button_toggles_icon_and_signal(qtbot: QtBot) -> None:
    bar = TransportBar()
    qtbot.addWidget(bar)
    states: list[bool] = []
    bar.play_toggled.connect(states.append)

    bar._play.click()
    assert states == [True]
    assert bar._play.toolTip() == "暂停"

    bar._play.click()
    assert states == [True, False]
    assert bar._play.toolTip() == "播放"


def test_set_playing_updates_icon_without_signal(qtbot: QtBot) -> None:
    """外部状态同步（如播放到末尾）只改外观，不再发一次 ``play_toggled``。"""

    bar = TransportBar()
    qtbot.addWidget(bar)
    states: list[bool] = []
    bar.play_toggled.connect(states.append)

    bar.set_playing(True)
    assert states == []
    assert bar._play.toolTip() == "暂停"
    bar.set_playing(False)
    assert bar._play.toolTip() == "播放"


def test_set_time_updates_label(qtbot: QtBot) -> None:
    bar = TransportBar()
    qtbot.addWidget(bar)
    bar.set_time("1:23", "4:56")
    assert bar._time.text() == "1:23 / 4:56"


def test_set_progress_clamps_and_stays_silent(qtbot: QtBot) -> None:
    """进度由播放器推进时只移动滑块，不触发用户拖动才有的 ``seeked``。"""

    bar = TransportBar()
    qtbot.addWidget(bar)
    seeks: list[int] = []
    bar.seeked.connect(seeks.append)

    bar.set_progress(400)
    assert bar._seek.value() == 400
    bar.set_progress(5000)
    assert bar._seek.value() == 1000
    bar.set_progress(-10)
    assert bar._seek.value() == 0
    assert seeks == []


def test_seek_not_emitted_by_value_changes(qtbot: QtBot) -> None:
    """``seeked`` 只在用户松手时发；程序改值不算拖动。"""

    bar = TransportBar()
    qtbot.addWidget(bar)
    seeks: list[int] = []
    bar.seeked.connect(seeks.append)

    bar._seek.setSliderDown(True)
    bar._seek.setSliderPosition(600)
    bar._seek.setValue(600)
    assert seeks == []


def test_volume_drag_reports_every_step(qtbot: QtBot) -> None:
    bar = TransportBar()
    qtbot.addWidget(bar)
    volumes: list[int] = []
    bar.volume_changed.connect(volumes.append)

    bar._volume.setValue(42)
    assert volumes[-1] == 42


def test_zero_volume_auto_mutes(qtbot: QtBot) -> None:
    bar = TransportBar()
    qtbot.addWidget(bar)
    muted: list[bool] = []
    bar.muted.connect(muted.append)

    bar._volume.setValue(0)
    assert bar.is_muted() is True
    assert muted == [True]
    assert bar._mute.toolTip() == "取消静音"


def test_raising_volume_unmutes(qtbot: QtBot) -> None:
    bar = TransportBar()
    qtbot.addWidget(bar)
    bar._volume.setValue(0)
    assert bar.is_muted() is True

    muted: list[bool] = []
    bar.muted.connect(muted.append)
    bar._volume.setValue(30)
    assert bar.is_muted() is False
    assert muted == [False]
    assert bar._mute.toolTip() == "静音"


def test_mute_button_remembers_last_volume(qtbot: QtBot) -> None:
    bar = TransportBar()
    qtbot.addWidget(bar)
    bar._volume.setValue(65)

    volumes: list[int] = []
    bar.volume_changed.connect(volumes.append)

    bar._mute.click()
    assert bar.is_muted() is True
    assert bar._volume.value() == 0
    assert volumes[-1] == 0

    bar._mute.click()
    assert bar.is_muted() is False
    assert bar._volume.value() == 65
    assert volumes[-1] == 65


def test_set_volume_while_muted_keeps_slider_silent(qtbot: QtBot) -> None:
    """静音期间外部设音量：滑块停在 0、不发信号，记忆值也不被覆盖。"""

    bar = TransportBar()
    qtbot.addWidget(bar)
    bar._volume.setValue(65)
    bar._mute.click()
    volumes: list[int] = []
    bar.volume_changed.connect(volumes.append)

    bar.set_volume(50)
    assert bar._volume.value() == 0
    assert volumes == []

    bar.set_muted(False)
    assert bar._volume.value() == 65


def test_set_volume_zero_while_muted_keeps_last_volume(qtbot: QtBot) -> None:
    """静音时收到 0 不应把记忆音量清掉，取消静音后能回到原音量。"""

    bar = TransportBar()
    qtbot.addWidget(bar)
    bar._volume.setValue(70)
    bar._mute.click()
    bar.set_volume(0)
    bar.set_muted(False)
    assert bar._volume.value() == 70

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QLabel

from views.video_player import VideoPlayer


class VideoPlayerGeometryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def _player_with_overlay(self):
        player = VideoPlayer()
        player.resize(960, 600)
        player.show()
        self._app.processEvents()
        player.set_source_video_size_for_tests(1920, 1080)
        widget = QLabel("overlay")
        widget.resize(100, 50)
        player.add_overlay(widget, "test")
        return player, widget

    def test_source_geometry_survives_preview_resize(self):
        player, _widget = self._player_with_overlay()
        try:
            geometry = {"x": 120, "y": 240, "width": 300, "height": 150}
            player.set_overlay_geometry("test", geometry)

            player.resize(760, 600)
            self._app.processEvents()

            self.assertEqual(player.get_overlay_geometry("test"), geometry)
        finally:
            player.close()
            player.deleteLater()

    def test_scene_projection_uses_current_video_rect(self):
        player, _widget = self._player_with_overlay()
        try:
            geometry = {"x": 120, "y": 240, "width": 300, "height": 150}
            player.set_overlay_geometry("test", geometry)
            proxy = player.get_overlay_proxy("test")
            rect = player.get_video_scene_rect()

            self.assertAlmostEqual(
                proxy.pos().x(),
                rect.left() + geometry["x"] * rect.width() / 1920,
                places=3,
            )
            self.assertAlmostEqual(
                proxy.pos().y(),
                rect.top() + geometry["y"] * rect.height() / 1080,
                places=3,
            )
        finally:
            player.close()
            player.deleteLater()


if __name__ == "__main__":
    unittest.main()

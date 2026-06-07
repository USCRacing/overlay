import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from views.export_dialog import ExportDialog
import utils.theme as T


class ExportDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_reject_while_busy_requests_cancel_without_closing(self):
        dialog = ExportDialog()
        requested = []
        dialog.cancel_requested.connect(lambda: requested.append(True))

        dialog.set_busy(True)
        dialog.reject()

        self.assertEqual(requested, [True])
        self.assertTrue(dialog._busy)

    def test_error_mode_shows_single_close_action(self):
        dialog = ExportDialog()

        dialog.set_error_mode("FFmpeg failed")

        self.assertEqual(dialog.status_label.text(), "FFmpeg failed")
        self.assertEqual(dialog.progress_bar.value(), 0)
        self.assertTrue(dialog.export_button.isHidden())
        self.assertTrue(dialog.cancel_button.isHidden())
        self.assertFalse(dialog.done_button.isHidden())
        self.assertEqual(dialog.done_button.text(), "Close")
        self.assertIn(T.ERROR, dialog.progress_bar.styleSheet())

    def test_success_mode_shows_export_successful_message(self):
        dialog = ExportDialog()

        dialog.set_success_mode("Export successful. Saved to:\noutput.mp4")

        self.assertEqual(dialog.progress_bar.value(), 100)
        self.assertEqual(dialog.status_label.text(), "Export successful. Saved to:\noutput.mp4")
        self.assertTrue(dialog.export_button.isHidden())
        self.assertTrue(dialog.cancel_button.isHidden())
        self.assertFalse(dialog.done_button.isHidden())
        self.assertEqual(dialog.done_button.text(), "Done")
        self.assertIn(T.SUCCESS, dialog.status_label.styleSheet())
        self.assertIn(T.SUCCESS, dialog.progress_bar.styleSheet())

    def test_cancelling_mode_locks_controls_and_prevents_duplicate_cancel(self):
        dialog = ExportDialog()

        dialog.set_busy(True)
        dialog.set_cancelling_mode()

        self.assertTrue(dialog._busy)
        self.assertFalse(dialog.export_button.isEnabled())
        self.assertFalse(dialog.quality_combo.isEnabled())
        self.assertFalse(dialog.path_edit.isEnabled())
        self.assertFalse(dialog.browse_button.isEnabled())
        self.assertFalse(dialog.cancel_button.isEnabled())
        self.assertEqual(dialog.status_label.text(), "Cancelling export...")


if __name__ == "__main__":
    unittest.main()

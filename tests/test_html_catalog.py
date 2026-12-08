import unittest

from PySide6.QtCore import QUrlQuery

from src.html_catalog import HTML_VIEWS, build_obs_source_url


class FallingNotesCatalogTest(unittest.TestCase):
    def setUp(self):
        self.view = next(
            view for view in HTML_VIEWS if view.filename == "iidx_falling_notes.html"
        )

    def test_falling_notes_view_is_in_catalog(self):
        self.assertTrue(self.view.falling_notes_options)
        self.assertEqual((self.view.width, self.view.height), (480, 720))

    def test_view_options_are_added_to_source_url(self):
        source_url = build_obs_source_url(
            self.view,
            8766,
            play_side="2P",
            green_number=573,
            display_period_ms=250,
        )
        query = QUrlQuery(source_url)

        self.assertEqual(source_url.path(), "/iidx_falling_notes.html")
        self.assertEqual(query.queryItemValue("play-side"), "2P")
        self.assertEqual(query.queryItemValue("green-number"), "573")
        self.assertEqual(query.queryItemValue("display-period-ms"), "250")
        self.assertEqual(query.queryItemValue("show-header"), "1")

    def test_falling_notes_defaults_keep_input_history(self):
        query = QUrlQuery(build_obs_source_url(self.view, 8766))

        self.assertEqual(query.queryItemValue("green-number"), "1000")
        self.assertEqual(query.queryItemValue("display-period-ms"), "3000")

    def test_dp_uses_double_width(self):
        source_url = build_obs_source_url(self.view, 8766, play_side="DP")
        query = QUrlQuery(source_url)

        self.assertEqual(query.queryItemValue("play-side"), "DP")
        self.assertEqual(query.queryItemValue("layer-width"), "960")

    def test_thumbnail_follows_play_side(self):
        self.assertEqual(
            self.view.thumbnail_filename_for(True, play_side="1P"),
            "iidx_falling_notes_1p.svg",
        )
        self.assertEqual(
            self.view.thumbnail_filename_for(True, play_side="2P"),
            "iidx_falling_notes_2p.svg",
        )
        self.assertEqual(
            self.view.thumbnail_filename_for(True, play_side="DP"),
            "iidx_falling_notes_dp.svg",
        )

    def test_header_can_be_hidden(self):
        source_url = build_obs_source_url(self.view, 8766, show_header=False)
        query = QUrlQuery(source_url)

        self.assertEqual(query.queryItemValue("show-header"), "0")

    def test_unrelated_view_does_not_receive_falling_notes_options(self):
        view = next(view for view in HTML_VIEWS if view.filename == "iidx_1p.html")
        query = QUrlQuery(build_obs_source_url(view, 8766))

        self.assertFalse(query.hasQueryItem("play-side"))
        self.assertFalse(query.hasQueryItem("green-number"))
        self.assertFalse(query.hasQueryItem("display-period-ms"))


if __name__ == "__main__":
    unittest.main()

"""PR #15 (8f05bcc) の再現テスト。修正後に成立すべき動作を検査する。

tests/test_controller_profiles.py と同じディレクトリに置いて、リポジトリ直下で実行する。
    uv run python -m unittest discover -s tests -p test_pr15_controller_regressions.py -v

PR にある仮想パッドと一時ディレクトリを使う。実機や既存の設定ファイルは不要。
DP の自動選択は、明示的な手動指定がない限り登録済みのペアを優先する想定。
"""
import unittest

if __package__:
    from . import test_controller_profiles as fixtures
else:
    import test_controller_profiles as fixtures


def identity(pad):
    return pad.guid.casefold(), pad.name


def binding(pad, index, button):
    return {
        "controller_guid": pad.guid.casefold(),
        "controller_name": pad.name,
        "controller_id": index,
        "event_type": "button",
        "control_id": button,
    }


def release(pad, index, button):
    return fixtures.pygame.event.Event(
        fixtures.pygame.JOYBUTTONUP, instance_id=pad.instance, joy=index, button=button
    )


def button_outputs(window):
    return [
        (e["controller_side"], e["button"], e["state"])
        for e in window.event_queue.queue
        if e["type"] == "button"
    ]


class ControllerRegressionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 既存のテストを重複実行せず、同じ Qt アプリとテスト用ウィンドウを使う。
        fixtures.ControllerProfilesTest.setUpClass()
        cls.addClassCleanup(fixtures.ControllerProfilesTest.tearDownClass)

    def setUp(self):
        self.f = fixtures.ControllerProfilesTest()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.left = self.f.a
        self.right = self.f.b
        self.extra = fixtures.Pad(31, "Other pad", "eeff")

    def open_with(self, pads, **changes):
        settings = fixtures.Settings()
        for key, value in changes.items():
            setattr(settings, key, value)
        settings.save()
        self.f.devices[:] = pads
        return self.f.open_window()

    def start_twins_and_remove_left(self):
        twin = fixtures.Pad(12, self.left.name, self.left.guid)
        window = self.open_with(
            [self.left, twin],
            controller_profiles={identity(self.left): "iidx_dp"},
            key_config={"iidx_dp": {
                "p1_k1": binding(self.left, 0, 7),
                "p2_k1": binding(twin, 1, 7),
            }},
        )
        self.assertEqual(window.device_slots, (self.left.instance, twin.instance))
        self.f.devices.pop(0)
        window.process_input_batch([fixtures.remove(self.left.instance)])
        self.assertEqual(window.device_slots, (None, twin.instance))
        return window, twin

    def assert_right_only(self, window, pad):
        before = window.today_keys
        window.process_input_batch([
            fixtures.button(pad.instance, 0, 7), release(pad, 0, 7)
        ])
        self.assertEqual(button_outputs(window), [(1, 0, "down"), (1, 0, "up")])
        self.assertEqual(window.today_keys, before + 1)

    def test_single_remaining_twin_does_not_fire_both_mappings(self):
        """同型機の左を抜いた後、右の1打を二重計上しない。"""
        window, twin = self.start_twins_and_remove_left()
        self.assert_right_only(window, twin)

    def test_twin_mapping_preserves_side_after_index_reversal(self):
        """左を挿し直して列挙順が逆になっても右は右のまま。"""
        window, twin = self.start_twins_and_remove_left()
        new_left = fixtures.Pad(15, self.left.name, self.left.guid)
        self.f.devices.append(new_left)
        window.process_input_batch([fixtures.add(1)])
        self.assertEqual(window.device_slots, (new_left.instance, twin.instance))
        self.assert_right_only(window, twin)

    def test_manual_dp_pair_survives_temporary_sdvx(self):
        """手動 DP の2台を接続したまま、登録済み SDVX だけを抜き差しする。"""
        window = self.open_with(
            [self.left, self.right],
            playmode=fixtures.playmode.iidx_dp,
            connected_idx=[0, 1],
            controller_profiles={identity(self.extra): "sdvx"},
        )
        original = (self.left.instance, self.right.instance)
        self.assertEqual(window.device_slots, original)
        self.f.devices.append(self.extra)
        window.process_input_batch([fixtures.add(2)])
        self.assertEqual(window.active_mode, fixtures.playmode.sdvx)
        self.f.devices.pop()
        window.process_input_batch([fixtures.remove(self.extra.instance)])
        self.assertEqual(window.active_mode, fixtures.playmode.iidx_dp)
        window.process_input_batch([fixtures.button(self.right.instance, 1, 2)])
        self.assertEqual(window.device_slots, original)
        self.assertEqual(button_outputs(window), [(1, 2, "down")])

    def test_dp_prefers_registered_pair_over_earlier_unregistered_pad(self):
        """先に列挙された未登録パッドの入力は通さず、DP登録2台を使う。"""
        window = self.open_with(
            [self.extra, self.left, self.right],
            controller_profiles={
                identity(self.left): "iidx_dp", identity(self.right): "iidx_dp"
            },
        )
        window.process_input_batch([
            fixtures.button(self.extra.instance, 0, 1),
            fixtures.button(self.right.instance, 2, 4),
        ])
        self.assertEqual(button_outputs(window), [(1, 4, "down")])

    def test_dp_reconnect_keeps_other_registered_side_with_spare_pad(self):
        """未登録パッドが残っていても左の再接続時に右の登録機を外さない。"""
        window = self.open_with(
            [self.left, self.right, self.extra],
            controller_profiles={
                identity(self.left): "iidx_dp", identity(self.right): "iidx_dp"
            },
        )
        self.assertEqual(window.device_slots, (self.left.instance, self.right.instance))
        self.f.devices.pop(0)
        window.process_input_batch([fixtures.remove(self.left.instance)])
        new_left = fixtures.Pad(14, self.left.name, self.left.guid)
        self.f.devices.append(new_left)
        window.process_input_batch([fixtures.add(2)])
        self.assertEqual(window.device_slots, (new_left.instance, self.right.instance))

    def unplug_manual_mapped_pad(self):
        """手動 SP の主機を残し、個別割当した別パッドを長押し中に切断する。"""
        window = self.open_with(
            [self.left, self.right],
            playmode=fixtures.playmode.iidx_sp,
            connected_idx=[0, None],
            key_config={"iidx_sp": {
                "k1": binding(self.right, 1, 7),
                "scr_up": binding(self.right, 1, 8),
            }},
        )
        window.process_input_batch([
            fixtures.button(self.right.instance, 1, 7),
            fixtures.button(self.right.instance, 1, 8),
        ])
        self.assertEqual(button_outputs(window), [(0, 0, "down")])
        self.assertTrue(window.held_axis_button_events)
        self.f.devices.pop()
        # SDL の仮想機器を外すと、同一バッチで UP 2件の直後に REMOVED が届く。
        window.process_input_batch([
            release(self.right, 1, 7), release(self.right, 1, 8),
            fixtures.remove(self.right.instance),
        ])
        self.assertEqual(window.today_keys, 1)
        self.assertEqual(window.today_others, 1)
        return window

    def test_manual_mapped_pad_removal_releases_key(self):
        """切断した機器で押されていた鍵盤には up が必要。"""
        window = self.unplug_manual_mapped_pad()
        self.assertEqual(button_outputs(window), [(0, 0, "down"), (0, 0, "up")])

    def test_manual_mapped_pad_removal_stops_scratch_repeat(self):
        """切断後にスクラッチの繰り返し送信を続けない。"""
        window = self.unplug_manual_mapped_pad()
        self.assertFalse(window.held_axis_button_events)
        axes = [e for e in window.event_queue.queue if e["type"] == "axis"]
        self.assertEqual(axes[-1]["value"], 0)

    def test_last_registered_device_in_batch_takes_priority(self):
        """SDVX使用中に登録済みSPと未登録機が同時接続されたらSPを選ぶ。"""
        window = self.f.configured(self.left)
        self.assertEqual(window.active_mode, fixtures.playmode.sdvx)
        self.f.devices.extend([self.right, self.extra])
        window.process_input_batch([fixtures.add(1), fixtures.add(2)])
        self.assertEqual(window.active_mode, fixtures.playmode.iidx_sp)
        self.assertEqual(window.device_slots, (self.right.instance, None))


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest

from vaultpass.window_snap import (
    ScreenRect,
    SnapZone,
    WindowSnapManager,
    detect_snap_zone,
    select_monitor,
    target_rect_for_zone,
)

MONITOR = ScreenRect(100, 50, 1600, 1000)


class SnapGeometryTests(unittest.TestCase):
    def test_target_rect_for_all_zones(self):
        expected = {
            SnapZone.LEFT: ScreenRect(100, 50, 800, 1000),
            SnapZone.RIGHT: ScreenRect(900, 50, 800, 1000),
            SnapZone.TOP: ScreenRect(100, 50, 1600, 500),
            SnapZone.BOTTOM: ScreenRect(100, 550, 1600, 500),
            SnapZone.TOP_LEFT: ScreenRect(100, 50, 800, 500),
            SnapZone.TOP_RIGHT: ScreenRect(900, 50, 800, 500),
            SnapZone.BOTTOM_LEFT: ScreenRect(100, 550, 800, 500),
            SnapZone.BOTTOM_RIGHT: ScreenRect(900, 550, 800, 500),
            SnapZone.FULL: MONITOR,
        }
        for zone, target in expected.items():
            with self.subTest(zone=zone):
                self.assertEqual(
                    target_rect_for_zone(MONITOR, zone, 700, 500), target
                )

    def test_odd_monitor_dimensions_have_no_gaps(self):
        monitor = ScreenRect(-1001, -801, 1001, 801)
        left = target_rect_for_zone(monitor, SnapZone.LEFT, 1, 1)
        right = target_rect_for_zone(monitor, SnapZone.RIGHT, 1, 1)
        top = target_rect_for_zone(monitor, SnapZone.TOP, 1, 1)
        bottom = target_rect_for_zone(monitor, SnapZone.BOTTOM, 1, 1)

        self.assertEqual(left.right, right.left)
        self.assertEqual(left.width + right.width, monitor.width)
        self.assertEqual(top.bottom, bottom.top)
        self.assertEqual(top.height + bottom.height, monitor.height)

    def test_detects_all_snap_zones(self):
        cases = [
            (ScreenRect(100, 250, 700, 500), SnapZone.LEFT),
            (ScreenRect(1000, 250, 700, 500), SnapZone.RIGHT),
            (ScreenRect(250, 50, 700, 500), SnapZone.TOP),
            (ScreenRect(550, 50, 700, 500), SnapZone.FULL),
            (ScreenRect(550, 550, 700, 500), SnapZone.BOTTOM),
            (ScreenRect(100, 50, 700, 500), SnapZone.TOP_LEFT),
            (ScreenRect(1000, 50, 700, 500), SnapZone.TOP_RIGHT),
            (ScreenRect(100, 550, 700, 500), SnapZone.BOTTOM_LEFT),
            (ScreenRect(1000, 550, 700, 500), SnapZone.BOTTOM_RIGHT),
        ]
        for window, zone in cases:
            with self.subTest(zone=zone):
                self.assertIs(detect_snap_zone(window, MONITOR, 36), zone)

    def test_threshold_is_inclusive(self):
        at_threshold = ScreenRect(MONITOR.left + 36, 250, 700, 500)
        outside_threshold = ScreenRect(MONITOR.left + 37, 250, 700, 500)
        self.assertIs(
            detect_snap_zone(at_threshold, MONITOR, 36), SnapZone.LEFT
        )
        self.assertIsNone(detect_snap_zone(outside_threshold, MONITOR, 36))

    def test_far_outside_monitor_does_not_snap(self):
        window = ScreenRect(MONITOR.left - 37, 250, 700, 500)
        self.assertIsNone(detect_snap_zone(window, MONITOR, 36))

    def test_corner_takes_precedence_over_single_edges(self):
        window = ScreenRect(MONITOR.left, MONITOR.top, 700, 500)
        self.assertIs(
            detect_snap_zone(window, MONITOR, 36), SnapZone.TOP_LEFT
        )

    def test_constraints_reject_invalid_halves_but_allow_full_screen(self):
        monitor = ScreenRect(0, 0, 1200, 900)
        for zone in SnapZone:
            with self.subTest(zone=zone):
                target = target_rect_for_zone(monitor, zone, 700, 500)
                if zone is SnapZone.FULL:
                    self.assertEqual(target, monitor)
                else:
                    self.assertIsNone(target)

    def test_exact_minimum_half_sizes_are_valid(self):
        monitor = ScreenRect(0, 0, 1400, 1000)
        self.assertIsNotNone(
            target_rect_for_zone(monitor, SnapZone.TOP_LEFT, 700, 500)
        )
        self.assertIsNotNone(
            target_rect_for_zone(monitor, SnapZone.BOTTOM_RIGHT, 700, 500)
        )

    def test_selects_monitor_by_overlap_with_negative_coordinates(self):
        monitors = [
            ScreenRect(-1920, 0, 1920, 1080),
            ScreenRect(0, 0, 2560, 1440),
        ]
        self.assertEqual(
            select_monitor(ScreenRect(-1900, 100, 900, 650), monitors), 0
        )
        self.assertEqual(
            select_monitor(ScreenRect(1800, 100, 900, 650), monitors), 1
        )

    def test_offscreen_window_selects_nearest_monitor(self):
        monitors = [
            ScreenRect(0, 0, 1920, 1080),
            ScreenRect(1920, 0, 1920, 1080),
        ]
        self.assertEqual(
            select_monitor(ScreenRect(4100, 100, 700, 500), monitors), 1
        )

    def test_selects_vertically_stacked_monitor(self):
        monitors = [
            ScreenRect(0, -1200, 1920, 1200),
            ScreenRect(0, 0, 1920, 1080),
        ]
        window = ScreenRect(100, -1100, 700, 500)
        self.assertEqual(select_monitor(window, monitors), 0)
        self.assertIs(
            detect_snap_zone(
                ScreenRect(100, -1200, 700, 500), monitors[0], 36
            ),
            SnapZone.TOP,
        )

    def test_empty_monitor_list_is_a_safe_no_op(self):
        self.assertIsNone(select_monitor(ScreenRect(0, 0, 700, 500), []))
        manager = WindowSnapManager(700, 500, settle_delay=0)
        self.assertIsNone(
            manager.on_window_moved(ScreenRect(0, 0, 700, 500), [])
        )
        self.assertIsNone(manager.poll())

    def test_preferred_monitor_breaks_overlap_tie(self):
        monitors = [
            ScreenRect(0, 0, 1000, 1000),
            ScreenRect(1000, 0, 1000, 1000),
        ]
        window = ScreenRect(500, 100, 1000, 500)
        self.assertEqual(
            select_monitor(window, monitors, preferred_index=1), 1
        )

    def test_invalid_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            WindowSnapManager(700, 500, threshold=-1)
        with self.assertRaises(ValueError):
            detect_snap_zone(ScreenRect(0, 0, 1, 1), MONITOR, -1)


class SnapManagerTests(unittest.TestCase):
    def test_debounces_and_latches_same_zone(self):
        now = [0.0]
        manager = WindowSnapManager(
            700, 500, threshold=36, settle_delay=0.14, clock=lambda: now[0]
        )
        window = ScreenRect(MONITOR.left, 250, 700, 500)

        self.assertIsNotNone(manager.on_window_moved(window, [MONITOR]))
        self.assertIsNone(manager.poll())
        now[0] = 0.14
        self.assertIs(manager.poll().zone, SnapZone.LEFT)
        self.assertIsNone(manager.on_window_moved(window, [MONITOR]))
        self.assertIsNone(manager.poll())

    def test_rearms_only_after_hysteresis_boundary(self):
        manager = WindowSnapManager(
            700, 500, threshold=36, settle_delay=0, hysteresis=12
        )
        edge = ScreenRect(MONITOR.left, 250, 700, 500)
        manager.on_window_moved(edge, [MONITOR])
        self.assertIsNotNone(manager.poll())

        within_hysteresis = ScreenRect(MONITOR.left + 40, 250, 700, 500)
        self.assertIsNone(manager.on_window_moved(within_hysteresis, [MONITOR]))
        self.assertIsNone(manager.on_window_moved(edge, [MONITOR]))

        rearmed = ScreenRect(MONITOR.left + 49, 250, 700, 500)
        self.assertIsNone(manager.on_window_moved(rearmed, [MONITOR]))
        self.assertIsNotNone(manager.on_window_moved(edge, [MONITOR]))
        self.assertIsNotNone(manager.poll())

    def test_skips_invalid_candidate(self):
        manager = WindowSnapManager(700, 500, settle_delay=0)
        monitor = ScreenRect(0, 0, 1200, 900)
        window = ScreenRect(0, 200, 700, 500)
        self.assertIsNone(manager.on_window_moved(window, [monitor]))
        self.assertIsNone(manager.poll())

    def test_failed_application_can_release_latch_for_retry(self):
        manager = WindowSnapManager(700, 500, settle_delay=0)
        window = ScreenRect(MONITOR.left, 250, 700, 500)
        manager.on_window_moved(window, [MONITOR])
        self.assertIsNotNone(manager.poll())
        self.assertIsNone(manager.on_window_moved(window, [MONITOR]))

        manager.release_latch()
        self.assertIsNotNone(manager.on_window_moved(window, [MONITOR]))


if __name__ == "__main__":
    unittest.main()

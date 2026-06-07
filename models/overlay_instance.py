from PyQt6.QtGui import QColor

import utils.theme as T


class OverlayInstance:
    def __init__(self, key, overlay_type, title, widget):
        if overlay_type == "ferrari":
            overlay_type = "gauge"
            title = "Gauge Overlay" if title == "Ferrari Gauge" else title
            key = "gauge" if key == "ferrari" else key

        self.key = key
        self.type = overlay_type
        self.title = title
        self.widget = widget
        self.enabled = True

        self.channel = None
        self.channel_y = None

        self.text_format = "{value}"
        self.text_title = ""
        self.text_color = QColor(T.TEXT_ON_ACCENT)
        self.text_size = 16
        self.text_title_size = 16
        self.text_title_size_overridden = False
        self.text_show_graph = True
        self.text_graph_min = 0.0
        self.text_graph_max = 100.0
        self.text_graph_line_color = QColor(T.ACCENT)
        self.text_graph_show_minor = False
        self.text_graph_minor_interval = 10.0
        self.text_history_seconds = 4.0
        self.text_graph_range_channel = None

        self.bar_orientation = "vertical"
        self.bar_min = 0.0
        self.bar_max = 100.0
        self.bar_color = QColor(T.INSTRUMENT_BAR_DEFAULT)
        self.bar_label = ""
        self.bar_show_value = True
        self.bar_value_format = "{value:.0f}%"
        self.bar_width = 90
        self.bar_height = 110
        self.bar_size_overridden = False

        self.logo_path = ""
        self.logo_width = 180
        self.logo_height = 100

        self.input_hud_throttle_channel = None
        self.input_hud_brake_channel = None
        self.input_hud_steering_channel = None
        self.input_hud_history_seconds = 4.0
        self.input_hud_steering_degrees_range = 450.0

        self.gg_max = 2.0
        self.gg_show_axes = True
        self.gg_x_title = "Long G"
        self.gg_y_title = "Lat G"
        self.gg_tail_seconds = 3.0
        self.gg_major_tick = 1.0
        self.gg_minor_tick = 0.5
        self.gg_x_transform = "x"
        self.gg_y_transform = "x"

        self.gps_window_before = 10.0
        self.gps_window_after = 10.0
        self.gps_arrow_size = 70
        self.gps_speedometer_size = 100
        self.gps_speed_label = "km/h"

        self.gauge_speed_unit_text = "km/h"
        self.gauge_rpm_label_text = "RPM \u00d7 100"
        self.gauge_min_rpm = 0
        self.gauge_max_rpm = 12000
        self.gauge_minor_tick_rpm = 250
        self.gauge_major_tick_rpm = 1000
        self.gauge_label_divisor = 1000
        self.gauge_shift_lights_enabled = True
        self.gauge_shift_start_rpm = 7000
        self.gauge_shift_end_rpm = 10000
        self.gauge_shift_yellow_color = QColor(T.INSTRUMENT_SHIFT_YELLOW)
        self.gauge_shift_orange_color = QColor(T.INSTRUMENT_SHIFT_ORANGE)
        self.gauge_shift_red_color = QColor(T.INSTRUMENT_SHIFT_RED)

        self.background_override = False
        self.background_color = QColor(235, 235, 235)
        self.background_opacity = 0.35

        self.default_anchor = "top_left"
        self.default_padding = (20, 20)
        self.default_relative_to = None
        self.default_relative_align = "left"
        self.default_channel_key = None
        self.default_channel_y_key = None
        self.logo_asset_id = None

    def apply_background(self, color, opacity):
        if hasattr(self.widget, "set_background"):
            self.widget.set_background(color, opacity)

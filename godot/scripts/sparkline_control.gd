extends Control
class_name SparklineControl

## Lightweight live telemetry sparkline rendered via CanvasItem _draw().

var values: PackedFloat32Array = PackedFloat32Array()
var max_points: int = 36
var line_color: Color = Color("#00D2FF")
var fill_color: Color = Color(0.0, 0.82, 1.0, 0.16)
var grid_color: Color = Color(1, 1, 1, 0.08)


func _ready() -> void:
	custom_minimum_size = Vector2(120, 48)
	for i in range(max_points):
		values.append(25.0 + randf() * 35.0)


func push_sample(v: float) -> void:
	values.append(clampf(v, 0.0, 100.0))
	while values.size() > max_points:
		values.remove_at(0)
	queue_redraw()


func set_accent(color: Color) -> void:
	line_color = color
	fill_color = Color(color.r, color.g, color.b, 0.18)
	queue_redraw()


func _draw() -> void:
	var w := size.x
	var h := size.y
	if w <= 4.0 or h <= 4.0:
		return

	# Subtle background grid
	for i in range(1, 4):
		var gy := h * (float(i) / 4.0)
		draw_line(Vector2(0, gy), Vector2(w, gy), grid_color, 1.0)

	if values.size() < 2:
		return

	var pts := PackedVector2Array()
	var poly := PackedVector2Array()
	var step_x := w / float(max_points - 1)
	poly.append(Vector2(0, h))
	for i in range(values.size()):
		var x := float(i) * step_x
		var y := h - (values[i] / 100.0) * (h - 6.0) - 3.0
		pts.append(Vector2(x, y))
		poly.append(Vector2(x, y))
	poly.append(Vector2(pts[pts.size() - 1].x, h))

	draw_colored_polygon(poly, fill_color)
	draw_polyline(pts, line_color, 2.2, true)
	var last := pts[pts.size() - 1]
	draw_circle(last, 3.8, line_color)
	draw_circle(last, 1.6, Color.WHITE)

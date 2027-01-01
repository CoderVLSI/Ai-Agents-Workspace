extends StaticBody3D
class_name OfficeFloor

## Simple floor footprints keep movement independent of decorative GLB geometry.
const INSPECT_RADIUS := 1.6
var _seats: Dictionary = {}


func _ready() -> void:
	# Glass walls, hub wall and the open front edge of the cutaway.
	_box(Vector3(-5.7, 0, 0), 0.2, 10.0)
	_box(Vector3(5.7, 0, 0), 0.2, 10.0)
	_box(Vector3(0, 0, -4.35), 12.0, 0.2)
	_box(Vector3(0, 0, 5.1), 12.0, 0.2)

	# Rack, credenza, plants and side tables from blender/scripts/office_props.py.
	_box(Vector3(-3.82, 0, -3.88), 0.78, 0.75)
	_box(Vector3(3.9, 0, -4.16), 1.28, 0.46)
	_round(Vector3(-5.02, 0, -3.85), 0.42)
	_round(Vector3(4.86, 0, -3.74), 0.38)
	_round(Vector3(5.12, 0, 0.15), 0.29)
	_round(Vector3(-4.95, 0, 1.85), 0.27)
	_round(Vector3(4.95, 0, 1.65), 0.27)


func add_station(id: String, anchor: Node3D, seat_offset: Vector3) -> void:
	var seat := to_local(anchor.to_global(seat_offset))
	_seats[id] = seat
	_box(to_local(anchor.global_position), 1.78, 0.80, anchor.rotation.y)
	_round(seat, 0.39)


func nearby_agent(player_position: Vector3) -> String:
	var nearest := ""
	var best := INSPECT_RADIUS * INSPECT_RADIUS
	var local_position := to_local(player_position)
	for id in _seats:
		var distance := local_position.distance_squared_to(_seats[id])
		if distance < best:
			nearest = id
			best = distance
	return nearest


func _box(center: Vector3, width: float, depth: float, yaw := 0.0) -> void:
	var shape := BoxShape3D.new()
	shape.size = Vector3(width, 2.0, depth)
	_add_shape(center, shape, yaw)


func _round(center: Vector3, radius: float) -> void:
	var shape := CylinderShape3D.new()
	shape.radius = radius
	shape.height = 2.0
	_add_shape(center, shape, 0.0)


func _add_shape(center: Vector3, shape: Shape3D, yaw: float) -> void:
	var collider := CollisionShape3D.new()
	collider.shape = shape
	collider.position = center + Vector3.UP
	collider.rotation.y = yaw
	add_child(collider)

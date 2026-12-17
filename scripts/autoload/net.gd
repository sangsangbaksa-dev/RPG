extends Node
## Session setup. Solo play uses Godot's default OfflineMultiplayerPeer, so the
## same server-authoritative code path runs in every mode.

signal session_started
signal session_failed(reason: String)
signal peer_joined(id: int)
signal peer_left(id: int)
signal disconnected

const PORT := 7777
const MAX_PLAYERS := 4
const PLAYER_COLORS := [Color("ffffff"), Color("ff7aa8"), Color("7af0ff"), Color("ffd36b")]

var mode := "solo"  # solo | host | client
## peer id -> slot (0..3); server-owned, mirrored to clients.
var slots: Dictionary = {}
var player_name := "Courier"

func _ready() -> void:
	multiplayer.peer_connected.connect(_on_peer_connected)
	multiplayer.peer_disconnected.connect(_on_peer_disconnected)
	multiplayer.connected_to_server.connect(func(): session_started.emit())
	multiplayer.connection_failed.connect(func(): _fail("서버에 연결하지 못했어."))
	multiplayer.server_disconnected.connect(_on_server_gone)

func start_solo() -> void:
	close()
	mode = "solo"
	slots = {1: 0}
	session_started.emit()

func host(port := PORT) -> void:
	close()
	var peer := ENetMultiplayerPeer.new()
	var err := peer.create_server(port, MAX_PLAYERS - 1)
	if err != OK:
		_fail("포트 %d를 열 수 없어 (%s)." % [port, error_string(err)])
		return
	multiplayer.multiplayer_peer = peer
	mode = "host"
	slots = {1: 0}
	session_started.emit()

func join(address: String, port := PORT) -> void:
	close()
	var peer := ENetMultiplayerPeer.new()
	var err := peer.create_client(address.strip_edges(), port)
	if err != OK:
		_fail("주소를 확인해줘 (%s)." % error_string(err))
		return
	multiplayer.multiplayer_peer = peer
	mode = "client"

func close() -> void:
	if multiplayer.multiplayer_peer is ENetMultiplayerPeer:
		multiplayer.multiplayer_peer.close()
	multiplayer.multiplayer_peer = OfflineMultiplayerPeer.new()
	slots = {}

func is_online() -> bool:
	return mode != "solo"

func slot_of(id: int) -> int:
	return slots.get(id, 0)

func _on_peer_connected(id: int) -> void:
	if not multiplayer.is_server():
		return
	var used := slots.values()
	for i in MAX_PLAYERS:
		if i not in used:
			slots[id] = i
			break
	rpc("_sync_slots", slots)
	peer_joined.emit(id)

func _on_peer_disconnected(id: int) -> void:
	slots.erase(id)
	if multiplayer.is_server():
		rpc("_sync_slots", slots)
	peer_left.emit(id)

@rpc("authority", "reliable")
func _sync_slots(s: Dictionary) -> void:
	slots = s

func _on_server_gone() -> void:
	close()
	mode = "solo"
	disconnected.emit()

func _fail(reason: String) -> void:
	close()
	mode = "solo"
	session_failed.emit(reason)

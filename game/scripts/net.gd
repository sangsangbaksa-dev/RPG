extends Node
# LAN 온라인 협동. 호스트가 모든 계산을 하고, 손님은 입력만 보낸다.

const PORT := 24100
signal joined
signal failed(text: String)
signal peer_left

var world: Node = null
var peer: ENetMultiplayerPeer

func host() -> bool:
	peer = ENetMultiplayerPeer.new()
	if peer.create_server(PORT, 1) != OK:
		failed.emit("포트 %d 를 열지 못했다." % PORT)
		return false
	multiplayer.multiplayer_peer = peer
	multiplayer.peer_connected.connect(func(_id): G.toast.emit("2P가 들어왔다."))
	multiplayer.peer_disconnected.connect(func(_id): peer_left.emit())
	G.online = true
	return true

func join(ip: String) -> void:
	peer = ENetMultiplayerPeer.new()
	if peer.create_client(ip, PORT) != OK:
		failed.emit("주소가 이상하다.")
		return
	multiplayer.multiplayer_peer = peer
	multiplayer.connected_to_server.connect(func(): joined.emit(), CONNECT_ONE_SHOT)
	multiplayer.connection_failed.connect(func(): failed.emit("연결하지 못했다."), CONNECT_ONE_SHOT)
	multiplayer.server_disconnected.connect(func(): peer_left.emit(), CONNECT_ONE_SHOT)
	G.online = true

func close() -> void:
	if multiplayer.multiplayer_peer:
		multiplayer.multiplayer_peer.close()
	multiplayer.multiplayer_peer = null
	G.online = false

func send_snapshot(s: Dictionary) -> void:
	if multiplayer.get_peers().is_empty():
		return
	s["g"] = {"lv": G.level, "xp": G.xp, "cr": G.credits, "flags": G.flags, "quests": G.quests,
		"inv": G.inventory, "w": G.weapon, "gun": G.gun, "ar": G.armor}
	_snap.rpc(s)

func send_input(inp: Dictionary) -> void:
	_net_input.rpc_id(1, inp)

func send_ui_text(text: String) -> void:
	if G.online and multiplayer.is_server() and not multiplayer.get_peers().is_empty():
		_ui_text.rpc(text)

@rpc("authority", "call_remote", "unreliable_ordered")
func _snap(s: Dictionary) -> void:
	if world == null:
		return
	var g: Dictionary = s.get("g", {})
	G.level = int(g.get("lv", 1)); G.xp = int(g.get("xp", 0)); G.credits = int(g.get("cr", 0))
	G.flags = g.get("flags", {}); G.quests = g.get("quests", {}); G.inventory = g.get("inv", {})
	G.weapon = str(g.get("w", "")); G.gun = str(g.get("gun", "")); G.armor = str(g.get("ar", ""))
	world.apply_snapshot(s)
	G.state_changed.emit()

@rpc("any_peer", "call_remote", "unreliable_ordered")
func _net_input(inp: Dictionary) -> void:
	if world and multiplayer.is_server():
		world.apply_remote_input(inp)

@rpc("authority", "call_remote", "reliable")
func _ui_text(text: String) -> void:
	G.toast.emit(text)

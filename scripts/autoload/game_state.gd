extends Node
## Shared party state. The server (or the solo game, which is its own server)
## owns it; clients ask for changes over RPC and receive full snapshots back.
## Keep the snapshot small: it is resent on every change.

signal changed
signal flag_set(key: String)
signal quest_updated(id: String)
signal toast(text: String)

const SAVE_PATH := "user://save.json"
const LEVEL_XP := [0, 60, 150, 280, 450, 680, 960, 1300, 1700, 2200, 2800, 3500]

var s: Dictionary = {}

func _ready() -> void:
	reset()

func reset() -> void:
	s = {
		"map": "ch1_market", "spawn": "", "chapter": 1,
		"flags": {}, "inventory": {"medkit": 2}, "credits": 30,
		"xp": 0, "level": 1, "implants": [],
		"weapon": "pulse_pistol", "melee": "shock_baton",
		"quests": {}, "playtime": 0.0,
	}

func is_auth() -> bool:
	return multiplayer.multiplayer_peer == null or multiplayer.is_server()

func _process(delta: float) -> void:
	if is_auth():
		s.playtime += delta

# ---------- queries (any peer) ----------
func flag(key: String) -> bool:
	return s.flags.get(key, false)

func count(item: String) -> int:
	return s.inventory.get(item, 0)

func has_implant(id: String) -> bool:
	return id in s.implants

func max_hp() -> int:
	return 60 + (s.level - 1) * 8 + (25 if has_implant("dermal_plating") else 0)

func damage_mult() -> float:
	return 1.0 + (s.level - 1) * 0.06 + (0.2 if has_implant("neural_overclock") else 0.0)

## A requirement string: "flag", "!flag", "item:keycard", "quest:id:done".
func check(req: String) -> bool:
	if req.is_empty():
		return true
	for part in req.split(",", false):
		var neg := part.begins_with("!")
		var p := part.trim_prefix("!")
		var ok: bool
		if p.begins_with("item:"):
			ok = count(p.substr(5)) > 0
		elif p.begins_with("quest:"):
			var bits := p.split(":")
			var q: Dictionary = s.quests.get(bits[1], {})
			ok = q.get("done", false) if bits.size() > 2 and bits[2] == "done" else not q.is_empty()
		else:
			ok = flag(p)
		if ok == neg:
			return false
	return true

# ---------- mutations (routed to server) ----------
func set_flag(key: String, value := true) -> void:
	_ask("_set_flag", [key, value])

func add_item(id: String, n := 1) -> void:
	_ask("_add_item", [id, n])

func add_credits(n: int) -> void:
	_ask("_add_credits", [n])

func add_xp(n: int) -> void:
	_ask("_add_xp", [n])

func start_quest(id: String) -> void:
	_ask("_start_quest", [id])

func buy(entry_id: String) -> void:
	_ask("_buy", [entry_id])

func set_weapon(slot: String, id: String) -> void:
	_ask("_set_weapon", [slot, id])

## Gameplay events feed quest objectives: ("kill", "drone"), ("talk", "mechanic"),
## ("reach", "ch2_undercity"), ("collect", "data_shard"), ("hack", "term_id").
func event(kind: String, target: String) -> void:
	_ask("_event", [kind, target])

func _ask(method: String, args: Array) -> void:
	if is_auth():
		callv(method, args)
		_broadcast()
	else:
		rpc_id(1, "_remote", method, args)

const _ALLOWED := ["_set_flag", "_add_item", "_add_credits", "_add_xp", "_start_quest",
	"_buy", "_set_weapon", "_event"]

@rpc("any_peer", "reliable")
func _remote(method: String, args: Array) -> void:
	if not multiplayer.is_server() or method not in _ALLOWED:
		return
	callv(method, args)
	_broadcast()

func _broadcast() -> void:
	changed.emit()
	if multiplayer.multiplayer_peer != null and multiplayer.is_server() and multiplayer.get_peers().size() > 0:
		rpc("_receive", s)

@rpc("authority", "reliable")
func _receive(snapshot: Dictionary) -> void:
	var old_flags: Dictionary = s.get("flags", {})
	s = snapshot
	for k in s.flags:
		if not old_flags.has(k):
			flag_set.emit(k)
	changed.emit()

@rpc("authority", "reliable", "call_local")
func notify(text: String) -> void:
	toast.emit(text)

func _say(text: String) -> void:
	if multiplayer.multiplayer_peer != null and multiplayer.get_peers().size() > 0:
		rpc("notify", text)
	else:
		toast.emit(text)

# ---------- server-side implementations ----------
func _set_flag(key: String, value: bool) -> void:
	if value:
		s.flags[key] = true
	else:
		s.flags.erase(key)
	flag_set.emit(key)

func _add_item(id: String, n: int) -> void:
	s.inventory[id] = max(0, count(id) + n)
	if s.inventory[id] == 0:
		s.inventory.erase(id)
	if n > 0:
		_say("+%d %s" % [n, Db.items.get(id, {}).get("name", id)])
		_event("collect", id)

func _add_credits(n: int) -> void:
	s.credits = max(0, s.credits + n)

func _add_xp(n: int) -> void:
	s.xp += n
	while s.level < LEVEL_XP.size() and s.xp >= LEVEL_XP[s.level]:
		s.level += 1
		_say("레벨 업! Lv.%d" % s.level)

func _set_weapon(slot: String, id: String) -> void:
	if slot in ["weapon", "melee"] and (count(id) > 0 or id in ["pulse_pistol", "shock_baton"]):
		s[slot] = id

func _buy(entry_id: String) -> void:
	for e in Db.shop:
		if e.id != entry_id or not check(e.get("requires", "")):
			continue
		if s.credits < e.price:
			_say("크레딧이 부족해.")
			return
		if e.get("kind") == "implant":
			if has_implant(e.id):
				return
			s.implants.append(e.id)
		else:
			s.inventory[e.id] = count(e.id) + 1
		s.credits -= e.price
		_say("구매: " + e.name)
		return

func _start_quest(id: String) -> void:
	if s.quests.has(id) or not Db.quests.has(id):
		return
	s.quests[id] = {"step": 0, "progress": 0, "done": false}
	_say("새 의뢰: " + Db.quests[id].title)
	quest_updated.emit(id)

func _event(kind: String, target: String) -> void:
	for id in s.quests.keys():
		var q: Dictionary = s.quests[id]
		if q.done:
			continue
		var steps: Array = Db.quests[id].steps
		var step: Dictionary = steps[q.step]
		if step.type != kind or (step.get("target", "") != target and step.get("target", "") != "*"):
			continue
		q.progress += 1
		if q.progress >= int(step.get("count", 1)):
			q.step += 1
			q.progress = 0
			if q.step >= steps.size():
				_complete_quest(id)
		quest_updated.emit(id)

func _complete_quest(id: String) -> void:
	var def: Dictionary = Db.quests[id]
	s.quests[id].done = true
	s.quests[id].step = def.steps.size() - 1
	var r: Dictionary = def.get("reward", {})
	s.credits += int(r.get("credits", 0))
	if r.has("flag"):
		s.flags[r.flag] = true
		flag_set.emit(r.flag)
	for item in r.get("items", {}):
		s.inventory[item] = count(item) + int(r.items[item])
	_say("의뢰 완료: " + def.title)
	_add_xp(int(r.get("xp", 0)))
	if def.has("next"):
		_start_quest(def.next)

# ---------- save / load (server or solo only) ----------
func save() -> void:
	if not is_auth():
		return
	var f := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(s))

func has_save() -> bool:
	return FileAccess.file_exists(SAVE_PATH)

func load_save() -> bool:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(SAVE_PATH))
	if typeof(data) != TYPE_DICTIONARY:
		return false
	reset()
	s.merge(data, true)
	# JSON turns ints into floats; normalise the ones used as counters.
	for k in ["level", "xp", "credits", "chapter"]:
		s[k] = int(s[k])
	for k in s.inventory:
		s.inventory[k] = int(s.inventory[k])
	for q in s.quests.values():
		q.step = int(q.step)
		q.progress = int(q.progress)
	return true

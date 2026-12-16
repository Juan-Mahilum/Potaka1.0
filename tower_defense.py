import json
import math
import os
import random
import tkinter as tk

CELL = 40
COLS, ROWS = 20, 12
W, H = COLS * CELL, ROWS * CELL
BAR = 100
SAVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")

CHAPTERS = [  # pangalan, level, waves, kuwento
    ("Sumpa ng Itim na Gubat", "Easy", 10, "Nagising ang mga anino. Walang ligtas sa dilim."),
    ("Poot ng Bakal na Bundok", "Normal", 15, "Yumayanig ang lupa sa martsa ng mga higanteng bato."),
    ("Huling Hatol ng Dragon", "Hard", 20, "Nag-aapoy ang langit. Ikaw na lang ang natitira."),
]
# pangalan sa shop: presyo sa gems (ang wala rito ay libre)
SHOP = {"Sniper": 40, "Poison": 60, "Knight": 120, "Wizard": 250}
ACHIEVEMENTS = [  # pangalan, stat, target, gantimpalang gems
    ("Unang Dugo", "kills", 1, 10), ("Mangangaso (100 kills)", "kills", 100, 30),
    ("Halimaw Slayer (1000 kills)", "kills", 1000, 100), ("Dragon Slayer", "bosses", 1, 40),
    ("Matibay (wave 10)", "best", 10, 40), ("Bayani (tapos ang story)", "chapter", 3, 150),
]

# layo ng bawat liko: mas maraming liko = mas mahaba ang daan = mas madali
LEVELS = {"Easy": (2, 3), "Normal": (3, 4), "Hard": (5, 6)}


def random_path(gap):
    col, row = random.randint(2, 4), random.randrange(1, ROWS - 1)
    points = [(-1, row), (col, row)]
    while True:
        row = random.choice([r for r in range(1, ROWS - 1) if abs(r - row) >= 4])
        points.append((col, row))
        col += random.randint(*gap)
        if col > COLS - 3:
            points.append((COLS, row))
            return points
        points.append((col, row))


START = {"Easy": (250, 25), "Normal": (200, 20), "Hard": (180, 10)}  # pera, buhay

# cooldown at slow = bilang ng frames
TOWERS = {
    "1": dict(name="Archer", cost=50, range=105, damage=12, cooldown=16, color="#f59e0b"),
    "2": dict(name="Sniper", cost=120, range=230, damage=70, cooldown=55, color="#a855f7"),
    "3": dict(name="Ice", cost=80, range=95, damage=5, cooldown=24, color="#22d3ee", slow=70),
    "4": dict(name="Cannon", cost=140, range=110, damage=35, cooldown=45, color="#ef4444", splash=60),
    "5": dict(name="Poison", cost=100, range=100, damage=4, cooldown=30, color="#84cc16", poison=90),
    "6": dict(name="Knight", cost=200, range=80, damage=45, cooldown=20, color="#60a5fa", splash=40),
    "7": dict(name="Wizard", cost=300, range=150, damage=50, cooldown=30, color="#67e8f9"),
}

ENEMIES = {
    # hp at speed ay multiplier
    "normal": dict(hp=1.0, speed=1.0, reward=8, size=12, color="#dc2626", armor=0, damage=1),
    "fast": dict(hp=0.6, speed=1.8, reward=9, size=9, color="#facc15", armor=0, damage=1),
    "tank": dict(hp=2.8, speed=0.6, reward=18, size=15, color="#7c2d12", armor=0, damage=2),
    "armored": dict(hp=1.5, speed=0.8, reward=15, size=13, color="#64748b", armor=5, damage=2),
    "boss": dict(hp=14, speed=0.5, reward=120, size=19, color="#581c87", armor=4, damage=10),
}


ABILITIES = {"Archer": "Arrow Rain", "Sniper": "Headshot", "Ice": "Freeze",
             "Cannon": "Mega Bomb", "Poison": "Toxic Cloud",
             "Knight": "Earth Slam", "Wizard": "Lightning"}
MONSTERS = {"normal": "Goblin", "fast": "Werewolf", "tank": "Ogre",
            "armored": "Golem", "boss": "DRAGON BOSS"}
RECHARGE = 450  # frames bago magamit ulit ang ability


def center(col, row):
    return col * CELL + CELL / 2, row * CELL + CELL / 2


class Enemy:
    def __init__(self, kind, wave, path):
        self.kind, self.path = kind, path
        self.stats = ENEMIES[kind]
        self.x, self.y = center(*path[0])
        self.max_hp = self.hp = (40 + wave * 16 + wave ** 2 * 3) * self.stats["hp"]
        self.speed = min(1.4 + wave * 0.05, 2.4) * self.stats["speed"]
        self.target = 1
        self.travelled = 0
        self.slow = self.poison = self.poison_damage = 0
        self.escaped = False
        self.freeze = self.age = 0

    def hit(self, damage):
        self.hp -= max(1, damage - self.stats["armor"])

    def move(self):
        if self.freeze:
            self.freeze -= 1
            step = 0
        else:
            self.age += 1
            step = self.speed
        if self.kind == "normal" and self.hp < self.max_hp / 2:
            step *= 1.4  # Goblin: nagpa-panic
        if self.kind == "fast" and self.age % 90 > 70:
            step *= 2.2  # Werewolf: sugod
        if self.kind == "tank" and self.age % 30 == 29:
            self.hp = min(self.max_hp, self.hp + self.max_hp * 0.04)  # Ogre: regen
        if self.slow:
            step *= 0.5
            self.slow -= 1
        if self.poison:
            self.poison -= 1
            if self.poison % 10 == 0:
                self.hp -= self.poison_damage  # tumatagos sa armor
        tx, ty = center(*self.path[self.target])
        dist = math.hypot(tx - self.x, ty - self.y)
        self.travelled += min(step, dist)
        if dist <= step:
            self.x, self.y = tx, ty
            self.target += 1
            self.escaped = self.target >= len(self.path)
        else:
            self.x += (tx - self.x) / dist * step
            self.y += (ty - self.y) / dist * step


class Tower:
    def __init__(self, col, row, kind):
        self.x, self.y = center(col, row)
        self.stats = dict(TOWERS[kind])
        self.level = 1
        self.spent = self.stats["cost"]
        self.timer = self.kills = 0
        self.angle = -math.pi / 2
        self.stun = self.charge = 0

    def upgrade_cost(self):
        return int(self.stats["cost"] * 0.8 * self.level)

    def upgrade(self):
        self.spent += self.upgrade_cost()
        self.level += 1
        self.stats["damage"] = int(self.stats["damage"] * 1.5) + 1
        self.stats["range"] += 12
        self.stats["cooldown"] = int(self.stats["cooldown"] * 0.9)


class Game:
    def __init__(self, root):
        self.root = root
        root.title("Tower Defense: Depensa ng Kaharian")
        root.resizable(False, False)
        self.canvas = tk.Canvas(root, width=W, height=H + BAR, bg="#1c1410", highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.left_click)
        self.canvas.bind("<Button-2>", self.right_click)
        self.canvas.bind("<Button-3>", self.right_click)
        self.canvas.bind("<Motion>", lambda e: setattr(self, "mouse", (e.x, e.y)))
        root.bind("<Key>", self.key_press)
        self.profile = dict(name="Bayani", gems=0, games=0, kills=0, bosses=0, best=0,
                            chapter=0, owned=[], done=[])
        try:
            with open(SAVE, encoding="utf-8") as f:
                self.profile.update(json.load(f))
        except (OSError, ValueError):
            pass  # bagong player
        self.mouse, self.buttons, self.note = (0, 0), [], ""
        self.state = "name"
        if self.profile["name"] == "Bayani":
            self.profile["name"] = ""
        self.loop()

    def save(self):
        try:
            with open(SAVE, "w", encoding="utf-8") as f:
                json.dump(self.profile, f)
        except OSError:
            self.note = "Hindi ma-save ang progress"

    def go(self, state):
        self.state, self.note = state, ""
        self.save()

    def owns(self, name):
        return name not in SHOP or name in self.profile["owned"]

    def buy(self, name):
        p = self.profile
        if self.owns(name):
            return
        if p["gems"] < SHOP[name]:
            self.note = "Kulang ang gems. Maglaro muna!"
            return
        p["gems"] -= SHOP[name]
        p["owned"].append(name)
        self.note = f"Nabili mo si {name}!"
        self.save()

    def check(self):
        p = self.profile
        for title, stat, goal, gems in ACHIEVEMENTS:
            if title not in p["done"] and p[stat] >= goal:
                p["done"].append(title)
                p["gems"] += gems
                if self.state == "play":
                    self.texts.append([W / 2, 80, f"Achievement: {title} +{gems} gems", 70])

    def finish(self):
        self.finished = True
        if self.state == "win":
            self.profile["chapter"] = max(self.profile["chapter"], self.chapter + 1)
        self.check()
        self.save()

    def enter_name(self):
        if not self.profile["name"].strip():
            self.note = "Ilagay muna ang pangalan mo!"
            return
        self.profile["name"] = self.profile["name"].strip()
        self.go("menu")

    def pick(self, key):
        if self.owns(TOWERS[key]["name"]):
            self.selected, self.inspect, self.popup = key, None, None

    def open_list(self, mode):
        self.popup, self.page = (None if self.popup == mode else mode), 0

    def choose(self, cell):
        self.inspect = cell
        if self.popup == "upgrade":
            self.upgrade()
        else:
            self.ability()

    def start(self, chapter):
        self.chapter = chapter
        level, self.goal = CHAPTERS[chapter][1], CHAPTERS[chapter][2]
        self.popup, self.page, self.finished = None, 0, False
        self.profile["games"] += 1
        self.waypoints = random_path(LEVELS[level])
        self.path = set()
        for (c1, r1), (c2, r2) in zip(self.waypoints, self.waypoints[1:]):
            for c in range(min(c1, c2), max(c1, c2) + 1):
                for r in range(min(r1, r2), max(r1, r2) + 1):
                    self.path.add((c, r))
        free = [(c, r) for c in range(COLS) for r in range(ROWS) if (c, r) not in self.path]
        self.trees = set(random.sample(free, 14))
        self.decor = random.sample(free, 50)  # hindi puwedeng tayuan
        self.money, self.lives = START[level]
        self.wave = self.score = self.spawn_timer = 0
        self.towers, self.enemies, self.queue = {}, [], []
        self.shots, self.particles, self.texts = [], [], []
        self.selected, self.inspect = "1", None
        self.speed, self.auto, self.paused = 1, False, False
        self.state = "play"

    def next_wave(self):
        if self.queue or self.enemies:
            return
        self.wave += 1
        kinds = ["normal"]
        for kind, first in (("fast", 3), ("tank", 4), ("armored", 6)):
            if self.wave >= first:
                kinds.append(kind)
        self.queue = [random.choice(kinds) for _ in range(6 + self.wave * 2)]
        if self.wave % 5 == 0:
            self.queue.append("boss")

    def key_press(self, event):
        key = event.keysym.lower()
        if self.state in ("profile", "name"):
            name = self.profile["name"]
            if key == "backspace":
                self.profile["name"] = name[:-1]
            elif event.char.isprintable() and event.char and len(name) < 14:
                self.profile["name"] = name + event.char
            elif key in ("return", "escape"):
                self.enter_name()
            return
        if key == "escape":
            self.go("menu")
        if self.state not in ("play", "over", "win"):
            return
        if key in TOWERS:
            self.pick(key)
        elif key == "space" and self.state == "play":
            self.next_wave()
        elif key == "p":
            self.paused = not self.paused
        elif key == "f":
            self.speed = self.speed % 3 + 1
        elif key == "a":
            self.auto = not self.auto
        elif key == "u":
            self.upgrade()
        elif key == "q":
            self.ability()
        elif key == "r":
            self.start(self.chapter)

    def upgrade(self):
        tower = self.towers.get(self.inspect)
        if tower and self.state == "play" and tower.level < 4 and self.money >= tower.upgrade_cost():
            self.money -= tower.upgrade_cost()
            tower.upgrade()
            self.burst(tower.x, tower.y, "#fde047")

    def left_click(self, event):
        x, y = event.x, event.y
        for x1, y1, x2, y2, action in reversed(self.buttons):
            if x1 <= x <= x2 and y1 <= y <= y2:
                action()
                return
        if self.state != "play" or y >= H:
            return
        if self.popup:
            self.popup = None
            return
        cell = (x // CELL, y // CELL)
        if cell in self.towers:
            self.inspect = cell
        elif cell not in self.path and cell not in self.trees:
            stats = TOWERS[self.selected]
            taken = self.selected in "67" and any(
                t.stats["name"] == stats["name"] for t in self.towers.values())
            if self.money >= stats["cost"] and not taken:
                self.money -= stats["cost"]
                self.towers[cell] = Tower(*cell, self.selected)
                self.inspect = None

    def right_click(self, event):
        if self.state != "play":
            return
        cell = (event.x // CELL, event.y // CELL)
        tower = self.towers.pop(cell, None)
        if tower:
            refund = int(tower.spent * 0.6)
            self.money += refund
            self.texts.append([tower.x, tower.y, f"+${refund}", 25])
            self.inspect = None

    def burst(self, x, y, color, count=10):
        for _ in range(count):
            self.particles.append([x, y, random.uniform(-3, 3), random.uniform(-3, 3), 14, color])

    def ability(self):
        t = self.towers.get(self.inspect)
        if not t or self.state != "play" or self.paused or t.charge or t.stun:
            return
        name, damage = t.stats["name"], t.stats["damage"]
        reach = {"Wizard": 2000, "Sniper": 2000, "Cannon": 2000, "Poison": t.stats["range"] * 1.6}.get(name, t.stats["range"])
        found = [e for e in self.enemies if e.hp > 0 and math.hypot(e.x - t.x, e.y - t.y) <= reach]
        if not found:
            return
        if name == "Sniper":
            found = [max(found, key=lambda e: e.hp)]
        elif name == "Cannon":
            lead = max(found, key=lambda e: e.travelled)
            found = [e for e in found if math.hypot(e.x - lead.x, e.y - lead.y) <= 130]
        for e in found:
            if name == "Ice":
                e.freeze = 45 if e.kind == "boss" else 100
            elif name == "Poison":
                if e.kind != "armored":
                    e.poison, e.poison_damage = 180, damage * 4
            else:
                e.hit(damage * {"Archer": 3, "Sniper": 7, "Cannon": 4, "Knight": 5, "Wizard": 4}[name])
                t.kills += e.hp <= 0
            self.burst(e.x, e.y, t.stats["color"], 16)
            if name == "Wizard":
                self.shots.append([t.x, t.y - 20, e.x, e.y, name, 6])
        t.charge = RECHARGE
        self.texts.append([t.x, t.y - 25, ABILITIES[name] + "!", 35])

    def fire(self, tower):
        if tower.charge:
            tower.charge -= 1
        if tower.stun:
            tower.stun -= 1
            return
        if tower.timer > 0:
            tower.timer -= 1
            return
        s = tower.stats
        in_range = [e for e in self.enemies
                    if e.hp > 0 and math.hypot(e.x - tower.x, e.y - tower.y) <= s["range"]]
        if not in_range:
            return
        target = max(in_range, key=lambda e: e.travelled)
        tower.angle = math.atan2(target.y - tower.y, target.x - tower.x)
        tower.timer = s["cooldown"]
        hits = [target]
        if "splash" in s:
            hits = [e for e in self.enemies
                    if math.hypot(e.x - target.x, e.y - target.y) <= s["splash"]]
            self.burst(target.x, target.y, "#fb923c", 14)
        for enemy in hits:
            alive = enemy.hp > 0
            enemy.hit(s["damage"])
            enemy.slow = max(enemy.slow, s.get("slow", 0))
            if "poison" in s and enemy.kind != "armored":
                enemy.poison = s["poison"]
                enemy.poison_damage = max(enemy.poison_damage, s["damage"] * 1.5)
            if alive and enemy.hp <= 0:
                tower.kills += 1
        self.shots.append([tower.x, tower.y, target.x, target.y, s["name"], 6])

    def update(self):
        if self.queue:
            self.spawn_timer -= 1
            if self.spawn_timer <= 0:
                self.enemies.append(Enemy(self.queue.pop(0), self.wave, self.waypoints))
                self.spawn_timer = 22

        for enemy in self.enemies:
            enemy.move()
        for boss in [e for e in self.enemies if e.kind == "boss"]:
            if boss.freeze or not boss.age or boss.escaped:
                continue
            if boss.age % 180 == 0:
                for _ in range(2):
                    minion = Enemy("normal", self.wave, self.waypoints)
                    minion.x, minion.y = boss.x, boss.y
                    minion.target, minion.travelled = boss.target, boss.travelled
                    self.enemies.append(minion)
                self.texts.append([boss.x, boss.y - 30, "Tawag ng alaga!", 35])
            if boss.age % 240 == 120 and self.towers:
                t = min(self.towers.values(), key=lambda t: math.hypot(t.x - boss.x, t.y - boss.y))
                t.stun = 90
                self.texts.append([t.x, t.y - 25, "STUNNED!", 35])
        for tower in self.towers.values():
            self.fire(tower)

        had_enemies = bool(self.enemies)
        alive = []
        for e in self.enemies:
            if e.hp <= 0:
                reward = e.stats["reward"] + self.wave // 2
                self.money += reward
                self.score += reward * 10
                self.profile["kills"] += 1
                if e.kind == "boss":
                    self.profile["bosses"] += 1
                    self.profile["gems"] += 25
                self.check()
                self.burst(e.x, e.y, e.stats["color"])
                self.texts.append([e.x, e.y, f"+${reward}", 25])
            elif e.escaped:
                self.lives = max(0, self.lives - e.stats["damage"])
            else:
                alive.append(e)
        self.enemies = alive

        if self.lives <= 0:
            self.state = "over"
        elif had_enemies and not alive and not self.queue:
            bonus = 20 + self.wave * 5
            self.money += bonus
            self.profile["gems"] += 5
            self.profile["best"] = max(self.profile["best"], self.wave)
            self.check()
            self.texts.append([W / 2, H / 2, f"Wave clear! +${bonus}", 50])
            if self.wave >= self.goal:
                self.state = "win"
        elif self.auto and not alive and not self.queue:
            self.next_wave()

    def animate(self):
        for p in self.particles:
            p[0] += p[2]
            p[1] += p[3]
            p[4] -= 1
        for t in self.texts:
            t[1] -= 1
            t[3] -= 1
        for s in self.shots:
            s[5] -= 1
        self.particles = [p for p in self.particles if p[4] > 0]
        self.texts = [t for t in self.texts if t[3] > 0]
        self.shots = [s for s in self.shots if s[5] > 0]

    def text(self, x, y, message, size=11, color="white", **options):
        self.canvas.create_text(x, y, text=message, fill=color,
                                font=("Arial", size, "bold"), **options)

    def box(self, x1, y1, x2, y2, color, outline=""):
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=outline)

    def oval(self, x, y, r, color, outline="black"):
        self.canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=outline)

    def button(self, x1, y1, x2, y2, label, action, color="#8b5a2b", size=13):
        self.box(x1, y1 + 4, x2, y2 + 4, "#1c1410")
        self.box(x1, y1, x2, y2, color, "#fcd34d")
        self.text((x1 + x2) / 2, (y1 + y2) / 2, label, size, justify="center")
        self.buttons.append((x1, y1, x2, y2, action))

    def draw_menu(self):
        p, mid = self.profile, W / 2
        for i in range(29):  # langit at bundok
            self.box(0, i * 20, W, i * 20 + 20, f"#{20 + i * 2:02x}{30 + i * 3:02x}{70 + i * 3:02x}")
        self.poly(0, 580, 0, 400, 180, 270, 330, 420, 520, 250, W, 430, W, 580, color="#1f3d2b")
        titles = dict(name="TOWER DEFENSE", menu="TOWER DEFENSE", story="STORY", shop="SHOP",
                      ach="ACHIEVEMENTS", profile="PROFILE")
        self.text(mid, 65, titles[self.state], 36, "#fbbf24")
        if self.state == "name":
            self.text(mid, 190, "ENTER YOUR NAME", 22)
            self.box(230, 230, 570, 290, "#1c1410", "#fcd34d")
            self.text(mid, 260, p["name"] + "_", 22, "#fde047")
            self.text(mid, 320, "Mag-type, tapos pindutin ang Enter", 12)
            self.button(300, 360, 500, 410, "PUMASOK ⚔", self.enter_name, "#b91c1c")
            self.text(mid, 440, self.note, 12, "#fca5a5")
            return
        self.text(mid, 115, f"{p['name']}   |   💎 {p['gems']}", 13)
        if self.state == "menu":
            for i, (label, state) in enumerate((("▶ Play Story", "story"), ("🛒 Shop", "shop"),
                                                ("🏆 Achievements", "ach"), ("👤 Profile", "profile"))):
                self.button(280, 160 + i * 75, 520, 215 + i * 75, label, lambda v=state: self.go(v))
            return
        if self.state == "story":
            for i, (title, level, waves, story) in enumerate(CHAPTERS):
                locked = i > p["chapter"]
                label = f"{'🔒 ' if locked else ''}Chapter {i + 1}: {title} ({level}, {waves} waves)\n{story}"
                self.button(140, 160 + i * 90, 660, 230 + i * 90, label,
                            (lambda: None) if locked else (lambda v=i: self.start(v)),
                            "#4b5563" if locked else "#166534", 12)
        elif self.state == "shop":
            for i, (name, price) in enumerate(SHOP.items()):
                kind = "Hero" if name in ("Knight", "Wizard") else "Unit"
                status = "NABILI NA" if self.owns(name) else f"💎 {price}"
                self.button(180, 150 + i * 75, 620, 208 + i * 75,
                            f"{kind}: {name}  -  {status}\nAbility: {ABILITIES[name]}",
                            lambda v=name: self.buy(v), "#4b5563" if self.owns(name) else "#7c2d12", 12)
        elif self.state == "ach":
            for i, (title, stat, goal, gems) in enumerate(ACHIEVEMENTS):
                mark = "✔" if title in p["done"] else f"{min(p[stat], goal)}/{goal}"
                self.text(mid, 165 + i * 45, f"{title}   [{mark}]   💎 {gems}", 14)
        else:
            rows = (f"Pangalan: {p['name']}_", "(mag-type para palitan)", f"Laro: {p['games']}",
                    f"Kills: {p['kills']}", f"Boss na natalo: {p['bosses']}",
                    f"Pinakamataas na wave: {p['best']}", f"Chapters na tapos: {p['chapter']}/3")
            for i, row in enumerate(rows):
                self.text(mid, 165 + i * 40, row, 14)
        self.text(mid, 490, self.note, 12, "#fca5a5")
        self.button(320, 515, 480, 555, "◀ Bumalik", self.enter_name)

    def draw_map(self):
        self.box(0, 0, W, H, "#8a8f2e")
        for i, (c, r) in enumerate(self.decor):
            x, y = center(c, r)
            if i % 3:
                self.line(x - 6, y + 8, x - 3, y, x, y + 8, x + 4, y - 2, x + 7, y + 8, color="#5f6b1f")
            else:
                self.oval(x, y + 6, 6, "#a8a29e", "#57534e")
        points = [v for point in self.waypoints for v in center(*point)]
        for width, color in ((50, "#4a3310"), (44, "#c99a2e"), (32, "#8f6a1c")):
            self.line(*points, color=color, width=width, joinstyle="round", capstyle="round")
        for c, r in self.trees:
            x, y = center(c, r)
            self.box(x - 3, y + 4, x + 3, y + 17, "#5b3410")
            for dx, dy, size, color in ((-7, 0, 10, "#7f2d1d"), (7, 0, 10, "#9a3412"), (0, -8, 12, "#b45309")):
                self.oval(x + dx, y + dy, size, color)
        x, y = center(*self.waypoints[-1])
        x -= CELL
        self.box(x - 17, y - 14, x + 17, y + 18, "#9ca3af", "black")
        for dx in (-17, -5, 7):
            self.box(x + dx, y - 22, x + dx + 10, y - 14, "#9ca3af", "black")
        self.box(x - 6, y + 2, x + 6, y + 18, "#44403c")

    def draw_panel(self):
        # itaas: buhay, pera, wave
        for i, label in enumerate((f"❤ {self.lives}", f"💰 {self.money}", f"☠ {self.wave}/{self.goal}")):
            self.box(8 + i * 100, 8, 100 + i * 100, 38, "#2b1d16", "#fcd34d")
            self.text(54 + i * 100, 23, label, 12)
        for i, (label, action) in enumerate((
                ("▶" if self.paused else "⏸", lambda: setattr(self, "paused", not self.paused)),
                ("☰", lambda: self.go("menu")))):
            self.button(710 + i * 45, 8, 748 + i * 45, 42, label, action)
        for v in (1, 2, 3):  # bilis ng laro
            x = 530 + (v - 1) * 57
            self.button(x, 8, x + 50, 42, f"{v}x", lambda v=v: setattr(self, "speed", v),
                        "#15803d" if self.speed == v else "#57423a")
        # gilid: upgrade at ability
        self.button(748, 180, 796, 228, "⬆\nUP", lambda: self.open_list("upgrade"), "#15803d", 10)
        self.button(748, 240, 796, 288, "⚡\nSKILL", lambda: self.open_list("ability"), "#b45309", 9)
        # ibaba: mga unit
        self.box(0, H, W, H + BAR, "#3b2a1e", "#fcd34d")
        for i, (key, t) in enumerate(TOWERS.items()):
            x, owned = 6 + i * 92, self.owns(t["name"])
            self.button(x, H + 6, x + 84, H + 88, "", lambda v=key: self.pick(v),
                        "#a16207" if key == self.selected else "#57423a" if owned else "#374151")
            icon = Tower(0, 0, key)
            icon.x, icon.y, icon.level = x + 42, H + 36, 0
            self.draw_defender(icon)
            price = f"${t['cost']}" if owned else "🔒 Shop"
            self.text(x + 42, H + 76, f"{t['name']} {price}", 8,
                      "white" if owned and self.money >= t["cost"] else "#9ca3af")
        self.button(656, H + 8, 794, H + 46, "NEXT WAVE", self.next_wave,
                    "#4b5563" if self.queue or self.enemies else "#b91c1c", 11)
        self.button(656, H + 54, 794, H + 88, f"Auto: {'ON' if self.auto else 'OFF'}",
                    lambda: setattr(self, "auto", not self.auto), size=10)
        if self.popup:
            self.draw_list()

    def draw_list(self):
        self.box(500, 50, 742, 470, "#2b1d16", "#fcd34d")
        self.text(621, 68, "PUMILI NG I-UPGRADE" if self.popup == "upgrade" else "PUMILI NG SKILL", 10)
        units = list(self.towers.items())
        pages = max(1, (len(units) + 6) // 7)
        self.page %= pages
        for i, (cell, t) in enumerate(units[self.page * 7:self.page * 7 + 7]):
            y = 85 + i * 47
            if self.popup == "upgrade":
                info = f"${t.upgrade_cost()}" if t.level < 4 else "MAX"
                ready = t.level < 4 and self.money >= t.upgrade_cost()
            else:
                info = f"{t.charge // 30 + 1}s" if t.charge else ABILITIES[t.stats["name"]]
                ready = not t.charge and not t.stun
            self.button(510, y, 732, y + 39, f"{t.stats['name']} Lv{t.level}  |  {info}",
                        lambda v=cell: self.choose(v), "#166534" if ready else "#4b5563", 9)
        if not units:
            self.text(621, 200, "Wala ka pang unit", 10)
        if pages > 1:
            self.button(560, 425, 682, 458, f"Next {self.page + 1}/{pages}",
                        lambda: setattr(self, "page", self.page + 1), size=9)

    def line(self, *points, color="black", width=2, **options):
        self.canvas.create_line(*points, fill=color, width=width, **options)

    def poly(self, *points, color, outline="black"):
        self.canvas.create_polygon(*points, fill=color, outline=outline)

    def draw_defender(self, t):
        x, y, name, color = t.x, t.y, t.stats["name"], t.stats["color"]
        ux, uy = math.cos(t.angle), math.sin(t.angle)
        px, py = -uy, ux  # patagilid sa direksyon ng tira
        kick = 4 if t.timer > t.stats["cooldown"] - 5 else 0  # urong kapag pumutok

        def at(forward, side=0):
            return x + ux * (forward - kick) + px * side, y - 3 + uy * (forward - kick) + py * side

        # batong plataporma
        self.oval(x, y + 6, 18, "#57534e")
        self.oval(x, y + 4, 15, "#a8a29e", "")

        if name == "Cannon":
            for side in (-11, 11):
                self.oval(*at(-3, side), 6, "#78350f")
            self.line(*at(-8), *at(19), color="#111827", width=13, capstyle="round")
            self.line(*at(12), *at(15), color=color, width=15)
            self.oval(*at(-6), 5, "#374151")
            if kick:
                self.oval(*at(27), 7, "#fb923c", "#fde047")
        else:
            body = {"Archer": "#15803d", "Sniper": "#3f3f46", "Ice": "#0369a1", "Poison": "#4c1d95",
                    "Knight": "#94a3b8", "Wizard": "#1e3a8a"}[name]
            self.poly(x - 11, y + 13, x - 6, y - 3, x + 6, y - 3, x + 11, y + 13, color=body)
            self.line(x - 7, y + 5, x + 7, y + 5, color=color, width=3)
            hy = y - 8
            self.oval(x, hy, 7, "#fcd9b6")
            for dx in (-3, 3):
                self.oval(x + dx + ux * 2, hy + uy * 2, 1, "black")

            if name == "Archer":
                self.poly(x - 9, hy - 2, x, hy - 14, x + 9, hy - 2, color="#166534")
                self.line(*at(8, -13), *at(17, 0), *at(8, 13), color="#92400e", width=3, smooth=True)
                pull = 12 if kick else 3
                self.line(*at(8, -13), *at(pull), *at(8, 13), color="white", width=1)
                if not kick:
                    self.line(*at(3), *at(21), color="#fde68a", arrow="last")
            elif name == "Sniper":
                self.box(x - 10, hy - 6, x + 10, hy - 3, "#1c1917")
                self.box(x - 6, hy - 12, x + 6, hy - 6, "#1c1917")
                self.line(*at(0, 4), *at(10, 4), color="#78350f", width=6)
                self.line(*at(8, 4), *at(26, 4), color="#0f172a", width=3)
                self.oval(*at(12, 4), 3, color)
                if kick:
                    self.oval(*at(31, 4), 4, "#fde047", "")
            elif name == "Knight":
                self.box(x - 8, hy - 9, x + 8, hy + 1, "#cbd5e1", "black")
                self.box(x - 5, hy - 4, x + 5, hy - 1, "#0f172a")
                self.poly(x, hy - 9, x + 9, hy - 18, x + 3, hy - 8, color="#dc2626")
                self.line(*at(6, 8), *at(28 if kick else 22, 8), color="#f1f5f9", width=5)
                self.oval(*at(6, -9), 7, color)
            else:  # salamangkero (Ice) at mangkukulam (Poison)
                self.poly(x - 11, hy - 3, x + 2, hy - 20, x + 11, hy - 3, color=body)
                self.line(x + 12, y + 13, x + 13, y - 14, color="#92400e", width=3)
                self.oval(x + 13, y - 17, 7 if kick else 5, color, "white")
                if name == "Ice":
                    self.poly(x - 5, hy + 4, x + 5, hy + 4, x, hy + 14, color="white")

        for i in range(t.level):  # bituin kada level
            self.text(x - 12 + i * 8, y + 17, "★", 8, "#fde047")

    def draw_monster(self, e):
        x, y, r, color = e.x, e.y, e.stats["size"], e.stats["color"]
        if e.kind == "normal":
            color = "#65a30d"
        step = math.sin(e.age * 0.4) * 3  # lakad / pakpak
        for side in (-1, 1):
            if e.kind == "boss":  # pakpak
                self.poly(x + side * 8, y - 4, x + side * 36, y - 22 + step * 3, x + side * 28, y - 2,
                          x + side * 34, y + 10, x + side * 10, y + 8, color="#7e22ce")
            self.oval(x + side * r * 0.5, y + r - 1 + side * step, r * 0.3, "#292524")  # paa
            if e.kind == "normal":  # tainga
                self.poly(x + side * r * 0.7, y - 5, x + side * (r + 9), y - 9,
                          x + side * r * 0.8, y + 3, color=color)
            elif e.kind == "fast":
                self.poly(x + side * 2, y - r + 2, x + side * r, y - r - 7, x + side * r, y - 1, color="#a16207")
            elif e.kind == "boss":  # sungay
                self.poly(x + side * 5, y - r + 3, x + side * 17, y - r - 10,
                          x + side * 14, y - r + 8, color="#fef3c7")
        if e.kind == "fast":
            color = "#a16207"
        if e.kind == "armored":
            self.poly(x - r, y - 6, x - 6, y - r, x + 7, y - r + 1, x + r, y - 4,
                      x + r - 3, y + r - 2, x - r + 2, y + r - 1, color=color)
            self.line(x - 7, y + 3, x - 1, y + 8, x + 6, y + 5, color="#22d3ee")
        else:
            self.oval(x, y, r, color)
        for side in (-1, 1):
            ex = x + side * r * 0.38
            self.oval(ex, y - 3, 3.5, "#fef08a")
            self.oval(ex, y - 3, 1.5, "#b91c1c", "")
            self.line(ex - side * 5, y - 6, ex + side * 4, y - 10, width=2)  # galit na kilay
        self.poly(x - r * 0.55, y + 3, x + r * 0.55, y + 3, x, y + r * 0.75, color="#450a0a")
        for side in (-1, 1):  # pangil
            fx = x + side * r * 0.3
            self.poly(fx - 2, y + 3, fx + 2, y + 3, fx, y + 8, color="white", outline="")
        if e.freeze or e.slow or e.poison:
            ring = "#67e8f9" if e.freeze or e.slow else "#a3e635"
            self.canvas.create_oval(x - r - 3, y - r - 3, x + r + 3, y + r + 3,
                                    outline=ring, width=4 if e.freeze else 2)
        width = r + 4
        self.box(x - width, y - r - 14, x + width, y - r - 9, "black")
        self.box(x - width, y - r - 14, x - width + 2 * width * max(0, e.hp) / e.max_hp, y - r - 9, "#4ade80")
        if e.kind == "boss":
            self.text(x, y - r - 23, MONSTERS[e.kind], 9, "#fca5a5")

    def draw_shot(self, x1, y1, x2, y2, name, life):
        k = (7 - life) / 6
        x, y = x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
        angle = math.atan2(y2 - y1, x2 - x1)
        tx, ty = x - math.cos(angle) * 16, y - math.sin(angle) * 16
        if name == "Wizard":
            points = [x1, y1]
            for i in range(1, 6):
                points += [x1 + (x2 - x1) * i / 6 + random.randint(-14, 14),
                           y1 + (y2 - y1) * i / 6 + random.randint(-14, 14)]
            self.line(*points, x2, y2, color="#22d3ee", width=6)
            self.line(*points, x2, y2, color="white", width=2)
        elif name == "Knight":
            self.line(x2 - 14, y2 - 14, x2 + 14, y2 + 14, color="white", width=3)
        elif name == "Archer":
            self.line(tx, ty, x, y, color="#fde68a", arrow="last")
        elif name == "Sniper":
            self.line(x1, y1, x, y, color="#e9d5ff", width=2)
        elif name == "Ice":
            self.line(tx, ty, x, y, color="#a5f3fc", width=4)
            self.text(x, y, "❄", 14, "white")
        elif name == "Cannon":
            self.oval(x, y, 6, "#111827", "#fb923c")
        else:
            self.oval(tx, ty, 3, "#65a30d", "")
            self.oval(x, y, 6, "#84cc16")

    def draw(self):
        self.canvas.delete("all")
        self.buttons = []
        if self.state not in ("play", "over", "win"):
            self.draw_menu()
            return
        self.draw_map()
        for t in self.towers.values():
            self.draw_defender(t)
        for e in self.enemies:
            self.draw_monster(e)
        for t in self.towers.values():
            if t.stun:
                self.text(t.x, t.y - 26, "💫", 14, "#fde047")
        for shot in self.shots:
            self.draw_shot(*shot)
        for x, y, _, _, life, color in self.particles:
            self.oval(x, y, life / 4, color, "")
        for x, y, message, _ in self.texts:
            self.text(x, y, message, 11, "#fde047")
        mx, my = self.mouse
        cell = self.inspect or ((mx // CELL, my // CELL) if my < H else None)
        if cell and cell not in self.path and cell not in self.trees:
            x, y = center(*cell)
            tower = self.towers.get(cell)
            r = tower.stats["range"] if tower else TOWERS[self.selected]["range"]
            self.canvas.create_oval(x - r, y - r, x + r, y + r, outline="white", dash=(4, 4))
        self.draw_panel()
        if self.state == "over":
            self.button(250, 190, 550, 280, f"GAME OVER sa wave {self.wave}\nClick para ulitin",
                        lambda: self.start(self.chapter), "#7f1d1d")
        elif self.state == "win":
            self.button(250, 190, 550, 280, "PANALO KA!\nClick para sa susunod",
                        lambda: self.go("story"), "#166534")
        elif self.paused:
            self.text(W / 2, 60, "PAUSED", 18)
        elif not self.queue and not self.enemies:
            warning = "  (MAY BOSS!)" if (self.wave + 1) % 5 == 0 else ""
            self.text(W / 2, 60, f"SPACE para sa wave {self.wave + 1}{warning}", 14)

    def loop(self):
        if self.state in ("play", "over", "win") and not self.paused:
            for _ in range(self.speed):
                if self.state == "play":
                    self.update()
            self.animate()
            if self.state in ("over", "win") and not self.finished:
                self.finish()
        self.draw()
        self.root.after(33, self.loop)


if __name__ == "__main__":
    root = tk.Tk()
    Game(root)
    root.mainloop()
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame


WIDTH, HEIGHT = 1450, 820
MAP_RECT = pygame.Rect(28, 82, 1070, 700)
PANEL_RECT = pygame.Rect(1120, 24, 306, 772)
TERRITORY_RADIUS = 17
MAP_LONGITUDE_INSET = 18
MAP_LATITUDE_TOP = 82
MAP_LATITUDE_OFFSET = 118
MAP_LATITUDE_SCALE = 3.35

BACKGROUND = (13, 20, 33)
PANEL = (22, 32, 49)
PANEL_LIGHT = (31, 44, 64)
TEXT = (235, 241, 249)
MUTED = (145, 161, 181)
ACCENT = (95, 220, 184)
LINE = (67, 83, 106)
MAP_ART = None
MAP_VIEW_CACHE_KEY = None
MAP_VIEW_CACHE = None
PLAYER_COLORS = [
    (239, 93, 105),
    (83, 164, 244),
    (245, 190, 75),
    (93, 202, 139),
    (180, 122, 240),
    (240, 139, 75),
]
CONTINENT_COLORS = {
    "North America": (39, 67, 86),
    "South America": (37, 72, 64),
    "Europe": (72, 62, 86),
    "Africa": (84, 67, 48),
    "Asia": (74, 62, 49),
    "Australia": (43, 74, 76),
    "Antarctica": (69, 83, 100),
}
CONTINENT_BONUSES = {
    "North America": 5,
    "South America": 2,
    "Europe": 5,
    "Africa": 3,
    "Asia": 7,
    "Australia": 2,
    "Antarctica": 3,
}
TERRITORY_LABELS = {
    "Alaska": "ALA",
    "Northwest Territory": "NWT",
    "Greenland": "GRN",
    "Alberta": "ALB",
    "Ontario": "ONT",
    "Quebec": "QUE",
    "Western United States": "WUS",
    "Eastern United States": "EUS",
    "Central America": "CAM",
    "Venezuela": "VEN",
    "Peru": "PER",
    "Brazil": "BRA",
    "Argentina": "ARG",
    "Iceland": "ICE",
    "Scandinavia": "SCA",
    "Ukraine": "UKR",
    "Great Britain": "GBR",
    "Northern Europe": "NEU",
    "Western Europe": "WEU",
    "Southern Europe": "SEU",
    "North Africa": "NAF",
    "Egypt": "EGY",
    "East Africa": "EAF",
    "Congo": "CON",
    "South Africa": "SAF",
    "Madagascar": "MAD",
    "Ural": "URA",
    "Siberia": "SIB",
    "Yakutsk": "YAK",
    "Kamchatka": "KAM",
    "Irkutsk": "IRK",
    "Mongolia": "MON",
    "Japan": "JPN",
    "Afghanistan": "AFG",
    "China": "CHN",
    "Middle East": "MID",
    "India": "IND",
    "Siam": "SIA",
    "Indonesia": "IDN",
    "New Guinea": "PNG",
    "Western Australia": "WAU",
    "Eastern Australia": "EAU",
    "Antarctic Peninsula": "PEN",
    "Queen Maud Land": "QML",
    "Enderby Land": "END",
    "Wilkes Land": "WIL",
    "Mariana Trench": "MTR",
    "Tonga Trench": "TNG",
    "South Sandwich Trench": "SST",
    "Hawaii": "HAW",
}


def project_coordinates(longitude, latitude):
    map_width = MAP_RECT.width - 2 * MAP_LONGITUDE_INSET
    x = MAP_RECT.x + MAP_LONGITUDE_INSET + (longitude + 180) * map_width / 360
    y = MAP_RECT.y + MAP_LATITUDE_OFFSET + (MAP_LATITUDE_TOP - latitude) * MAP_LATITUDE_SCALE
    return round(x), round(y)


def map_to_screen(point, zoom, offset):
    center = MAP_RECT.center
    return (
        round(center[0] + (point[0] - center[0]) * zoom + offset[0]),
        round(center[1] + (point[1] - center[1]) * zoom + offset[1]),
    )


def screen_to_map(point, zoom, offset):
    center = MAP_RECT.center
    return (
        center[0] + (point[0] - center[0] - offset[0]) / zoom,
        center[1] + (point[1] - center[1] - offset[1]) / zoom,
    )


def clamp_map_offset(offset, zoom):
    if zoom <= 1:
        return (0, 0)
    max_x = (zoom - 1) * MAP_RECT.width / 2
    max_y = (zoom - 1) * MAP_RECT.height / 2
    return (
        max(-max_x, min(max_x, offset[0])),
        max(-max_y, min(max_y, offset[1])),
    )


def zoom_map(current_zoom, current_offset, new_zoom, anchor):
    new_zoom = max(1.0, min(3.0, round(new_zoom, 2)))
    world_anchor = screen_to_map(anchor, current_zoom, current_offset)
    center = MAP_RECT.center
    offset = (
        anchor[0] - center[0] - (world_anchor[0] - center[0]) * new_zoom,
        anchor[1] - center[1] - (world_anchor[1] - center[1]) * new_zoom,
    )
    return new_zoom, clamp_map_offset(offset, new_zoom)


def get_map_view(zoom, offset):
    global MAP_VIEW_CACHE_KEY, MAP_VIEW_CACHE
    key = (round(zoom, 3), round(offset[0]), round(offset[1]))
    if MAP_VIEW_CACHE_KEY == key and MAP_VIEW_CACHE is not None:
        return MAP_VIEW_CACHE

    source_width = MAP_RECT.width / zoom
    source_height = MAP_RECT.height / zoom
    source_left = MAP_RECT.centerx - (MAP_RECT.width / 2 + offset[0]) / zoom
    source_top = MAP_RECT.centery - (MAP_RECT.height / 2 + offset[1]) / zoom
    source_rect = pygame.Rect(
        round(source_left), round(source_top),
        round(source_width), round(source_height)
    )
    source_rect.clamp_ip(MAP_RECT)
    crop = MAP_ART.subsurface(source_rect)
    MAP_VIEW_CACHE = pygame.transform.smoothscale(crop, MAP_RECT.size)
    MAP_VIEW_CACHE_KEY = key
    return MAP_VIEW_CACHE


def draw_map_route(surface, start, end, color, width, zoom, offset):
    draw_segment = lambda a, b: pygame.draw.line(
        surface, color, map_to_screen(a, zoom, offset),
        map_to_screen(b, zoom, offset), max(1, round(width * zoom))
    )
    map_width = MAP_RECT.width - 2 * MAP_LONGITUDE_INSET
    if abs(start[0] - end[0]) <= map_width / 2:
        draw_segment(start, end)
        return

    left, right = sorted((start, end), key=lambda point: point[0])
    wrapped_right_x = right[0] - map_width
    crossing_fraction = (MAP_RECT.left + MAP_LONGITUDE_INSET - left[0]) / (wrapped_right_x - left[0])
    crossing_y = round(left[1] + crossing_fraction * (right[1] - left[1]))
    draw_segment(left, (MAP_RECT.left + MAP_LONGITUDE_INSET, crossing_y))
    draw_segment((MAP_RECT.right - MAP_LONGITUDE_INSET, crossing_y), right)


def build_map_art():
    art = pygame.Surface((WIDTH, HEIGHT))
    art.fill(BACKGROUND)
    pygame.draw.rect(art, (7, 13, 24), MAP_RECT.move(0, 7), border_radius=21)
    pygame.draw.rect(art, (15, 28, 44), MAP_RECT, border_radius=21)

    ocean = pygame.Surface(MAP_RECT.size, pygame.SRCALPHA)
    for y in range(MAP_RECT.height):
        blend = y / MAP_RECT.height
        color = (
            int(17 + 5 * blend),
            int(36 + 10 * blend),
            int(56 + 13 * blend),
        )
        pygame.draw.line(ocean, color, (0, y), (MAP_RECT.width, y))
    rounded_mask = pygame.Surface(MAP_RECT.size, pygame.SRCALPHA)
    pygame.draw.rect(rounded_mask, (255, 255, 255, 255), rounded_mask.get_rect(), border_radius=20)
    ocean.blit(rounded_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    art.blit(ocean, MAP_RECT.topleft)

    clip = art.get_clip()
    art.set_clip(MAP_RECT.inflate(-4, -4))
    grid_color = (28, 54, 72)
    for x in range(MAP_RECT.left + 35, MAP_RECT.right, 42):
        pygame.draw.line(art, grid_color, (x, MAP_RECT.top + 16), (x, MAP_RECT.bottom - 16), 1)
    for y in range(MAP_RECT.top + 22, MAP_RECT.bottom, 42):
        pygame.draw.line(art, grid_color, (MAP_RECT.left + 16, y), (MAP_RECT.right - 16, y), 1)
    for radius in (115, 185, 255):
        oval = pygame.Rect(0, 0, radius * 2, int(radius * 1.15))
        oval.center = (MAP_RECT.x + 550, MAP_RECT.y + 335)
        pygame.draw.arc(art, (31, 59, 77), oval, 0.1, 3.05, 1)
    art.set_clip(clip)

    map_data_path = Path(__file__).parent / "assets" / "world_countries.json"
    with map_data_path.open(encoding="utf-8") as map_file:
        countries = json.load(map_file)
    art.set_clip(MAP_RECT.inflate(-4, -4))
    rng = random.Random(12)
    for country in countries:
        continent = country["continent"]
        base = CONTINENT_COLORS[continent]
        fill = tuple(max(0, min(255, channel + rng.randint(-3, 5))) for channel in base)
        border = tuple(min(channel + 20, 255) for channel in base)
        for polygon in country["polygons"]:
            points = [project_coordinates(lon, lat) for lon, lat in polygon]
            if len(points) < 3:
                continue
            pygame.draw.polygon(art, fill, points)
            pygame.draw.polygon(art, border, points, 1)
    art.set_clip(clip)

    title_font = pygame.font.Font(None, 22)
    title = title_font.render("RISK  /  THE WORLD", True, (175, 198, 215))
    art.blit(title, (MAP_RECT.x + 22, MAP_RECT.y + 17))
    pygame.draw.rect(art, (49, 79, 101), MAP_RECT, 1, border_radius=20)
    return art


@dataclass
class Territory:
    name: str
    continent: str
    pos: tuple
    neighbors: tuple
    owner: int = -1
    armies: int = 0


def build_territories():
    rows = [
        ("Alaska", "North America", -150, 64, "Northwest Territory Alberta Kamchatka Hawaii"),
        ("Northwest Territory", "North America", -118, 67, "Alaska Alberta Ontario Greenland"),
        ("Greenland", "North America", -42, 73, "Northwest Territory Ontario Quebec Iceland"),
        ("Alberta", "North America", -114, 55, "Alaska Northwest Territory Ontario Western United States"),
        ("Ontario", "North America", -85, 50, "Northwest Territory Greenland Alberta Quebec Western United States Eastern United States"),
        ("Quebec", "North America", -70, 53, "Greenland Ontario Eastern United States"),
        ("Western United States", "North America", -120, 39, "Alberta Ontario Eastern United States Central America"),
        ("Eastern United States", "North America", -83, 38, "Ontario Quebec Western United States Central America"),
        ("Central America", "North America", -88, 15, "Western United States Eastern United States Venezuela"),
        ("Venezuela", "South America", -66, 8, "Central America Peru Brazil"),
        ("Peru", "South America", -75, -10, "Venezuela Brazil Argentina"),
        ("Brazil", "South America", -52, -10, "Venezuela Peru Argentina North Africa"),
        ("Argentina", "South America", -64, -38, "Peru Brazil Antarctic Peninsula South Sandwich Trench"),
        ("Iceland", "Europe", -19, 65, "Greenland Great Britain Scandinavia"),
        ("Scandinavia", "Europe", 15, 62, "Iceland Great Britain Northern Europe Ukraine"),
        ("Ukraine", "Europe", 31, 49, "Scandinavia Northern Europe Southern Europe Ural Afghanistan Middle East"),
        ("Great Britain", "Europe", -2, 54, "Iceland Scandinavia Northern Europe Western Europe"),
        ("Northern Europe", "Europe", 20, 52, "Great Britain Scandinavia Ukraine Western Europe Southern Europe"),
        ("Western Europe", "Europe", 2, 47, "Great Britain Northern Europe Southern Europe North Africa"),
        ("Southern Europe", "Europe", 15, 41, "Northern Europe Ukraine Western Europe North Africa Egypt Middle East"),
        ("North Africa", "Africa", 15, 27, "Brazil Western Europe Southern Europe Egypt East Africa Congo"),
        ("Egypt", "Africa", 30, 26, "Southern Europe North Africa East Africa Middle East"),
        ("East Africa", "Africa", 37, 0, "North Africa Egypt Congo South Africa Madagascar Middle East"),
        ("Congo", "Africa", 22, -3, "North Africa East Africa South Africa"),
        ("South Africa", "Africa", 25, -29, "Congo East Africa Madagascar Queen Maud Land"),
        ("Madagascar", "Africa", 47, -20, "East Africa South Africa"),
        ("Ural", "Asia", 60, 55, "Ukraine Siberia China Afghanistan"),
        ("Siberia", "Asia", 100, 62, "Ural Yakutsk Irkutsk Mongolia China"),
        ("Yakutsk", "Asia", 130, 62, "Siberia Kamchatka Irkutsk"),
        ("Kamchatka", "Asia", 160, 56, "Alaska Yakutsk Irkutsk Mongolia Japan"),
        ("Hawaii", "North America", -155.6, 20, "Alaska Mariana Trench Tonga Trench"),
        ("Irkutsk", "Asia", 105, 53, "Siberia Yakutsk Kamchatka Mongolia"),
        ("Mongolia", "Asia", 105, 46, "Siberia Irkutsk Kamchatka Japan China"),
        ("Japan", "Asia", 139, 37, "Kamchatka Mongolia Mariana Trench"),
        ("Mariana Trench", "Pacific Ocean", 142, 12, "Japan New Guinea Tonga Trench Hawaii"),
        ("Tonga Trench", "Pacific Ocean", -175, -23, "New Guinea Mariana Trench Hawaii"),
        ("South Sandwich Trench", "Pacific Ocean", -26, -57, "Argentina Antarctic Peninsula"),
        ("Afghanistan", "Asia", 66, 34, "Ukraine Ural China India Middle East"),
        ("China", "Asia", 105, 35, "Ural Siberia Mongolia Afghanistan India Siam"),
        ("Middle East", "Asia", 42, 29, "Ukraine Southern Europe Egypt East Africa Afghanistan India"),
        ("India", "Asia", 78, 22, "Afghanistan China Middle East Siam"),
        ("Siam", "Asia", 101, 15, "China India Indonesia"),
        ("Indonesia", "Australia", 120, -3, "Siam New Guinea Western Australia"),
        ("New Guinea", "Australia", 145, -6, "Indonesia Western Australia Eastern Australia Mariana Trench Tonga Trench"),
        ("Western Australia", "Australia", 120, -25, "Indonesia New Guinea Eastern Australia"),
        ("Eastern Australia", "Australia", 145, -25, "New Guinea Western Australia Wilkes Land"),
        ("Antarctic Peninsula", "Antarctica", -65, -72, "Queen Maud Land Argentina South Sandwich Trench"),
        ("Queen Maud Land", "Antarctica", 0, -72, "Antarctic Peninsula Enderby Land South Africa"),
        ("Enderby Land", "Antarctica", 50, -72, "Queen Maud Land Wilkes Land"),
        ("Wilkes Land", "Antarctica", 120, -72, "Enderby Land Eastern Australia"),
    ]
    territory_names = sorted((row[0] for row in rows), key=len, reverse=True)

    def parse_neighbors(value):
        names = []
        remaining = value
        while remaining:
            for name in territory_names:
                if remaining == name or remaining.startswith(name + " "):
                    names.append(name)
                    remaining = remaining[len(name):].strip()
                    break
            else:
                raise ValueError(f"Unknown territory in adjacency list: {remaining}")
        return tuple(names)

    territories = {}
    for name, continent, x, y, neighbor_names in rows:
        territories[name] = Territory(
            name, continent,
            project_coordinates(x, y),
            parse_neighbors(neighbor_names)
        )
    return territories


class RiskGame:
    STARTING_ARMIES = {2: 40, 3: 35, 4: 30, 5: 25, 6: 20}

    def __init__(self, player_count):
        self.territories = build_territories()
        self.player_count = player_count
        self.players = [f"Player {i + 1}" for i in range(player_count)]
        base, remainder = divmod(len(self.territories), player_count)
        self.owners = [
            player for player in range(player_count)
            for _ in range(base + (1 if player < remainder else 0))
        ]
        random.shuffle(self.owners)
        for territory, owner in zip(self.territories.values(), self.owners):
            territory.owner = owner
            territory.armies = 1
        self.start_pools = [
            self.STARTING_ARMIES[player_count] - self.owned_count(i)
            for i in range(player_count)
        ]
        self.player = 0
        self.phase = "setup"
        self.pool = self.start_pools[0]
        self.selected = None
        self.target = None
        self.attack_dice = 3
        self.fortify_count = 1
        self.logs = ["Place your starting armies to begin."]
        self.last_roll = None
        self.winner = None

    def owned_count(self, player):
        return sum(t.owner == player for t in self.territories.values())

    def owned(self, player):
        return [t for t in self.territories.values() if t.owner == player]

    def log(self, message):
        self.logs.append(message)
        self.logs = self.logs[-5:]

    def next_player(self):
        if self.phase == "setup":
            next_player = self.player + 1
            while next_player < self.player_count and self.start_pools[next_player] <= 0:
                next_player += 1
            if next_player < self.player_count:
                self.player = next_player
                self.pool = self.start_pools[self.player]
                self.log(f"{self.players[self.player]}: place your starting armies.")
            else:
                self.player = 0
                self.begin_turn()
            return
        for offset in range(1, self.player_count + 1):
            candidate = (self.player + offset) % self.player_count
            if self.owned_count(candidate) > 0:
                self.player = candidate
                break
        self.begin_turn()

    def begin_turn(self):
        self.phase = "reinforce"
        self.selected = None
        self.target = None
        bonus = sum(
            CONTINENT_BONUSES[continent]
            for continent in CONTINENT_BONUSES
            if all(t.owner == self.player for t in self.territories.values()
                   if t.continent == continent)
        )
        self.pool = max(3, self.owned_count(self.player) // 3) + bonus
        self.log(
            f"{self.players[self.player]} receives {self.pool} armies"
            + (f", including {bonus} continent bonus." if bonus else ".")
        )

    def select(self, name):
        territory = self.territories[name]
        if self.phase in ("setup", "reinforce"):
            if territory.owner == self.player and self.pool > 0:
                territory.armies += 1
                self.pool -= 1
                if self.phase == "setup":
                    self.start_pools[self.player] -= 1
                if self.pool == 0:
                    self.selected = None
                    if self.phase == "setup":
                        self.log(f"{self.players[self.player]} finished setup.")
                        self.next_player()
                    else:
                        self.phase = "attack"
                        self.log("Reinforcements placed. Choose an attack or end the attack phase.")
                else:
                    self.selected = name
            return

        if self.phase == "attack":
            if self.selected is None or territory.owner == self.player:
                if territory.owner == self.player:
                    self.selected = name
                    self.target = None
                return
            source = self.territories[self.selected]
            if name in source.neighbors and territory.owner != self.player:
                self.target = name
            return

        if self.phase == "fortify":
            if self.selected is None:
                if territory.owner == self.player and territory.armies > 1:
                    self.selected = name
                return
            source = self.territories[self.selected]
            if name == self.selected:
                self.selected = None
            elif territory.owner == self.player and name in source.neighbors:
                self.target = name
            elif territory.owner == self.player and territory.armies > 1:
                self.selected = name
                self.target = None

    def roll_attack(self):
        if self.phase != "attack" or self.selected is None or self.target is None:
            return
        source = self.territories[self.selected]
        defender = self.territories[self.target]
        if source.owner != self.player or defender.owner == self.player or source.armies < 2:
            return
        attacking = min(self.attack_dice, source.armies - 1, 3)
        defending = min(2, defender.armies)
        attacker_roll = sorted((random.randint(1, 6) for _ in range(attacking)), reverse=True)
        defender_roll = sorted((random.randint(1, 6) for _ in range(defending)), reverse=True)
        losses = [0, 0]
        for attack_die, defend_die in zip(attacker_roll, defender_roll):
            if attack_die > defend_die:
                defender.armies -= 1
                losses[1] += 1
            else:
                source.armies -= 1
                losses[0] += 1
        self.last_roll = (attacker_roll, defender_roll)
        self.log(
            f"{source.name} {attacker_roll} vs {defender.name} {defender_roll}: "
            f"{losses[0]} attacker / {losses[1]} defender lost."
        )
        if defender.armies == 0:
            old_owner = defender.owner
            defender.owner = self.player
            moved = min(attacking, source.armies - 1)
            source.armies -= moved
            defender.armies = moved
            self.log(f"{self.players[self.player]} captured {defender.name}!")
            if self.owned_count(old_owner) == 0:
                self.log(f"{self.players[old_owner]} has been eliminated.")
            if self.owned_count(self.player) == len(self.territories):
                self.winner = self.player
                self.phase = "game_over"
                self.log(f"{self.players[self.player]} conquered the world!")
            self.selected = None
            self.target = None

    def fortify(self):
        if self.phase != "fortify" or self.selected is None or self.target is None:
            return
        source = self.territories[self.selected]
        destination = self.territories[self.target]
        if (source.owner != self.player or destination.owner != self.player
                or destination.name not in source.neighbors or source.armies < 2):
            return
        moved = min(self.fortify_count, source.armies - 1)
        source.armies -= moved
        destination.armies += moved
        self.log(f"Moved {moved} {('army' if moved == 1 else 'armies')} to {destination.name}.")
        self.selected = None
        self.target = None
        self.next_player()


def text(surface, value, position, size=16, color=TEXT, font=None):
    font = font or pygame.font.Font(None, size)
    surface.blit(font.render(str(value), True, color), position)


def draw_button(surface, rect, label, active=True, accent=False, small=False):
    shadow = rect.move(0, 3)
    pygame.draw.rect(surface, (8, 14, 23), shadow, border_radius=9)
    color = (39, 68, 87) if active else (30, 39, 53)
    if accent and active:
        color = (40, 125, 108)
    pygame.draw.rect(surface, color, rect, border_radius=9)
    pygame.draw.line(surface, (92, 130, 148) if active else (42, 51, 65),
                     (rect.left + 10, rect.top + 1), (rect.right - 10, rect.top + 1), 1)
    pygame.draw.rect(surface, (74, 103, 126) if active else (42, 51, 65), rect, 1, border_radius=9)
    font = pygame.font.Font(None, 18 if small else 21)
    label_surface = font.render(label, True, TEXT if active else MUTED)
    surface.blit(label_surface, label_surface.get_rect(center=rect.center))


def draw_menu(surface):
    surface.fill(BACKGROUND)
    for radius, color in ((260, (19, 42, 57)), (190, (22, 49, 64)), (115, (26, 56, 70))):
        pygame.draw.circle(surface, color, (1160, 140), radius, 1)
    for radius, color in ((300, (20, 38, 57)), (220, (22, 45, 63)), (145, (25, 52, 69))):
        pygame.draw.circle(surface, color, (180, 760), radius, 1)
    randomizer = random.Random(28)
    for _ in range(90):
        x = randomizer.randrange(WIDTH)
        y = randomizer.randrange(HEIGHT)
        radius = randomizer.choice((1, 1, 2))
        pygame.draw.circle(surface, (39, 61, 77), (x, y), radius)
    text(surface, "THE CLASSIC STRATEGY GAME", (108, 145), 18, ACCENT)
    title_font = pygame.font.Font(None, 94)
    title = title_font.render("RISK", True, TEXT)
    shadow = title_font.render("RISK", True, (36, 67, 83))
    surface.blit(shadow, (108, 176))
    surface.blit(title, (104, 170))
    pygame.draw.rect(surface, ACCENT, pygame.Rect(110, 251, 115, 3), border_radius=2)
    text(surface, "A strategic game of territory, timing, and a little luck.", (110, 251), 25, MUTED)
    text(surface, "Conquer every territory to win.", (110, 293), 21, MUTED)
    card = pygame.Rect(110, 380, 660, 240)
    pygame.draw.rect(surface, (7, 13, 23), card.move(0, 6), border_radius=18)
    pygame.draw.rect(surface, PANEL, card, border_radius=18)
    pygame.draw.rect(surface, (52, 72, 93), card, 1, border_radius=18)
    text(surface, "Choose your table", (146, 413), 30)
    text(surface, "Local pass-and-play · 2–6 players", (146, 451), 19, MUTED)
    buttons = []
    for i, count in enumerate(range(2, 7)):
        rect = pygame.Rect(146 + i * 116, 500, 94, 72)
        draw_button(surface, rect, f"{count} PLAYERS", True, accent=count == 2, small=True)
        buttons.append((rect, count))
    return buttons


def rounded_label(surface, rect, label, bg, fg=TEXT, size=13):
    pygame.draw.rect(surface, bg, rect, border_radius=7)
    rendered = pygame.font.Font(None, size).render(label, True, fg)
    surface.blit(rendered, rendered.get_rect(center=rect.center))


def draw_board(surface, game, buttons, mouse_pos, zoom=1.0, offset=(0, 0)):
    if MAP_ART is None:
        surface.fill(BACKGROUND)
        pygame.draw.rect(surface, PANEL, MAP_RECT, border_radius=20)
    else:
        surface.fill(BACKGROUND)
        surface.blit(get_map_view(zoom, offset), MAP_RECT.topleft)

    previous_clip = surface.get_clip()
    surface.set_clip(MAP_RECT)
    drawn = set()
    for name, territory in game.territories.items():
        for neighbor_name in territory.neighbors:
            key = tuple(sorted((name, neighbor_name)))
            if key in drawn or neighbor_name not in game.territories:
                continue
            drawn.add(key)
            other = game.territories[neighbor_name]
            if game.phase == "attack" and game.selected == name and other.owner != game.player:
                draw_map_route(surface, territory.pos, other.pos, (8, 16, 25), 8, zoom, offset)
                draw_map_route(surface, territory.pos, other.pos, (247, 126, 112), 3, zoom, offset)
                continue
            if game.phase == "attack" and game.selected == neighbor_name and territory.owner != game.player:
                draw_map_route(surface, territory.pos, other.pos, (8, 16, 25), 8, zoom, offset)
                draw_map_route(surface, territory.pos, other.pos, (247, 126, 112), 3, zoom, offset)
                continue
            antarctic_route = (
                territory.continent == "Antarctica"
                or other.continent == "Antarctica"
            )
            ocean_route = (
                territory.continent == "Pacific Ocean"
                or other.continent == "Pacific Ocean"
            )
            if antarctic_route or ocean_route:
                draw_map_route(surface, territory.pos, other.pos, (13, 20, 33), 7, zoom, offset)
                draw_map_route(surface, territory.pos, other.pos, (135, 205, 230), 3, zoom, offset)
            else:
                draw_map_route(surface, territory.pos, other.pos, LINE, 2, zoom, offset)

    hovered = None
    map_mouse = screen_to_map(mouse_pos, zoom, offset)
    for name, territory in game.territories.items():
        color = PLAYER_COLORS[territory.owner]
        screen_pos = map_to_screen(territory.pos, zoom, offset)
        radius = max(7, round(TERRITORY_RADIUS * zoom))
        distance = pygame.Vector2(map_mouse).distance_to(territory.pos)
        if MAP_RECT.collidepoint(mouse_pos) and distance <= TERRITORY_RADIUS + 5 / zoom:
            hovered = name
        shadow_pos = (screen_pos[0], screen_pos[1] + max(2, round(3 * zoom)))
        pygame.draw.circle(surface, (7, 12, 20), shadow_pos, radius + max(1, round(2 * zoom)))
        pygame.draw.circle(surface, tuple(max(0, c - 52) for c in color),
                           screen_pos, radius + 1)
        pygame.draw.circle(surface, color, (screen_pos[0], screen_pos[1] - 1), radius - 1)
        pygame.draw.circle(surface, tuple(min(255, c + 32) for c in color),
                           (screen_pos[0], screen_pos[1] - 2), max(1, radius - 5), 1)
        if name == game.selected:
            pygame.draw.circle(surface, (39, 112, 101), screen_pos, radius + max(2, round(9 * zoom)), max(1, round(5 * zoom)))
            pygame.draw.circle(surface, ACCENT, screen_pos, radius + max(2, round(7 * zoom)), max(1, round(2 * zoom)))
        elif name == game.target:
            pygame.draw.circle(surface, (255, 230, 171), screen_pos, radius + max(2, round(7 * zoom)), max(1, round(2 * zoom)))
        if hovered == name:
            pygame.draw.circle(surface, (255, 255, 255), screen_pos, radius + max(2, round(4 * zoom)), 1)
        pygame.draw.circle(surface, (240, 247, 250), screen_pos, radius, max(1, round(zoom)))
        troop_rect = pygame.Rect(0, 0, max(20, round(26 * zoom)), max(15, round(18 * zoom)))
        troop_rect.center = screen_pos
        pygame.draw.rect(surface, (10, 19, 30), troop_rect.move(0, 1), border_radius=8)
        pygame.draw.rect(surface, (16, 29, 42), troop_rect, border_radius=8)
        pygame.draw.rect(surface, (80, 105, 123), troop_rect, 1, border_radius=8)
        troop_text = pygame.font.Font(None, max(15, round(19 * zoom))).render(str(territory.armies), True, TEXT)
        surface.blit(troop_text, troop_text.get_rect(center=screen_pos))
        short = TERRITORY_LABELS[territory.name]
        label = pygame.font.Font(None, max(12, min(24, round(14 * zoom)))).render(short, True, (222, 230, 239))
        label_y = screen_pos[1] + radius + max(2, round(3 * zoom))
        surface.blit(label, label.get_rect(center=(screen_pos[0], label_y)))

    zoom_badge = pygame.Rect(MAP_RECT.right - 120, MAP_RECT.top + 13, 104, 27)
    pygame.draw.rect(surface, (12, 24, 37), zoom_badge, border_radius=8)
    pygame.draw.rect(surface, (53, 78, 99), zoom_badge, 1, border_radius=8)
    zoom_label = pygame.font.Font(None, 17).render(
        f"{round(zoom * 100)}%  ·  0 RESET", True, (201, 216, 225)
    )
    surface.blit(zoom_label, zoom_label.get_rect(center=zoom_badge.center))
    text(surface, "SCROLL TO ZOOM  ·  DRAG TO PAN  ·  0 RESET",
         (MAP_RECT.left + 18, MAP_RECT.bottom - 25),
         14, (135, 164, 183))
    surface.set_clip(previous_clip)

    pygame.draw.rect(surface, (7, 13, 23), PANEL_RECT.move(0, 6), border_radius=18)
    pygame.draw.rect(surface, PANEL, PANEL_RECT, border_radius=18)
    pygame.draw.rect(surface, (53, 74, 96), PANEL_RECT, 1, border_radius=18)
    current_color = PLAYER_COLORS[game.player]
    text(surface, "YOUR TURN", (PANEL_RECT.x + 20, PANEL_RECT.y + 19), 15, ACCENT)
    text(surface, game.players[game.player], (PANEL_RECT.x + 20, PANEL_RECT.y + 41), 29, current_color)
    text(surface, f"{game.phase.upper()} PHASE", (PANEL_RECT.x + 20, PANEL_RECT.y + 80), 16, MUTED)

    card_rect = pygame.Rect(PANEL_RECT.x + 16, PANEL_RECT.y + 116, 274, 65)
    pygame.draw.rect(surface, (16, 26, 41), card_rect.move(0, 2), border_radius=12)
    pygame.draw.rect(surface, PANEL_LIGHT, card_rect, border_radius=12)
    pygame.draw.rect(surface, (58, 82, 103), card_rect, 1, border_radius=12)
    text(surface, "ARMIES TO PLACE", (PANEL_RECT.x + 30, PANEL_RECT.y + 128), 13, MUTED)
    text(surface, game.pool if game.phase in ("setup", "reinforce") else "—",
         (PANEL_RECT.x + 30, PANEL_RECT.y + 145), 26, ACCENT)
    text(surface, "SELECTED", (PANEL_RECT.x + 154, PANEL_RECT.y + 128), 13, MUTED)
    selected_text = game.selected or "None"
    text(surface, selected_text[:17], (PANEL_RECT.x + 154, PANEL_RECT.y + 148), 16, TEXT)

    text(surface, "TABLE", (PANEL_RECT.x + 20, PANEL_RECT.y + 198), 14, MUTED)
    y = PANEL_RECT.y + 220
    for i in range(game.player_count):
        owned = game.owned_count(i)
        pygame.draw.circle(surface, PLAYER_COLORS[i], (PANEL_RECT.x + 29, y + 9), 6)
        text(surface, game.players[i], (PANEL_RECT.x + 44, y), 16,
             PLAYER_COLORS[i] if i == game.player else TEXT)
        text(surface, f"{owned:02d}", (PANEL_RECT.x + 245, y), 16, MUTED)
        y += 20

    y += 7
    text(surface, "CONTINENTS", (PANEL_RECT.x + 20, y), 14, MUTED)
    y += 24
    for continent, bonus in CONTINENT_BONUSES.items():
        owner = None
        members = [t for t in game.territories.values() if t.continent == continent]
        if members and all(t.owner == members[0].owner for t in members):
            owner = members[0].owner
        pygame.draw.circle(surface, CONTINENT_COLORS[continent], (PANEL_RECT.x + 27, y + 8), 6)
        text(surface, continent, (PANEL_RECT.x + 42, y), 15, TEXT if owner == game.player else MUTED)
        text(surface, f"+{bonus}", (PANEL_RECT.x + 254, y), 15,
             PLAYER_COLORS[owner] if owner is not None else MUTED)
        y += 18

    log_y = PANEL_RECT.y + 492
    text(surface, "BATTLE LOG", (PANEL_RECT.x + 20, log_y), 14, MUTED)
    for i, line in enumerate(game.logs[-3:]):
        words = line.split()
        wrapped, current = [], ""
        for word in words:
            if len(current) + len(word) + 1 > 32:
                wrapped.append(current)
                current = word
            else:
                current = f"{current} {word}".strip()
        if current:
            wrapped.append(current)
        for j, part in enumerate(wrapped[:2]):
            text(surface, part, (PANEL_RECT.x + 20, log_y + 24 + i * 29 + j * 13), 14, TEXT)

    control_y = PANEL_RECT.y + 611
    if game.phase == "setup":
        text(surface, "Click your territories to place armies.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        text(surface, "The next player starts automatically.", (PANEL_RECT.x + 20, control_y + 20), 14, MUTED)
    elif game.phase == "reinforce":
        text(surface, "Select a territory to deploy.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        text(surface, "Then attack or end the attack phase.", (PANEL_RECT.x + 20, control_y + 20), 14, MUTED)
    elif game.phase == "attack":
        text(surface, "ATTACK DICE", (PANEL_RECT.x + 20, control_y), 13, MUTED)
        for count, rect in buttons["dice"]:
            draw_button(surface, rect, str(count), game.attack_dice == count, accent=game.attack_dice == count, small=True)
        draw_button(surface, buttons["roll"], "ROLL DICE", game.selected is not None and game.target is not None, accent=True)
        draw_button(surface, buttons["end_attack"], "END ATTACK", True)
        text(surface, "Select a territory, then an enemy neighbor.", (PANEL_RECT.x + 20, PANEL_RECT.y + 712), 13, MUTED)
    elif game.phase == "fortify":
        text(surface, "ARMIES TO MOVE", (PANEL_RECT.x + 20, control_y), 13, MUTED)
        for count, rect in buttons["fortify_count"]:
            draw_button(surface, rect, str(count), game.fortify_count == count,
                        accent=game.fortify_count == count, small=True)
        draw_button(surface, buttons["fortify"], "FORTIFY", game.selected is not None and game.target is not None, accent=True)
        draw_button(surface, buttons["end_fortify"], "SKIP / END TURN", True)
        text(surface, "Select two connected territories you own.", (PANEL_RECT.x + 20, PANEL_RECT.y + 712), 13, MUTED)

    if hovered:
        territory = game.territories[hovered]
        label = f"{territory.name} · {territory.armies} armies"
        tooltip = pygame.font.Font(None, 18).render(label, True, TEXT)
        box = tooltip.get_rect(topleft=(mouse_pos[0] + 15, mouse_pos[1] + 10)).inflate(16, 10)
        box.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))
        pygame.draw.rect(surface, (9, 15, 25), box, border_radius=6)
        surface.blit(tooltip, (box.x + 8, box.y + 5))

    if game.phase == "game_over":
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 10, 18, 185))
        surface.blit(overlay, (0, 0))
        title = pygame.font.Font(None, 72).render(f"{game.players[game.winner]} WINS!", True, TEXT)
        surface.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 25)))
        subtitle = pygame.font.Font(None, 27).render("Press R to play again · Esc to quit", True, MUTED)
        surface.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))


def make_buttons():
    x = PANEL_RECT.x + 18
    return {
        "dice": [(i, pygame.Rect(x + (i - 1) * 47, PANEL_RECT.y + 631, 39, 30))
                 for i in range(1, 4)],
        "roll": pygame.Rect(x, PANEL_RECT.y + 669, 130, 37),
        "end_attack": pygame.Rect(x + 140, PANEL_RECT.y + 669, 130, 37),
        "fortify_count": [(i, pygame.Rect(x + (i - 1) * 47, PANEL_RECT.y + 631, 39, 30))
                          for i in range(1, 4)],
        "fortify": pygame.Rect(x, PANEL_RECT.y + 669, 130, 37),
        "end_fortify": pygame.Rect(x + 140, PANEL_RECT.y + 669, 130, 37),
    }


def main():
    global MAP_ART, MAP_VIEW_CACHE, MAP_VIEW_CACHE_KEY
    pygame.init()
    pygame.display.set_caption("Risk")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    MAP_ART = build_map_art()
    clock = pygame.time.Clock()
    game = None
    menu_buttons = draw_menu(screen)
    pygame.display.flip()
    running = True
    buttons = make_buttons()
    zoom = 1.0
    map_offset = (0, 0)
    pan_position = None

    while running:
        mouse_pos = pygame.mouse.get_pos()
        if game is None:
            menu_buttons = draw_menu(screen)
        else:
            draw_board(screen, game, buttons, mouse_pos, zoom, map_offset)
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r and game is not None and game.phase == "game_over":
                    game = None
                elif event.key in (pygame.K_0, pygame.K_KP0):
                    zoom, map_offset = 1.0, (0, 0)
                    MAP_VIEW_CACHE = None
                    MAP_VIEW_CACHE_KEY = None
                elif event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                    zoom, map_offset = zoom_map(
                        zoom, map_offset, zoom * 1.2, MAP_RECT.center
                    )
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    zoom, map_offset = zoom_map(
                        zoom, map_offset, zoom / 1.2, MAP_RECT.center
                    )
                elif game is not None and event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    count = event.key - pygame.K_0
                    if game.phase == "attack":
                        game.attack_dice = count
                    elif game.phase == "fortify":
                        game.fortify_count = count
            elif event.type == pygame.MOUSEWHEEL:
                anchor = pygame.mouse.get_pos()
                if MAP_RECT.collidepoint(anchor):
                    zoom, map_offset = zoom_map(
                        zoom, map_offset, zoom * (1.2 ** event.y), anchor
                    )
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (2, 3):
                if MAP_RECT.collidepoint(event.pos):
                    pan_position = event.pos
            elif event.type == pygame.MOUSEMOTION and pan_position is not None:
                dx = event.pos[0] - pan_position[0]
                dy = event.pos[1] - pan_position[1]
                map_offset = clamp_map_offset(
                    (map_offset[0] + dx, map_offset[1] + dy), zoom
                )
                pan_position = event.pos
            elif event.type == pygame.MOUSEBUTTONUP and event.button in (2, 3):
                pan_position = None
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game is None:
                    for rect, count in menu_buttons:
                        if rect.collidepoint(event.pos):
                            game = RiskGame(count)
                            break
                else:
                    clicked = None
                    if MAP_RECT.collidepoint(event.pos):
                        map_click = screen_to_map(event.pos, zoom, map_offset)
                        for name, territory in game.territories.items():
                            if pygame.Vector2(map_click).distance_to(territory.pos) <= TERRITORY_RADIUS + 4 / zoom:
                                clicked = name
                                break
                    if clicked:
                        game.select(clicked)
                    if game.phase == "attack":
                        for count, rect in buttons["dice"]:
                            if rect.collidepoint(event.pos):
                                game.attack_dice = count
                        if buttons["roll"].collidepoint(event.pos):
                            game.roll_attack()
                        elif buttons["end_attack"].collidepoint(event.pos):
                            game.phase = "fortify"
                            game.selected = None
                            game.target = None
                            game.log("Move armies between adjacent territories, or end your turn.")
                    elif game.phase == "fortify":
                        for count, rect in buttons["fortify_count"]:
                            if rect.collidepoint(event.pos):
                                game.fortify_count = count
                        if buttons["fortify"].collidepoint(event.pos):
                            game.fortify()
                        elif buttons["end_fortify"].collidepoint(event.pos):
                            game.next_player()

        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()

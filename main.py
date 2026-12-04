import json
import random
import sys
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import pygame


WIDTH, HEIGHT = 1540, 820
MAP_RECT = pygame.Rect(28, 82, 1070, 700)
PANEL_RECT = pygame.Rect(1120, 24, 306, 772)
TURN_POPUP_RECT = pygame.Rect(WIDTH // 2 - 230, HEIGHT // 2 - 95, 460, 190)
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
CONNECTION_COLOR = (174, 197, 205)
SPECIAL_LAND_LINKS = frozenset({
    frozenset(("Argentina", "Antarctic Peninsula")),
    frozenset(("Wilkes Land", "Eastern Australia")),
    frozenset(("South Africa", "Enderby Land")),
    frozenset(("North Africa", "Brazil")),
})
MAP_ART = None
MAP_VIEW_CACHE_KEY = None
MAP_VIEW_CACHE = None
TERRITORY_VIEW_CACHE_KEY = None
TERRITORY_VIEW_CACHE = None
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
    "North America": 15,
    "South America": 6,
    "Europe": 15,
    "Africa": 9,
    "Asia": 21,
    "Australia": 6,
    "Antarctica": 9,
}


@dataclass(frozen=True)
class TroopType:
    cost: int
    attack_dice: int
    defense_dice: int


TROOP_TYPES = {
    "tank": TroopType(3, 3, 3),
    "battleship": TroopType(9, 2, 4),
    "fighter plane": TroopType(15, 5, 1),
    "infantry": TroopType(1, 1, 1),
    "bomber": TroopType(18, 7, 0),
    "submarine": TroopType(15, 0, 0),
    "aircraft carrier": TroopType(18, 0, 0),
    "materials ferry": TroopType(3, 0, 0),
}
TROOP_ORDER = tuple(TROOP_TYPES)
BATTLE_ORDER = ("tank", "battleship", "fighter plane")
SUPPORT_TYPES = frozenset(("submarine", "aircraft carrier", "materials ferry"))
AIR_TYPES = ("fighter plane", "bomber")
AIR_CAPACITY_PER_CARRIER = 3
SUPPLY_DEPOT_COST = 24
FACTORY_COST = 30
FACTORY_PRODUCTION = 2
HOSPITAL_COST = 24
SUBMARINE_LIMIT = 2
TROOP_LIMITS = {
    "tank": 8, "battleship": 6, "fighter plane": 5, "bomber": 4,
    "submarine": SUBMARINE_LIMIT, "aircraft carrier": 3,
}
TROOP_BUTTON_LABELS = {
    "tank": "Tank", "battleship": "Ship", "fighter plane": "Ftr",
    "infantry": "Inf", "bomber": "Bomb", "submarine": "Sub", "aircraft carrier": "Car",
    "materials ferry": "Fry",
}
RETREAT_LABELS = {
    "infantry": "infantry", "bomber": "bombers", "submarine": "submarines",
    "battleship": "battleships", "aircraft carrier": "aircraft carriers",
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


def map_source_rect(zoom, offset):
    source_width = MAP_RECT.width / zoom
    source_height = MAP_RECT.height / zoom
    source_left = MAP_RECT.centerx - (MAP_RECT.width / 2 + offset[0]) / zoom
    source_top = MAP_RECT.centery - (MAP_RECT.height / 2 + offset[1]) / zoom
    source_rect = pygame.Rect(
        round(source_left), round(source_top),
        round(source_width), round(source_height)
    )
    source_rect.clamp_ip(MAP_RECT)
    return source_rect


def get_map_view(zoom, offset):
    global MAP_VIEW_CACHE_KEY, MAP_VIEW_CACHE
    key = (round(zoom, 3), round(offset[0]), round(offset[1]))
    if MAP_VIEW_CACHE_KEY == key and MAP_VIEW_CACHE is not None:
        return MAP_VIEW_CACHE
    source_rect = map_source_rect(zoom, offset)
    crop = MAP_ART.subsurface(source_rect)
    MAP_VIEW_CACHE = pygame.transform.smoothscale(crop, MAP_RECT.size)
    MAP_VIEW_CACHE_KEY = key
    return MAP_VIEW_CACHE


def clip_polygon(polygon, normal_x, normal_y, limit):
    if not polygon:
        return []

    clipped = []
    previous = polygon[-1]
    previous_distance = limit - normal_x * previous[0] - normal_y * previous[1]
    for current in polygon:
        current_distance = limit - normal_x * current[0] - normal_y * current[1]
        if (current_distance >= 0) != (previous_distance >= 0):
            fraction = previous_distance / (previous_distance - current_distance)
            clipped.append((
                previous[0] + fraction * (current[0] - previous[0]),
                previous[1] + fraction * (current[1] - previous[1]),
            ))
        if current_distance >= 0:
            clipped.append(current)
        previous = current
        previous_distance = current_distance
    return clipped


@lru_cache(maxsize=1)
def load_countries():
    map_data_path = Path(__file__).parent / "assets" / "world_countries.json"
    with map_data_path.open(encoding="utf-8") as map_file:
        return json.load(map_file)


@lru_cache(maxsize=1)
def territory_shapes():
    territories = build_base_territories()
    def region(continent):
        return "Eurasia and Australia" if continent in ("Europe", "Asia", "Australia") else continent

    continents = {
        region(continent): pygame.Surface(MAP_RECT.size, pygame.SRCALPHA)
        for continent in CONTINENT_COLORS
    }
    for country in load_countries():
        for polygon in country["polygons"]:
            points = [
                (x - MAP_RECT.left, y - MAP_RECT.top)
                for x, y in (project_coordinates(lon, lat) for lon, lat in polygon)
            ]
            if len(points) >= 3:
                pygame.draw.polygon(continents[region(country["continent"])], (255, 255, 255, 255), points)

    continent_masks = {name: pygame.mask.from_surface(surface) for name, surface in continents.items()}
    all_land = pygame.Mask(MAP_RECT.size)
    for mask in continent_masks.values():
        all_land.draw(mask, (0, 0))

    bounds = MAP_RECT.inflate(-4, -4)
    bounds_polygon = [(bounds.left, bounds.top), (bounds.right, bounds.top),
                      (bounds.right, bounds.bottom), (bounds.left, bounds.bottom)]
    map_width = MAP_RECT.width - 2 * MAP_LONGITUDE_INSET
    shapes = {}
    for territory in territories.values():
        shape_surface = pygame.Surface(MAP_RECT.size, pygame.SRCALPHA)
        if territory.is_ocean:
            x, y = territory.pos
            points = [(x - 26, y), (x - 13, y - 22), (x + 13, y - 22),
                      (x + 26, y), (x + 13, y + 22), (x - 13, y + 22)]
            pygame.draw.polygon(shape_surface, (255, 255, 255, 255),
                                [(x - MAP_RECT.left, y - MAP_RECT.top) for x, y in points])
            shape = pygame.mask.from_surface(shape_surface)
            shape.erase(all_land, (0, 0))
        else:
            same_continent = [t for t in territories.values()
                              if not t.is_ocean and region(t.continent) == region(territory.continent)]
            for shift in (-map_width, 0, map_width):
                site_x, site_y = territory.pos[0] + shift, territory.pos[1]
                polygon = bounds_polygon
                for other in same_continent:
                    for other_shift in (-map_width, 0, map_width):
                        other_x, other_y = other.pos[0] + other_shift, other.pos[1]
                        if other.name == territory.name and other_shift == shift:
                            continue
                        limit = (other_x ** 2 + other_y ** 2 - site_x ** 2 - site_y ** 2) / 2
                        polygon = clip_polygon(polygon, other_x - site_x, other_y - site_y, limit)
                        if not polygon:
                            break
                    if not polygon:
                        break
                if len(polygon) >= 3:
                    pygame.draw.polygon(shape_surface, (255, 255, 255, 255),
                                        [(x - MAP_RECT.left, y - MAP_RECT.top) for x, y in polygon])
            shape = pygame.mask.from_surface(shape_surface).overlap_mask(
                continent_masks[region(territory.continent)], (0, 0)
            )
        interior = shape.copy()
        for offset in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            interior = interior.overlap_mask(shape, offset)
        border = shape.copy()
        border.erase(interior, (0, 0))
        shapes[territory.name] = (shape, border)
    return shapes


def territory_at(point, territories):
    if not MAP_RECT.collidepoint(point):
        return None
    # Army markers remain selectable even when their center is offshore.
    markers = sorted(
        ((point[0] - t.pos[0]) ** 2 + (point[1] - t.pos[1]) ** 2, t.name)
        for t in territories.values()
    )
    if markers[0][0] <= 9 ** 2:
        return markers[0][1]
    x, y = int(point[0] - MAP_RECT.left), int(point[1] - MAP_RECT.top)
    return next((name for name, (shape, _) in territory_shapes().items()
                 if shape.get_at((x, y))), None)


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

    art.set_clip(MAP_RECT.inflate(-4, -4))
    rng = random.Random(12)
    for country in load_countries():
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
    troops: dict = field(default_factory=lambda: {kind: 0 for kind in TROOP_ORDER})
    materials: int = 0
    ferries_moved: int = 0
    supply_depots: int = 0
    factories: int = 0
    hospitals: int = 0

    @property
    def armies(self):
        return sum(self.troops.values())

    @property
    def holding_troops(self):
        return sum(count for kind, count in self.troops.items() if kind not in SUPPORT_TYPES)

    @property
    def is_ocean(self):
        return self.continent == "Pacific Ocean" or self.name == "Hawaii"

    def allows(self, kind):
        return kind in ("fighter plane", "bomber", "materials ferry") or (
            kind in ("battleship", "submarine", "aircraft carrier")
            if self.is_ocean else kind in ("tank", "infantry")
        )

    def starting_type(self):
        return "battleship" if self.is_ocean else "tank"

    def room_for(self, kind, count):
        limit = TROOP_LIMITS.get(kind)
        if limit is not None:
            limit += self.supply_depots
        if kind in AIR_TYPES:
            other = next(air for air in AIR_TYPES if air != kind)
            extra = max(0, self.troops["aircraft carrier"] * AIR_CAPACITY_PER_CARRIER
                        - max(0, self.troops[other] - TROOP_LIMITS[other] - self.supply_depots))
            limit += extra
        return count if limit is None else min(count, max(0, limit - self.troops[kind]))

    def movable_carriers(self):
        extra_air = sum(max(0, self.troops[kind] - TROOP_LIMITS[kind] - self.supply_depots)
                        for kind in AIR_TYPES)
        required = (extra_air + AIR_CAPACITY_PER_CARRIER - 1) // AIR_CAPACITY_PER_CARRIER
        return max(0, self.troops["aircraft carrier"] - required)


def build_base_territories():
    rows = [
        ("Alaska", "North America", -150, 64, "Northwest Territory Alberta Kamchatka Hawaii"),
        ("Northwest Territory", "North America", -118, 67, "Alaska Alberta Ontario Greenland"),
        ("Greenland", "North America", -42, 73, "Northwest Territory Ontario Quebec Iceland"),
        ("Alberta", "North America", -114, 55, "Alaska Northwest Territory Ontario Western United States"),
        ("Ontario", "North America", -85, 50, "Northwest Territory Greenland Alberta Quebec Western United States Eastern United States"),
        ("Quebec", "North America", -70, 53, "Greenland Ontario Eastern United States"),
        ("Western United States", "North America", -120, 39, "Alberta Ontario Eastern United States Central America Hawaii"),
        ("Eastern United States", "North America", -83, 38, "Ontario Quebec Western United States Central America"),
        ("Central America", "North America", -88, 15, "Western United States Eastern United States Venezuela"),
        ("Venezuela", "South America", -66, 8, "Central America Peru Brazil"),
        ("Peru", "South America", -75, -10, "Venezuela Brazil Argentina Tonga Trench"),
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
        ("South Africa", "Africa", 25, -29, "Congo East Africa Madagascar Queen Maud Land Enderby Land"),
        ("Madagascar", "Africa", 47, -20, "East Africa South Africa"),
        ("Ural", "Asia", 60, 55, "Ukraine Siberia China Afghanistan"),
        ("Siberia", "Asia", 100, 62, "Ural Yakutsk Irkutsk Mongolia China"),
        ("Yakutsk", "Asia", 130, 62, "Siberia Kamchatka Irkutsk"),
        ("Kamchatka", "Asia", 160, 56, "Alaska Yakutsk Irkutsk Mongolia Japan"),
        ("Hawaii", "North America", -155.6, 20, "Alaska Western United States Mariana Trench Tonga Trench"),
        ("Irkutsk", "Asia", 105, 53, "Siberia Yakutsk Kamchatka Mongolia"),
        ("Mongolia", "Asia", 105, 46, "Siberia Irkutsk Kamchatka Japan China"),
        ("Japan", "Asia", 139, 37, "Kamchatka Mongolia Mariana Trench"),
        ("Mariana Trench", "Pacific Ocean", 142, 12, "Japan New Guinea Tonga Trench Hawaii"),
        ("Tonga Trench", "Pacific Ocean", -175, -23, "New Guinea Mariana Trench Hawaii Peru Wilkes Land"),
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
        ("Antarctic Peninsula", "Antarctica", -65, -72, "Queen Maud Land Wilkes Land Argentina South Sandwich Trench"),
        ("Queen Maud Land", "Antarctica", 0, -72, "Antarctic Peninsula Enderby Land South Africa"),
        ("Enderby Land", "Antarctica", 50, -72, "Queen Maud Land Wilkes Land South Africa"),
        ("Wilkes Land", "Antarctica", 120, -72, "Enderby Land Antarctic Peninsula Eastern Australia Tonga Trench"),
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


@lru_cache(maxsize=1)
def land_border_links():
    territories = build_base_territories()
    shapes = territory_shapes()
    links = set()
    for territory in territories.values():
        if territory.is_ocean:
            continue
        shape = shapes[territory.name][0]
        for name in territory.neighbors:
            if territories[name].is_ocean:
                continue
            neighbor_shape = shapes[name][0]
            if (territory.name == "Iceland" or name == "Iceland"
                    or frozenset((territory.name, name)) in SPECIAL_LAND_LINKS or any(
                   shape.overlap_area(neighbor_shape, offset)
                   for offset in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))):
                links.add(frozenset((territory.name, name)))
    return frozenset(links)


def build_territories():
    territories = build_base_territories()
    borders = land_border_links()
    for territory in territories.values():
        territory.neighbors = tuple(
            name for name in territory.neighbors
            if territory.is_ocean or territories[name].is_ocean
            or frozenset((territory.name, name)) in borders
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
            territory.troops[territory.starting_type()] = 1
        self.start_pools = [
            self.STARTING_ARMIES[player_count] - self.owned_count(i)
            for i in range(player_count)
        ]
        self.player = 0
        self.phase = "setup"
        self.pool = self.start_pools[0]
        self.selected = None
        self.target = None
        self.troop_type = "tank"
        self.fortify_count = 1
        self.logs = ["Place your starting armies to begin."]
        self.last_roll = None
        self.winner = None
        self.pending_retreat = None
        self.pending_battle = None
        self.naval_battle = None
        self.naval_selection = {}
        self.unallocated_materials = 0
        self.allocation_player = None
        self.allocation_next_phase = None
        self.pending_capture_materials = None
        self.pending_ferry_cargo = None
        self.ferry_cargo_amount = 0
        self.ferry_cargo_next_phase = None
        self.turn_handoff = False

    def owned_count(self, player):
        return sum(t.owner == player for t in self.territories.values())

    def owned(self, player):
        return [t for t in self.territories.values() if t.owner == player]

    def material_total(self, player):
        return sum(t.materials for t in self.owned(player))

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
            self.turn_handoff = True
            return
        for offset in range(1, self.player_count + 1):
            candidate = (self.player + offset) % self.player_count
            if self.owned_count(candidate) > 0:
                self.player = candidate
                break
        self.begin_turn()
        self.turn_handoff = True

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
        owned = self.owned(self.player)
        for territory in owned:
            territory.materials += 1
            territory.ferries_moved = 0
        factory_income = FACTORY_PRODUCTION * sum(territory.factories for territory in owned)
        extra = max(0, 9 - len(owned)) + bonus + factory_income
        self.log(f"{self.players[self.player]}: {len(owned)} local materials and {extra} bonus materials.")
        if extra:
            self.start_allocation(self.player, extra, "reinforce")

    def start_allocation(self, player, amount, next_phase):
        if not self.owned(player):
            self.log(f"{amount} materials could not be redistributed; {self.players[player]} has no territories.")
            self.phase = next_phase
            return
        self.unallocated_materials = amount
        self.allocation_player = player
        self.allocation_next_phase = next_phase
        self.selected = None
        self.target = None
        self.phase = "allocate"
        self.log(f"{self.players[player]}: allocate {amount} materials to owned territories.")

    def allocate_materials(self, amount):
        if self.phase != "allocate" or amount <= 0:
            return
        if self.selected is None:
            self.log("Select a territory before allocating materials.")
            return
        territory = self.territories[self.selected]
        if territory.owner != self.allocation_player:
            self.log("Select a territory owned by the allocating player.")
            return
        moved = min(amount, self.unallocated_materials)
        territory.materials += moved
        self.unallocated_materials -= moved
        if not self.unallocated_materials:
            self.phase = self.allocation_next_phase
            self.allocation_player = None
            self.allocation_next_phase = None
            self.selected = None
            self.log("Material allocation complete.")

    def finish_capture_materials(self):
        if self.pending_ferry_cargo is not None:
            self.phase = "ferry_cargo"
            self.ferry_cargo_amount = 0
            self.ferry_cargo_next_phase = "capture"
            self.log("Choose materials to send with the ferries, then confirm.")
            return
        next_phase = "game_over" if self.winner is not None else "attack"
        self.selected = None
        self.target = None
        if self.pending_capture_materials is not None:
            player, amount = self.pending_capture_materials
            self.pending_capture_materials = None
            self.start_allocation(player, amount, next_phase)
        else:
            self.phase = next_phase

    def adjust_ferry_cargo(self, amount):
        if self.phase != "ferry_cargo":
            return
        source = self.territories[self.pending_ferry_cargo[0]]
        if amount == "all":
            self.ferry_cargo_amount = source.materials
        else:
            self.ferry_cargo_amount = max(0, min(source.materials, self.ferry_cargo_amount + amount))

    def confirm_ferry_cargo(self):
        if self.phase != "ferry_cargo":
            return
        source_name, destination_name = self.pending_ferry_cargo
        source, destination = self.territories[source_name], self.territories[destination_name]
        amount = self.ferry_cargo_amount
        source.materials -= amount
        destination.materials += amount
        self.log(f"Ferry moved {amount} materials from {source.name} to {destination.name}.")
        next_phase = self.ferry_cargo_next_phase
        self.pending_ferry_cargo = None
        self.ferry_cargo_next_phase = None
        self.ferry_cargo_amount = 0
        if next_phase == "capture":
            self.finish_capture_materials()
        else:
            self.phase = "ferry_relocate"
            self.selected = None
            self.target = None

    def relocate_ferry(self):
        if self.phase != "ferry_relocate" or self.selected is None or self.target is None:
            return
        source, destination = self.territories[self.selected], self.territories[self.target]
        if source.owner != self.player or destination.owner != self.player or source == destination:
            self.log("Choose two different friendly territories.")
            return
        if source.troops["materials ferry"] <= source.ferries_moved:
            self.log("No unmoved ferries in the selected territory.")
            return
        source.troops["materials ferry"] -= 1
        destination.troops["materials ferry"] += 1
        destination.ferries_moved += 1
        self.pending_ferry_cargo = (source.name, destination.name)
        self.ferry_cargo_next_phase = "relocate"
        self.ferry_cargo_amount = 0
        self.phase = "ferry_cargo"
        self.log("Choose materials to send with the ferry, then confirm.")

    def buy_troop(self):
        if self.phase != "reinforce":
            return
        if self.selected is None:
            self.log("Select an owned territory before buying troops.")
            return
        territory = self.territories[self.selected]
        kind = self.troop_type
        cost = TROOP_TYPES[kind].cost
        if territory.owner != self.player:
            self.log("Select an owned territory before buying troops.")
        elif not territory.allows(kind):
            self.log(f"{kind.title()} troops cannot be deployed in {territory.name}.")
        elif not territory.room_for(kind, 1):
            self.log(f"{territory.name} already has the maximum of {territory.troops[kind]} {kind} troops.")
        elif territory.materials < cost:
            self.log(f"Not enough local materials for {kind} troops (cost {cost}).")
        else:
            territory.troops[kind] += 1
            territory.materials -= cost
            self.log(f"Bought 1 {kind} in {territory.name} for {cost} materials.")

    def buy_supply_depot(self):
        self.buy_infrastructure("supply depot", "supply_depots", SUPPLY_DEPOT_COST)

    def buy_factory(self):
        self.buy_infrastructure("factory", "factories", FACTORY_COST)

    def buy_hospital(self):
        self.buy_infrastructure("hospital", "hospitals", HOSPITAL_COST)

    def buy_infrastructure(self, label, attribute, cost):
        if self.phase != "reinforce":
            self.log(f"A {label} can only be built during reinforcement.")
            return
        if self.selected is None or self.territories[self.selected].owner != self.player:
            self.log(f"Select an owned territory before building a {label}.")
            return
        territory = self.territories[self.selected]
        if territory.materials < cost:
            self.log(f"Not enough local materials for a {label} (cost {cost}).")
            return
        territory.materials -= cost
        setattr(territory, attribute, getattr(territory, attribute) + 1)
        self.log(f"Built a {label} in {territory.name} for {cost} materials.")

    def capture_carriers_to_move(self, source, destination, reserve):
        available = destination.room_for("aircraft carrier", source.troops["aircraft carrier"])
        for carriers in range(available, -1, -1):
            remaining = replace(source, troops=source.troops.copy())
            captured = replace(destination, troops=destination.troops.copy())
            remaining.troops["aircraft carrier"] -= carriers
            captured.troops["aircraft carrier"] += carriers
            for kind in AIR_TYPES:
                count = remaining.troops[kind] - (1 if kind == reserve else 0)
                moved = captured.room_for(kind, count)
                remaining.troops[kind] -= moved
                captured.troops[kind] += moved
            needed = sum(max(0, remaining.troops[kind] - TROOP_LIMITS[kind] - remaining.supply_depots)
                         for kind in AIR_TYPES)
            if needed <= remaining.troops["aircraft carrier"] * AIR_CAPACITY_PER_CARRIER:
                return carriers
        return 0

    def begin_material_transfer(self):
        if self.phase != "reinforce":
            return
        if self.selected is not None:
            self.phase = "transfer"
            self.target = None
            self.log("Choose how many materials to draw from connected friendly territories.")
        else:
            self.log("Select an owned territory before transferring materials.")

    def transfer_materials(self, amount):
        self.draw_connected_materials_to_selected(amount)

    def connected_friendly_territories(self, destination_name):
        destination = self.territories[destination_name]
        if destination.owner != self.player:
            return []
        seen = {destination_name}
        queue = [destination_name]
        connected = []
        while queue:
            name = queue.pop(0)
            territory = self.territories[name]
            for neighbor in territory.neighbors:
                neighbor_territory = self.territories[neighbor]
                if neighbor in seen or neighbor_territory.owner != self.player:
                    continue
                seen.add(neighbor)
                queue.append(neighbor)
                connected.append(neighbor)
        return connected

    def connected_material_pool(self, destination_name):
        return sum(self.territories[name].materials for name in self.connected_friendly_territories(destination_name))

    def draw_connected_materials_to_selected(self, amount):
        if self.phase != "transfer" or self.selected is None or amount <= 0:
            return
        destination = self.territories[self.selected]
        if destination.owner != self.player:
            self.log("Select an owned territory before transferring materials.")
            return
        remaining = amount
        moved = 0
        used_sources = 0
        for source_name in self.connected_friendly_territories(destination.name):
            source = self.territories[source_name]
            take = min(remaining, source.materials)
            if not take:
                continue
            source.materials -= take
            moved += take
            remaining -= take
            used_sources += 1
            if remaining == 0:
                break
        if not moved:
            self.log("No connected friendly territories have materials to transfer.")
            return
        destination.materials += moved
        plural = "territory" if used_sources == 1 else "territories"
        self.log(f"Transferred {moved} materials to {destination.name} from {used_sources} connected {plural}.")
        self.phase = "reinforce"
        self.target = None

    def end_reinforcement(self):
        if self.phase != "reinforce":
            return
        self.phase = "attack"
        self.selected = None
        self.target = None
        self.log("Reinforcement complete. Choose an attack or end the attack phase.")

    def attacking_force(self, source, destination):
        if source.armies < 2:
            return None, {}
        available = source.troops.copy()
        holding = [kind for kind in TROOP_ORDER if kind not in SUPPORT_TYPES and available[kind]]
        if not holding:
            return None, {}
        reserve = next(
            (kind for kind in holding if not destination.allows(kind)),
            min(holding, key=lambda kind: TROOP_TYPES[kind].cost),
        )
        available[reserve] -= 1
        for kind in TROOP_ORDER:
            if not destination.allows(kind):
                available[kind] = 0
        if not any(count for kind, count in available.items() if kind not in SUPPORT_TYPES):
            return reserve, {}
        return reserve, available

    def available_battleships(self, source, target):
        if not source.is_ocean or source.owner != self.player or source.name not in target.neighbors:
            return 0
        reserve = 1 if source.holding_troops == source.troops["battleship"] else 0
        if source.name == self.selected:
            reserve_kind, _ = self.attacking_force(source, target)
            reserve = 1 if reserve_kind == "battleship" else 0
        return max(0, source.troops["battleship"] - reserve)

    def naval_options(self):
        if self.target is None or self.territories[self.target].is_ocean:
            return {}
        target = self.territories[self.target]
        return {
            name: count for name in target.neighbors
            for count in (self.available_battleships(self.territories[name], target),)
            if count > 0
        }

    def choose_battleships(self, name):
        options = self.naval_options()
        if name not in options:
            self.log("Choose a highlighted friendly ocean with available battleships.")
            return
        self.naval_selection[name] = (self.naval_selection.get(name, 0) + 1) % (options[name] + 1)

    def begin_naval_battle(self):
        if self.phase != "naval_select":
            return
        selected = {name: count for name, count in self.naval_selection.items() if count}
        self.phase = "attack"
        if selected:
            source = self.territories[self.selected]
            target = self.territories[self.target]
            reserve, force = self.attacking_force(source, target)
            if not force or any(count > self.available_battleships(self.territories[name], target)
                                for name, count in selected.items()):
                self.log("The selected battleships or attacking force are no longer available.")
                self.naval_selection = {}
                return
            for name, count in selected.items():
                self.territories[name].troops["battleship"] -= count
            self.naval_battle = {"ships": selected, "reserve": reserve}
        self.naval_selection = {}
        self.roll_attack()

    def end_naval_battle(self):
        ships = sum(self.naval_battle["ships"].values())
        if ships:
            target = self.territories[self.target]
            destinations = [
                name for name in target.neighbors
                if self.territories[name].is_ocean and self.territories[name].owner == self.player
                and self.territories[name].room_for("battleship", ships)
            ]
            if destinations:
                self.pending_retreat = {
                    "source": self.target, "kind": "battleship", "count": ships,
                    "destinations": destinations,
                }
                self.phase = "retreat"
                self.log(f"Choose an adjacent friendly ocean for {ships} battleships.")
                return
            self.log(f"{ships} battleships could not withdraw and were lost.")
        self.naval_battle = None
        self.finish_capture_materials()

    def select(self, name):
        territory = self.territories[name]
        if self.phase == "allocate":
            if territory.owner == self.allocation_player:
                self.selected = name
            else:
                self.log("Select a territory owned by the allocating player.")
            return
        if self.phase == "transfer":
            if territory.owner == self.player:
                self.selected = name
                self.target = None
            else:
                self.log("Select an owned territory as the transfer destination.")
            return
        if self.phase == "naval_select":
            self.choose_battleships(name)
            return
        if self.phase == "retreat":
            self.choose_retreat(name)
            return
        if self.phase == "setup":
            if territory.owner == self.player and self.pool > 0:
                kind = territory.starting_type()
                if not territory.room_for(kind, 1):
                    self.log(f"{territory.name} already has the maximum of {territory.troops[kind]} {kind} troops.")
                    return
                territory.troops[kind] += 1
                self.pool -= 1
                self.start_pools[self.player] -= 1
                if self.pool == 0:
                    self.selected = None
                    self.log(f"{self.players[self.player]} finished setup.")
                    self.next_player()
                else:
                    self.selected = name
            return

        if self.phase == "reinforce":
            if territory.owner == self.player:
                self.selected = name
            return

        if self.phase == "ferry_relocate":
            if territory.owner != self.player:
                self.log("Choose a friendly territory.")
            elif self.selected is None:
                if territory.troops["materials ferry"] > territory.ferries_moved:
                    self.selected = name
                else:
                    self.log("Choose a territory with an unmoved ferry.")
            elif name == self.selected:
                self.selected = None
                self.target = None
            else:
                self.target = name
            return

        if self.phase == "attack":
            if self.naval_battle is not None:
                self.log("Resolve the current land battle before selecting another target.")
                return
            if self.selected is None or territory.owner == self.player:
                if territory.owner == self.player:
                    self.selected = name
                    self.target = None
                return
            source = self.territories[self.selected]
            if name in source.neighbors and territory.owner != self.player:
                _, attackers = self.attacking_force(source, territory)
                if sum(attackers.values()):
                    self.target = name
                    if self.naval_options():
                        self.naval_selection = {}
                        self.phase = "naval_select"
                        self.log("Choose battleships from highlighted oceans, then start the battle.")
                else:
                    self.target = None
                    self.log("No eligible troops can attack that territory while leaving a garrison.")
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
        if (source.owner != self.player or defender.owner == self.player
                or defender.name not in source.neighbors or source.armies < 2):
            return
        if self.naval_battle is not None:
            reserve = self.naval_battle["reserve"]
            attackers = source.troops.copy()
            attackers[reserve] -= 1
            for kind in TROOP_ORDER:
                if not defender.allows(kind):
                    attackers[kind] = 0
            attackers["battleship"] = sum(self.naval_battle["ships"].values())
        else:
            reserve, attackers = self.attacking_force(source, defender)
        if not sum(attackers.values()):
            self.log("No eligible troops can attack that territory while leaving a garrison.")
            return

        committed = attackers.copy()
        defenders = defender.troops.copy()
        pairs = sorted(
            ((attacker, defending) for attacker in BATTLE_ORDER for defending in BATTLE_ORDER),
            key=lambda pair: (
                abs(BATTLE_ORDER.index(pair[0]) - BATTLE_ORDER.index(pair[1])),
                BATTLE_ORDER.index(pair[0]), BATTLE_ORDER.index(pair[1]),
            ),
        )
        pairs[3:3] = [
            ("bomber", "fighter plane"), ("bomber", "tank"), ("bomber", "battleship"),
            ("infantry", "tank"), ("tank", "infantry"),
        ]
        self.last_roll = []
        losses = [0, 0]
        bombing_wins = 0
        hospital_evacuations = 0
        for attacking, defending in pairs:
            while attackers[attacking] and defenders[defending]:
                attackers[attacking] -= 1
                defenders[defending] -= 1
                attack_dice = TROOP_TYPES[attacking].attack_dice
                defense_dice = TROOP_TYPES[defending].defense_dice
                if defending == "battleship":
                    attack_dice += committed["submarine"]
                if attacking == "battleship":
                    defense_dice += defender.troops["submarine"]
                attack_roll = [random.randint(1, 6) for _ in range(attack_dice)]
                defense_roll = [random.randint(1, 6) for _ in range(defense_dice)]
                attacker_wins = sum(attack_roll) > sum(defense_roll)
                if attacker_wins:
                    defender.troops[defending] -= 1
                    if defending == "infantry" and defender.hospitals:
                        hospital_evacuations += 1
                    else:
                        losses[1] += 1
                    if attacking == "bomber" and defending == "tank":
                        bombing_wins += 1
                else:
                    if attacking == "battleship" and self.naval_battle is not None:
                        ships = self.naval_battle["ships"]
                        origin = next(name for name, count in ships.items() if count)
                        ships[origin] -= 1
                    else:
                        source.troops[attacking] -= 1
                    committed[attacking] -= 1
                    losses[0] += 1
                self.last_roll.append((attacking, attack_roll, defending, defense_roll, attacker_wins))
                if (self.naval_battle is not None
                        and not any(committed[kind] for kind in ("tank", "infantry", "fighter plane", "bomber"))):
                    break
            if (self.naval_battle is not None
                    and not any(committed[kind] for kind in ("tank", "infantry", "fighter plane", "bomber"))):
                break
        bombed = min(bombing_wins, defender.troops["infantry"])
        if bombed:
            defender.troops["infantry"] -= bombed
            defenders["infantry"] = min(defenders["infantry"], defender.troops["infantry"])
            losses[1] += bombed
        defender.troops["infantry"] += hospital_evacuations
        self.log(f"Battle: {losses[0]} attackers and {losses[1]} defenders lost.")
        if bombed:
            self.log(f"Bombers eliminated {bombed} infantry after the duels.")
        if self.last_roll:
            attacking, attack_roll, defending, defense_roll, attacker_wins = self.last_roll[-1]
            self.log(
                f"{attacking.title()} {sum(attack_roll)} vs {defending} {sum(defense_roll)}: "
                f"{'attacker' if attacker_wins else 'defender'} wins."
            )
        self.pending_battle = {
            "source": source.name,
            "defender": defender.name,
            "reserve": reserve,
            "attackers": committed,
            "unmatched_attackers": attackers["infantry"],
            "bombers_checked": False,
            "submarines_checked": False,
            "carriers_checked": False,
        }
        retreating_defenders = hospital_evacuations
        if (defenders["infantry"] and not committed["tank"]
                and sum(count for kind, count in committed.items() if kind not in SUPPORT_TYPES)
                and (self.naval_battle is None
                     or any(committed[kind] for kind in ("tank", "infantry", "fighter plane", "bomber")))):
            retreating_defenders += defenders["infantry"]
        if retreating_defenders and self.start_retreat(defender, retreating_defenders):
            return
        self.finish_battle()

    def start_retreat(self, territory, count, kind="infantry"):
        def eligible(candidates):
            return [
                name for name in candidates
                if name != territory.name and self.territories[name].owner == territory.owner
                and self.territories[name].allows(kind)
                and self.territories[name].room_for(kind, count)
            ]

        candidates = territory.neighbors if kind == "infantry" else self.territories
        destinations = eligible(candidates)
        if (kind == "infantry" and territory.hospitals and not destinations
                and self.pending_battle is not None
                and territory.name == self.pending_battle["defender"]):
            destinations = eligible(self.territories)
            if destinations:
                self.log(f"The hospital in {territory.name} enables a distant infantry retreat.")
        if kind in SUPPORT_TYPES:
            destinations = [
                name for name in destinations
                if self.territories[name].holding_troops
            ]
        label = RETREAT_LABELS[kind]
        if not destinations:
            territory.troops[kind] -= count
            self.log(f"{count} {label} in {territory.name} could not retreat and were lost.")
            return False
        self.pending_retreat = {
            "source": territory.name, "count": count, "destinations": destinations, "kind": kind,
        }
        self.phase = "retreat"
        self.log(f"{self.players[territory.owner]}: choose a retreat for {count} {label}.")
        return True

    def choose_retreat(self, name):
        retreat = self.pending_retreat
        if name not in retreat["destinations"]:
            self.log("Choose a highlighted friendly territory for the retreat.")
            return
        if retreat["kind"] == "battleship":
            destination = self.territories[name]
            moved = destination.room_for("battleship", retreat["count"])
            destination.troops["battleship"] += moved
            self.log(f"{moved} battleships withdrew to {name}.")
            remaining = moved
            for origin in self.naval_battle["ships"]:
                removed = min(remaining, self.naval_battle["ships"][origin])
                self.naval_battle["ships"][origin] -= removed
                remaining -= removed
            self.pending_retreat = None
            self.end_naval_battle()
            return
        source = self.territories[retreat["source"]]
        destination = self.territories[name]
        kind = retreat["kind"]
        moved = 1 if kind in SUPPORT_TYPES else destination.room_for(kind, retreat["count"])
        source.troops[kind] -= moved
        destination.troops[kind] += moved
        if source.name == self.pending_battle["source"]:
            self.pending_battle["attackers"][kind] -= moved
        label = RETREAT_LABELS[kind]
        self.log(f"{moved} {label} retreated to {name}.")
        self.pending_retreat = None
        remaining = retreat["count"] - moved
        if remaining and self.start_retreat(source, remaining, kind):
            return
        self.finish_battle()

    def finish_battle(self):
        battle = self.pending_battle
        source = self.territories[battle["source"]]
        defender = self.territories[battle["defender"]]
        self.phase = "attack"
        if (self.naval_battle is not None
                and not any(battle["attackers"][kind]
                            for kind in ("tank", "infantry", "fighter plane", "bomber"))):
            self.pending_battle = None
            self.log("No land or air attackers remain; the battleships must withdraw.")
            self.end_naval_battle()
            return
        surviving_attackers = sum(
            count for kind, count in battle["attackers"].items() if kind not in SUPPORT_TYPES
        )
        if (not battle["bombers_checked"] and defender.troops["bomber"]
                and defender.holding_troops == defender.troops["bomber"]
                and surviving_attackers):
            battle["bombers_checked"] = True
            if self.start_retreat(defender, defender.troops["bomber"], "bomber"):
                return
        if (not battle["submarines_checked"] and defender.troops["submarine"]
                and not defender.holding_troops and surviving_attackers):
            battle["submarines_checked"] = True
            if self.start_retreat(defender, defender.troops["submarine"], "submarine"):
                return
        if (not battle["carriers_checked"] and defender.troops["aircraft carrier"]
                and not defender.holding_troops and surviving_attackers):
            battle["carriers_checked"] = True
            if self.start_retreat(defender, defender.troops["aircraft carrier"], "aircraft carrier"):
                return
        count = battle["unmatched_attackers"]
        battle["unmatched_attackers"] = 0
        if count and defender.armies > defender.troops["materials ferry"] and not defender.troops["tank"]:
            if self.start_retreat(source, count):
                return
            battle["attackers"]["infantry"] -= count
        surviving_attackers = sum(
            count for kind, count in battle["attackers"].items() if kind not in SUPPORT_TYPES
        )
        landing_attackers = sum(
            battle["attackers"][kind] for kind in ("tank", "infantry", "fighter plane", "bomber")
        )
        reserve = battle["reserve"]
        self.pending_battle = None
        if self.naval_battle is not None and not landing_attackers:
            self.log("No land or air attackers remain; the battleships must withdraw.")
            self.end_naval_battle()
            return
        if defender.armies == defender.troops["materials ferry"] and surviving_attackers:
            old_owner = defender.owner
            if defender.materials:
                self.pending_capture_materials = (old_owner, defender.materials)
                defender.materials = 0
            destroyed = defender.troops["materials ferry"]
            if destroyed:
                defender.troops["materials ferry"] = 0
                defender.ferries_moved = 0
                self.log(f"{destroyed} defending materials ferries were destroyed.")
            defender.owner = self.player
            for kind in ("aircraft carrier",) + tuple(kind for kind in TROOP_ORDER if kind != "aircraft carrier"):
                if defender.allows(kind):
                    moved = source.troops[kind] - (1 if kind == reserve else 0)
                    moved = defender.room_for(kind, moved)
                    if kind == "aircraft carrier":
                        moved = self.capture_carriers_to_move(source, defender, reserve)
                    source.troops[kind] -= moved
                    defender.troops[kind] += moved
            if defender.troops["materials ferry"]:
                defender.ferries_moved = source.ferries_moved
                source.ferries_moved = 0
                self.pending_ferry_cargo = (source.name, defender.name)
            self.log(f"{self.players[self.player]} captured {defender.name}!")
            if self.owned_count(old_owner) == 0:
                self.log(f"{self.players[old_owner]} has been eliminated.")
            if self.owned_count(self.player) == len(self.territories):
                self.winner = self.player
                self.log(f"{self.players[self.player]} conquered the world!")
            if self.naval_battle is not None:
                self.end_naval_battle()
            else:
                self.finish_capture_materials()

    def fortify(self):
        if self.phase != "fortify" or self.selected is None or self.target is None:
            return
        source = self.territories[self.selected]
        destination = self.territories[self.target]
        if (source.owner != self.player or destination.owner != self.player
                or destination.name not in source.neighbors or source.armies < 2):
            return
        kind = self.troop_type
        if kind == "materials ferry":
            self.log("Use ferry relocation to move materials ferries.")
            return
        if not destination.allows(kind):
            self.log(f"{kind.title()} troops cannot move to {destination.name}.")
            return
        moved = min(self.fortify_count, source.armies - 1, source.troops[kind])
        moved = destination.room_for(kind, moved)
        if kind == "aircraft carrier":
            moved = min(moved, source.movable_carriers())
        if kind not in SUPPORT_TYPES and any(source.troops[support] for support in SUPPORT_TYPES):
            moved = min(moved, source.holding_troops - 1)
        if not moved:
            self.log(f"No {kind} troops can move: check garrison and destination capacity.")
            return
        source.troops[kind] -= moved
        destination.troops[kind] += moved
        self.log(f"Moved {moved} {kind} troops to {destination.name}.")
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


@lru_cache(maxsize=400)
def territory_mask_image(name, color, border=False):
    mask = territory_shapes()[name][1 if border else 0]
    rects = mask.get_bounding_rects()
    if not rects:
        return None, (0, 0)
    bounds = rects[0].unionall(rects[1:])
    image = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    return image.subsurface(bounds).copy(), bounds.topleft


def get_territory_view(game, hovered, zoom, offset):
    global TERRITORY_VIEW_CACHE_KEY, TERRITORY_VIEW_CACHE
    highlights = {}
    naval_options = game.naval_options() if game.phase == "naval_select" else {}
    transfer_sources = (
        set(game.connected_friendly_territories(game.selected))
        if game.phase == "transfer" and game.selected is not None
        else set()
    )
    for name, territory in game.territories.items():
        if name in naval_options:
            highlights[name] = ACCENT
        elif game.phase == "retreat" and name in game.pending_retreat["destinations"]:
            highlights[name] = ACCENT
        elif game.phase == "retreat" and name == game.pending_retreat["source"]:
            highlights[name] = (255, 230, 171)
        elif game.phase == "transfer" and name in transfer_sources:
            highlights[name] = (247, 126, 112)
        elif name == game.selected:
            highlights[name] = ACCENT
        elif name == game.target:
            highlights[name] = (255, 230, 171)
        elif (game.phase == "attack" and game.selected is not None
              and territory.owner != game.player
              and name in game.territories[game.selected].neighbors
              and sum(game.attacking_force(game.territories[game.selected], territory)[1].values())):
            highlights[name] = (247, 126, 112)
        elif hovered == name:
            highlights[name] = (255, 255, 255)
    key = (
        tuple((name, territory.owner) for name, territory in game.territories.items()),
        tuple(highlights.items()), zoom, tuple(offset),
    )
    if key == TERRITORY_VIEW_CACHE_KEY and TERRITORY_VIEW_CACHE is not None:
        return TERRITORY_VIEW_CACHE
    layer = pygame.Surface(MAP_RECT.size, pygame.SRCALPHA)
    for name, territory in game.territories.items():
        image, position = territory_mask_image(name, (*PLAYER_COLORS[territory.owner], 112))
        if image is not None:
            layer.blit(image, position)
        image, position = territory_mask_image(name, (8, 18, 30, 220), True)
        if image is not None:
            layer.blit(image, position)
    for name, color in highlights.items():
        image, position = territory_mask_image(name, (*color, 255), True)
        if image is not None:
            layer.blit(image, position)
    source_rect = map_source_rect(zoom, offset).move(-MAP_RECT.left, -MAP_RECT.top)
    TERRITORY_VIEW_CACHE = pygame.transform.scale(layer.subsurface(source_rect), MAP_RECT.size)
    TERRITORY_VIEW_CACHE_KEY = key
    return TERRITORY_VIEW_CACHE


def connection_segments(start, end):
    left = MAP_RECT.left + MAP_LONGITUDE_INSET
    right = MAP_RECT.right - MAP_LONGITUDE_INSET
    width = right - left
    if abs(start[0] - end[0]) <= width / 2:
        return [(start, end)]
    if start[0] > end[0]:
        start, end = end, start
    seam_y = round(start[1] + (end[1] - start[1]) *
                   (left - start[0]) / (end[0] - width - start[0]))
    return [(start, (left, seam_y)), ((right, seam_y), end)]


def draw_territory_connections(surface, territories, zoom, offset):
    drawn = set()
    for territory in territories.values():
        for neighbor in territory.neighbors:
            edge = frozenset((territory.name, neighbor))
            if edge in drawn:
                continue
            drawn.add(edge)
            for start, end in connection_segments(territory.pos, territories[neighbor].pos):
                pygame.draw.line(surface, CONNECTION_COLOR,
                                 map_to_screen(start, zoom, offset),
                                 map_to_screen(end, zoom, offset), 2)


def draw_materials_and_continents(surface, game):
    text(surface, "TABLE", (PANEL_RECT.x + 20, PANEL_RECT.y + 198), 14, MUTED)
    text(surface, "MAT", (PANEL_RECT.x + 193, PANEL_RECT.y + 198), 12, MUTED)
    text(surface, "LAND", (PANEL_RECT.x + 247, PANEL_RECT.y + 198), 12, MUTED)
    y = PANEL_RECT.y + 220
    for i in range(game.player_count):
        owned = game.owned_count(i)
        pygame.draw.circle(surface, PLAYER_COLORS[i], (PANEL_RECT.x + 29, y + 9), 6)
        text(surface, game.players[i], (PANEL_RECT.x + 44, y), 16,
             PLAYER_COLORS[i] if i == game.player else TEXT)
        text(surface, game.material_total(i), (PANEL_RECT.x + 193, y), 16, MUTED)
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


def draw_troop_panel(surface, game, buttons):
    pygame.draw.rect(surface, (7, 13, 23), PANEL_RECT.move(0, 6), border_radius=18)
    pygame.draw.rect(surface, PANEL, PANEL_RECT, border_radius=18)
    pygame.draw.rect(surface, (53, 74, 96), PANEL_RECT, 1, border_radius=18)
    if game.phase == "allocate":
        acting_player = game.allocation_player
    elif game.phase == "retreat" and game.pending_retreat["kind"] != "battleship":
        acting_player = game.territories[game.pending_retreat["source"]].owner
    else:
        acting_player = game.player
    current_color = PLAYER_COLORS[acting_player]
    heading = ("CHOOSE RETREAT" if game.phase == "retreat" else
               "ALLOCATE MATERIALS" if game.phase == "allocate" else "YOUR TURN")
    text(surface, heading,
         (PANEL_RECT.x + 20, PANEL_RECT.y + 19), 15, ACCENT)
    text(surface, game.players[acting_player], (PANEL_RECT.x + 20, PANEL_RECT.y + 41), 29, current_color)
    text(surface, f"{game.phase.upper()} PHASE", (PANEL_RECT.x + 20, PANEL_RECT.y + 80), 16, MUTED)

    card_rect = pygame.Rect(PANEL_RECT.x + 16, PANEL_RECT.y + 116, 274, 65)
    pygame.draw.rect(surface, (16, 26, 41), card_rect.move(0, 2), border_radius=12)
    pygame.draw.rect(surface, PANEL_LIGHT, card_rect, border_radius=12)
    pygame.draw.rect(surface, (58, 82, 103), card_rect, 1, border_radius=12)
    resource_label = ("STARTING ARMIES" if game.phase == "setup" else
                      "TO ALLOCATE" if game.phase == "allocate" else "LOCAL MATERIALS")
    resource_value = (game.pool if game.phase == "setup" else
                      game.unallocated_materials if game.phase == "allocate" else
                      game.territories[game.selected].materials if game.selected else "-")
    text(surface, resource_label, (PANEL_RECT.x + 30, PANEL_RECT.y + 128), 13, MUTED)
    text(surface, resource_value,
         (PANEL_RECT.x + 30, PANEL_RECT.y + 145), 26, ACCENT)
    text(surface, "SELECTED", (PANEL_RECT.x + 154, PANEL_RECT.y + 128), 13, MUTED)
    selected_text = game.selected or "None"
    text(surface, selected_text[:17], (PANEL_RECT.x + 154, PANEL_RECT.y + 148), 16, TEXT)

    draw_materials_and_continents(surface, game)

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
        text(surface, "Click to place tanks or battleships.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        text(surface, "The next player starts automatically.", (PANEL_RECT.x + 20, control_y + 20), 14, MUTED)
    elif game.phase == "allocate":
        text(surface, "Select a territory, then allocate materials.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        for label, rect in buttons["material_amount"]:
            draw_button(surface, rect, label, game.selected is not None, accent=True, small=True)
    elif game.phase == "transfer":
        available = game.connected_material_pool(game.selected) if game.selected else 0
        text(surface, "Choose materials to draw from connected friendly territories.",
             (PANEL_RECT.x + 20, control_y), 14, MUTED)
        text(surface, f"To: {game.selected or 'None'}  Available: {available}",
             (PANEL_RECT.x + 20, control_y + 20), 14, TEXT)
        for label, rect in buttons["material_amount"]:
            draw_button(surface, rect, label, game.selected is not None and available > 0, accent=True, small=True)
        draw_button(surface, buttons["material_cancel"], "CANCEL", small=True)
    elif game.phase == "ferry_relocate":
        text(surface, "Select a ferry, then any friendly territory.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        text(surface, f"Destination: {game.target or 'None'}", (PANEL_RECT.x + 20, control_y + 20), 14, TEXT)
        draw_button(surface, buttons["fortify"], "MOVE FERRY", game.target is not None, accent=True, small=True)
        draw_button(surface, buttons["end_fortify"], "FINISH FERRIES", small=True)
    elif game.phase == "ferry_cargo":
        source = game.territories[game.pending_ferry_cargo[0]]
        text(surface, f"Cargo: {game.ferry_cargo_amount} / {source.materials} materials",
             (PANEL_RECT.x + 20, control_y), 16, TEXT)
        text(surface, f"To: {game.pending_ferry_cargo[1]}", (PANEL_RECT.x + 20, control_y + 20), 14, MUTED)
        for label, rect in buttons["ferry_amount"]:
            draw_button(surface, rect, label, small=True)
        draw_button(surface, buttons["ferry_confirm"], "CONFIRM", accent=True, small=True)
    elif game.phase == "reinforce":
        spec = TROOP_TYPES[game.troop_type]
        if game.troop_type == "submarine":
            detail = "15 materials, +1 die vs battleships"
        elif game.troop_type == "aircraft carrier":
            detail = "18 materials, +3 shared air spaces"
        elif game.troop_type == "materials ferry":
            detail = "3 materials, moves materials"
        else:
            detail = f"{spec.cost} materials, {spec.attack_dice} ATK / {spec.defense_dice} DEF"
        text(surface, f"{game.troop_type.title()}: {detail}",
             (PANEL_RECT.x + 20, control_y), 14, MUTED)
        for kind, rect in buttons["troop_type"]:
            draw_button(surface, rect, TROOP_BUTTON_LABELS[kind], accent=game.troop_type == kind, small=True)
        draw_button(surface, buttons["buy"], "BUY", game.selected is not None, accent=True, small=True)
        draw_button(surface, buttons["transfer"], "TRANSFER", game.selected is not None, small=True)
        draw_button(surface, buttons["end_reinforce"], "END REINFORCEMENT", small=True)
        limit = TROOP_LIMITS.get(game.troop_type)
        if limit is not None and game.selected:
            limit += game.territories[game.selected].supply_depots
        limit_text = str(limit) if limit is not None else "unlimited"
        if game.troop_type in AIR_TYPES:
            limit_text += " + carrier spaces"
        text(surface, f"Limit: {limit_text}", (PANEL_RECT.x + 20, PANEL_RECT.y + 699), 13, MUTED)
    elif game.phase == "attack":
        text(surface, "Troops duel once; highest total wins.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        text(surface, "Ties favor the defender.", (PANEL_RECT.x + 20, control_y + 20), 14, MUTED)
        draw_button(surface, buttons["roll"], "BATTLE", game.selected is not None and game.target is not None, accent=True)
        draw_button(surface, buttons["end_attack"], "END ATTACK", game.naval_battle is None)
        message = ("Resolve this battle before ending attack." if game.naval_battle is not None
                   else "Select a territory, then an enemy neighbor.")
        text(surface, message, (PANEL_RECT.x + 20, PANEL_RECT.y + 712), 13, MUTED)
    elif game.phase == "naval_select":
        text(surface, "Click highlighted oceans to choose ships.", (PANEL_RECT.x + 20, control_y), 14, MUTED)
        count = sum(game.naval_selection.values())
        text(surface, f"Selected: {count} battleships (click to cycle)", (PANEL_RECT.x + 20, control_y + 20), 14, TEXT)
        draw_button(surface, buttons["roll"], "START BATTLE", accent=True, small=True)
        draw_button(surface, buttons["end_attack"], "CANCEL", small=True)
    elif game.phase == "retreat":
        retreat = game.pending_retreat
        label = RETREAT_LABELS[retreat["kind"]]
        text(surface, f"{retreat['count']} {label} must retreat from", (PANEL_RECT.x + 20, control_y), 15, MUTED)
        text(surface, retreat["source"], (PANEL_RECT.x + 20, control_y + 20), 16, TEXT)
        if retreat["kind"] == "infantry":
            instruction = "Click a highlighted friendly land territory."
        elif retreat["kind"] in SUPPORT_TYPES:
            instruction = "Choose an ocean with room for each unit."
        elif retreat["kind"] == "battleship":
            instruction = "Choose friendly oceans with room."
        else:
            instruction = "Choose friendly territories with room."
        text(surface, instruction, (PANEL_RECT.x + 20, control_y + 42), 14, ACCENT)
    elif game.phase == "fortify":
        text(surface, "TROOP TYPE TO MOVE", (PANEL_RECT.x + 20, control_y), 13, MUTED)
        for kind, rect in buttons["troop_type"]:
            draw_button(surface, rect, TROOP_BUTTON_LABELS[kind], accent=game.troop_type == kind, small=True)
        for count, rect in buttons["fortify_count"]:
            draw_button(surface, rect, str(count), game.fortify_count == count,
                        accent=game.fortify_count == count, small=True)
        draw_button(surface, buttons["fortify"], "FORTIFY", game.selected is not None and game.target is not None, accent=True)
        draw_button(surface, buttons["end_fortify"], "SKIP / END TURN", True)


def draw_infrastructure_panel(surface, game, buttons):
    pygame.draw.rect(surface, (7, 13, 23), PANEL_RECT.move(0, 6), border_radius=18)
    pygame.draw.rect(surface, PANEL, PANEL_RECT, border_radius=18)
    pygame.draw.rect(surface, (53, 74, 96), PANEL_RECT, 1, border_radius=18)
    text(surface, "INFRASTRUCTURE", (PANEL_RECT.x + 20, PANEL_RECT.y + 19), 22, ACCENT)
    text(surface, "Supply depot: 24 materials, +1 troop limits",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 55), 17, MUTED)
    text(surface, "Factory: 30 materials, +2 allocatable",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 77), 17, MUTED)
    text(surface, "Hospital: 24, defensive infantry evacuation",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 99), 16, MUTED)
    text(surface, "SELECTED TERRITORY", (PANEL_RECT.x + 20, PANEL_RECT.y + 116), 14, MUTED)
    text(surface, game.selected or "None", (PANEL_RECT.x + 20, PANEL_RECT.y + 140), 20, TEXT)
    text(surface, f"{game.phase.upper()} PHASE", (PANEL_RECT.x + 20, PANEL_RECT.y + 180), 15, MUTED)
    draw_materials_and_continents(surface, game)
    territory = game.territories[game.selected] if game.selected else None
    text(surface, f"Supply depots: {territory.supply_depots if territory else '-'}",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 510), 17, TEXT)
    text(surface, f"Factories: {territory.factories if territory else '-'}",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 530), 17, TEXT)
    text(surface, f"Hospitals: {territory.hospitals if territory else '-'}",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 550), 17, TEXT)
    text(surface, f"Local materials: {territory.materials if territory else '-'}",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 570), 17, TEXT)
    instruction = ("Build during reinforcement." if game.phase != "reinforce" else
                   "Select an owned territory." if territory is None or territory.owner != game.player else
                   "Insufficient local materials." if territory.materials < SUPPLY_DEPOT_COST else
                   "Check costs above.")
    text(surface, instruction,
         (PANEL_RECT.x + 20, PANEL_RECT.y + 595), 15, MUTED)
    draw_button(surface, buttons["buy_depot"], "BUILD SUPPLY DEPOT",
                game.phase == "reinforce" and territory is not None and territory.owner == game.player
                and territory.materials >= SUPPLY_DEPOT_COST,
                accent=True, small=True)
    draw_button(surface, buttons["buy_factory"], "BUILD FACTORY",
                game.phase == "reinforce" and territory is not None and territory.owner == game.player
                and territory.materials >= FACTORY_COST,
                accent=True, small=True)
    draw_button(surface, buttons["buy_hospital"], "BUILD HOSPITAL",
                game.phase == "reinforce" and territory is not None and territory.owner == game.player
                and territory.materials >= HOSPITAL_COST,
                accent=True, small=True)
    text(surface, "Switch to Troops for other controls.",
         (PANEL_RECT.x + 20, PANEL_RECT.y + 720), 15, MUTED)


def draw_panel_tabs(surface, buttons, panel_view):
    for view, label, rect in buttons["panel_tabs"]:
        pygame.draw.rect(surface, (40, 125, 108) if panel_view == view else PANEL_LIGHT,
                         rect, border_radius=5)
        pygame.draw.rect(surface, (74, 103, 126), rect, 1, border_radius=5)
        label_image = pygame.font.Font(None, 15).render(label, True, TEXT)
        surface.blit(label_image, label_image.get_rect(center=rect.center))


def draw_turn_popup(surface, game):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((5, 10, 18, 185))
    surface.blit(overlay, (0, 0))
    pygame.draw.rect(surface, PANEL, TURN_POPUP_RECT, border_radius=18)
    pygame.draw.rect(surface, ACCENT, TURN_POPUP_RECT, 2, border_radius=18)
    title = pygame.font.Font(None, 42).render(
        f"{game.players[game.player]}'s turn", True, PLAYER_COLORS[game.player]
    )
    surface.blit(title, title.get_rect(center=(TURN_POPUP_RECT.centerx, TURN_POPUP_RECT.y + 65)))
    prompt = pygame.font.Font(None, 24).render("Click here to continue", True, TEXT)
    surface.blit(prompt, prompt.get_rect(center=(TURN_POPUP_RECT.centerx, TURN_POPUP_RECT.y + 125)))


def draw_board(surface, game, buttons, mouse_pos, zoom=1.0, offset=(0, 0), panel_view="troops"):
    if MAP_ART is None:
        surface.fill(BACKGROUND)
        pygame.draw.rect(surface, PANEL, MAP_RECT, border_radius=20)
    else:
        surface.fill(BACKGROUND)
        surface.blit(get_map_view(zoom, offset), MAP_RECT.topleft)

    previous_clip = surface.get_clip()
    surface.set_clip(MAP_RECT)
    map_mouse = screen_to_map(mouse_pos, zoom, offset)
    hovered = territory_at(map_mouse, game.territories) if MAP_RECT.collidepoint(mouse_pos) else None
    surface.blit(get_territory_view(game, hovered, zoom, offset), MAP_RECT.topleft)
    draw_territory_connections(surface, game.territories, zoom, offset)

    naval_options = game.naval_options() if game.phase == "naval_select" else {}
    for name, territory in game.territories.items():
        screen_pos = map_to_screen(territory.pos, zoom, offset)
        troop_rect = pygame.Rect(0, 0, max(20, round(26 * zoom)), max(15, round(18 * zoom)))
        troop_rect.center = screen_pos
        pygame.draw.rect(surface, (10, 19, 30), troop_rect.move(0, 1), border_radius=8)
        pygame.draw.rect(surface, (16, 29, 42), troop_rect, border_radius=8)
        pygame.draw.rect(surface, (80, 105, 123), troop_rect, 1, border_radius=8)
        troop_text = pygame.font.Font(None, max(15, round(19 * zoom))).render(str(territory.armies), True, TEXT)
        surface.blit(troop_text, troop_text.get_rect(center=screen_pos))
        short = TERRITORY_LABELS[territory.name]
        label = pygame.font.Font(None, max(12, min(24, round(14 * zoom)))).render(short, True, (222, 230, 239))
        label_y = screen_pos[1] + max(11, round(15 * zoom))
        surface.blit(label, label.get_rect(center=(screen_pos[0], label_y)))
        if name in naval_options:
            count = game.naval_selection.get(name, 0)
            selected = pygame.font.Font(None, 18).render(f"Ships: {count}", True, ACCENT)
            surface.blit(selected, selected.get_rect(center=(screen_pos[0], label_y + 15)))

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

    if panel_view == "troops":
        draw_troop_panel(surface, game, buttons)
    else:
        draw_infrastructure_panel(surface, game, buttons)
    draw_panel_tabs(surface, buttons, panel_view)

    if hovered:
        territory = game.territories[hovered]
        terrain = "Ocean" if territory.is_ocean else "Land"
        lines = [
            f"{territory.name} ({terrain})",
            f"Materials: {territory.materials}",
            f"Supply depots: {territory.supply_depots}",
            f"Factories: {territory.factories}",
            f"Hospitals: {territory.hospitals}",
            "  ".join(f"{kind.title()}: {territory.troops[kind]}" for kind in TROOP_ORDER[:3]),
            "  ".join(f"{kind.title()}: {territory.troops[kind]}" for kind in TROOP_ORDER[3:6]),
            f"Aircraft carriers: {territory.troops['aircraft carrier']}  Ferries: {territory.troops['materials ferry']}",
        ]
        if hovered in naval_options:
            lines.append(f"Selected: {game.naval_selection.get(hovered, 0)} / {naval_options[hovered]} ships")
        font = pygame.font.Font(None, 18)
        rendered = [font.render(line, True, TEXT) for line in lines]
        box = pygame.Rect(mouse_pos[0] + 15, mouse_pos[1] + 10,
                          max(line.get_width() for line in rendered) + 16,
                          sum(line.get_height() for line in rendered) + 10)
        box.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))
        pygame.draw.rect(surface, (9, 15, 25), box, border_radius=6)
        y = box.y + 5
        for line in rendered:
            surface.blit(line, (box.x + 8, y))
            y += line.get_height()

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
        "panel_tabs": [
            ("troops", "TROOPS", pygame.Rect(PANEL_RECT.right, PANEL_RECT.y + 24, 100, 40)),
            ("infrastructure", "INFRASTRUCTURE", pygame.Rect(PANEL_RECT.right, PANEL_RECT.y + 70, 100, 40)),
        ],
        "end_reinforce": pygame.Rect(x, PANEL_RECT.y + 720, 270, 32),
        "buy": pygame.Rect(x, PANEL_RECT.y + 665, 130, 30),
        "buy_depot": pygame.Rect(x, PANEL_RECT.y + 620, 270, 29),
        "buy_factory": pygame.Rect(x, PANEL_RECT.y + 653, 270, 29),
        "buy_hospital": pygame.Rect(x, PANEL_RECT.y + 686, 270, 29),
        "transfer": pygame.Rect(x + 140, PANEL_RECT.y + 665, 130, 30),
        "material_amount": [(label, pygame.Rect(x + i * 70, PANEL_RECT.y + 651, 64, 32))
                            for i, label in enumerate(("+1", "+10", "ALL"))],
        "material_cancel": pygame.Rect(x, PANEL_RECT.y + 696, 130, 32),
        "troop_type": [(kind, pygame.Rect(x + i * 34, PANEL_RECT.y + 631, 32, 30))
                       for i, kind in enumerate(TROOP_ORDER)],
        "ferry_amount": [(label, pygame.Rect(x + i * 54, PANEL_RECT.y + 655, 50, 30))
                         for i, label in enumerate(("-10", "-1", "+1", "+10", "ALL"))],
        "ferry_confirm": pygame.Rect(x, PANEL_RECT.y + 697, 130, 32),
        "roll": pygame.Rect(x, PANEL_RECT.y + 669, 130, 37),
        "end_attack": pygame.Rect(x + 140, PANEL_RECT.y + 669, 130, 37),
        "fortify_count": [(i, pygame.Rect(x + (i - 1) * 47, PANEL_RECT.y + 666, 39, 30))
                          for i in range(1, 4)],
        "fortify": pygame.Rect(x, PANEL_RECT.y + 702, 130, 37),
        "end_fortify": pygame.Rect(x + 140, PANEL_RECT.y + 702, 130, 37),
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
    panel_view = "troops"

    while running:
        mouse_pos = pygame.mouse.get_pos()
        if game is None:
            menu_buttons = draw_menu(screen)
        else:
            draw_board(screen, game, buttons, mouse_pos, zoom, map_offset, panel_view)
            if game.turn_handoff:
                draw_turn_popup(screen, game)
        pygame.display.flip()

        popup_shown = game is not None and game.turn_handoff
        popup_dismissed = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif game is not None and (game.turn_handoff or popup_dismissed):
                pan_position = None
                if (game.turn_handoff and popup_shown and event.type == pygame.MOUSEBUTTONDOWN
                        and event.button == 1 and TURN_POPUP_RECT.collidepoint(event.pos)):
                    game.turn_handoff = False
                    popup_dismissed = True
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r and game is not None and game.phase == "game_over":
                    game = None
                    panel_view = "troops"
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
                elif game is not None and event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8):
                    count = event.key - pygame.K_0
                    if panel_view == "troops" and game.phase == "reinforce":
                        game.troop_type = TROOP_ORDER[count - 1]
                    elif panel_view == "troops" and game.phase == "fortify" and count <= 3:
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
                    tab = next((view for view, _, rect in buttons["panel_tabs"]
                                if rect.collidepoint(event.pos)), None)
                    if tab is not None:
                        panel_view = tab
                        continue
                    clicked = None
                    if MAP_RECT.collidepoint(event.pos):
                        map_click = screen_to_map(event.pos, zoom, map_offset)
                        clicked = territory_at(map_click, game.territories)
                    if clicked:
                        game.select(clicked)
                    if panel_view != "troops":
                        if buttons["buy_depot"].collidepoint(event.pos):
                            game.buy_supply_depot()
                        elif buttons["buy_factory"].collidepoint(event.pos):
                            game.buy_factory()
                        elif buttons["buy_hospital"].collidepoint(event.pos):
                            game.buy_hospital()
                        continue
                    if game.phase in ("allocate", "transfer"):
                        phase = game.phase
                        for label, rect in buttons["material_amount"]:
                            if rect.collidepoint(event.pos):
                                amount = {"+1": 1, "+10": 10, "ALL": (
                                    game.unallocated_materials if phase == "allocate" else
                                    game.connected_material_pool(game.selected) if game.selected else 0
                                )}[label]
                                if phase == "allocate":
                                    game.allocate_materials(amount)
                                else:
                                    game.transfer_materials(amount)
                        if phase == "transfer" and buttons["material_cancel"].collidepoint(event.pos):
                            game.phase = "reinforce"
                            game.target = None
                    elif game.phase == "ferry_cargo":
                        for label, rect in buttons["ferry_amount"]:
                            if rect.collidepoint(event.pos):
                                game.adjust_ferry_cargo("all" if label == "ALL" else int(label))
                        if buttons["ferry_confirm"].collidepoint(event.pos):
                            game.confirm_ferry_cargo()
                    elif game.phase == "ferry_relocate":
                        if buttons["fortify"].collidepoint(event.pos):
                            game.relocate_ferry()
                        elif buttons["end_fortify"].collidepoint(event.pos):
                            game.phase = "fortify"
                            game.selected = None
                            game.target = None
                            game.log("Move armies between adjacent territories, or end your turn.")
                    elif game.phase == "reinforce":
                        for kind, rect in buttons["troop_type"]:
                            if rect.collidepoint(event.pos):
                                game.troop_type = kind
                        if buttons["buy"].collidepoint(event.pos):
                            game.buy_troop()
                        elif buttons["transfer"].collidepoint(event.pos):
                            game.begin_material_transfer()
                        elif buttons["end_reinforce"].collidepoint(event.pos):
                            game.end_reinforcement()
                    elif game.phase == "naval_select":
                        if buttons["roll"].collidepoint(event.pos):
                            game.begin_naval_battle()
                        elif buttons["end_attack"].collidepoint(event.pos):
                            game.phase = "attack"
                            game.target = None
                            game.naval_selection = {}
                    elif game.phase == "attack":
                        if buttons["roll"].collidepoint(event.pos):
                            game.roll_attack()
                        elif buttons["end_attack"].collidepoint(event.pos) and game.naval_battle is None:
                            game.phase = "ferry_relocate"
                            game.selected = None
                            game.target = None
                            game.log("Move each ferry once, or finish ferry relocation.")
                    elif game.phase == "fortify":
                        for kind, rect in buttons["troop_type"]:
                            if rect.collidepoint(event.pos):
                                game.troop_type = kind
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

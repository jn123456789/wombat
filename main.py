import random
import sys
from dataclasses import dataclass

import pygame


WIDTH, HEIGHT = 1450, 820
MAP_RECT = pygame.Rect(28, 82, 1070, 700)
PANEL_RECT = pygame.Rect(1120, 24, 306, 772)
TERRITORY_RADIUS = 21

BACKGROUND = (13, 20, 33)
PANEL = (22, 32, 49)
PANEL_LIGHT = (31, 44, 64)
TEXT = (235, 241, 249)
MUTED = (145, 161, 181)
ACCENT = (95, 220, 184)
LINE = (67, 83, 106)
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
}
CONTINENT_BONUSES = {
    "North America": 5,
    "South America": 2,
    "Europe": 5,
    "Africa": 3,
    "Asia": 7,
    "Australia": 2,
}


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
        ("Alaska", "North America", 82, 143, "Northwest Territory Alberta Kamchatka"),
        ("Northwest Territory", "North America", 205, 132, "Alaska Alberta Ontario Greenland"),
        ("Greenland", "North America", 372, 112, "Northwest Territory Ontario Quebec Iceland"),
        ("Alberta", "North America", 206, 225, "Alaska Northwest Territory Ontario Western United States"),
        ("Ontario", "North America", 310, 220, "Northwest Territory Greenland Alberta Quebec Western United States Eastern United States"),
        ("Quebec", "North America", 406, 224, "Greenland Ontario Eastern United States"),
        ("Western United States", "North America", 213, 321, "Alberta Ontario Eastern United States Central America"),
        ("Eastern United States", "North America", 329, 323, "Ontario Quebec Western United States Central America"),
        ("Central America", "North America", 382, 398, "Western United States Eastern United States Venezuela"),
        ("Venezuela", "South America", 465, 442, "Central America Peru Brazil"),
        ("Peru", "South America", 460, 531, "Venezuela Brazil Argentina"),
        ("Brazil", "South America", 545, 521, "Venezuela Peru Argentina North Africa"),
        ("Argentina", "South America", 506, 637, "Peru Brazil"),
        ("Iceland", "Europe", 481, 158, "Greenland Great Britain Scandinavia"),
        ("Scandinavia", "Europe", 584, 154, "Iceland Great Britain Northern Europe Ukraine"),
        ("Ukraine", "Europe", 687, 217, "Scandinavia Northern Europe Southern Europe Ural Afghanistan Middle East"),
        ("Great Britain", "Europe", 511, 239, "Iceland Scandinavia Northern Europe Western Europe"),
        ("Northern Europe", "Europe", 597, 247, "Great Britain Scandinavia Ukraine Western Europe Southern Europe"),
        ("Western Europe", "Europe", 539, 319, "Great Britain Northern Europe Southern Europe North Africa"),
        ("Southern Europe", "Europe", 640, 315, "Northern Europe Ukraine Western Europe North Africa Egypt Middle East"),
        ("North Africa", "Africa", 632, 399, "Brazil Western Europe Southern Europe Egypt East Africa Congo"),
        ("Egypt", "Africa", 709, 415, "Southern Europe North Africa East Africa Middle East"),
        ("East Africa", "Africa", 739, 506, "North Africa Egypt Congo South Africa Madagascar Middle East"),
        ("Congo", "Africa", 654, 527, "North Africa East Africa South Africa"),
        ("South Africa", "Africa", 690, 638, "Congo East Africa Madagascar"),
        ("Madagascar", "Africa", 789, 620, "East Africa South Africa"),
        ("Ural", "Asia", 788, 202, "Ukraine Siberia China Afghanistan"),
        ("Siberia", "Asia", 884, 143, "Ural Yakutsk Irkutsk Mongolia China"),
        ("Yakutsk", "Asia", 1005, 147, "Siberia Kamchatka Irkutsk"),
        ("Kamchatka", "Asia", 1042, 238, "Alaska Yakutsk Irkutsk Mongolia Japan"),
        ("Irkutsk", "Asia", 944, 240, "Siberia Yakutsk Kamchatka Mongolia"),
        ("Mongolia", "Asia", 946, 334, "Siberia Irkutsk Kamchatka Japan China"),
        ("Japan", "Asia", 1051, 359, "Kamchatka Mongolia"),
        ("Afghanistan", "Asia", 783, 302, "Ukraine Ural China India Middle East"),
        ("China", "Asia", 875, 355, "Ural Siberia Mongolia Afghanistan India Siam"),
        ("Middle East", "Asia", 733, 383, "Ukraine Southern Europe Egypt East Africa Afghanistan India"),
        ("India", "Asia", 809, 425, "Afghanistan China Middle East Siam"),
        ("Siam", "Asia", 891, 448, "China India Indonesia"),
        ("Indonesia", "Australia", 888, 528, "Siam New Guinea Western Australia"),
        ("New Guinea", "Australia", 1000, 521, "Indonesia Western Australia Eastern Australia"),
        ("Western Australia", "Australia", 925, 632, "Indonesia New Guinea Eastern Australia"),
        ("Eastern Australia", "Australia", 1037, 632, "New Guinea Western Australia"),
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
            name, continent, (MAP_RECT.x + x, MAP_RECT.y + y),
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
    color = (37, 60, 79) if active else (30, 39, 53)
    if accent and active:
        color = (37, 112, 99)
    pygame.draw.rect(surface, color, rect, border_radius=9)
    pygame.draw.rect(surface, (62, 84, 105) if active else (42, 51, 65), rect, 1, border_radius=9)
    font = pygame.font.Font(None, 18 if small else 21)
    label_surface = font.render(label, True, TEXT if active else MUTED)
    surface.blit(label_surface, label_surface.get_rect(center=rect.center))


def draw_menu(surface):
    surface.fill(BACKGROUND)
    pygame.draw.circle(surface, (22, 46, 61), (1130, 110), 230)
    pygame.draw.circle(surface, (28, 42, 62), (180, 760), 280)
    text(surface, "THE CLASSIC STRATEGY GAME", (108, 145), 18, ACCENT)
    text(surface, "RISK", (105, 166), 82, TEXT)
    text(surface, "A strategic game of territory, timing, and a little luck.", (110, 251), 25, MUTED)
    text(surface, "Conquer all 42 territories to win.", (110, 293), 21, MUTED)
    pygame.draw.rect(surface, PANEL, pygame.Rect(110, 380, 660, 240), border_radius=18)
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


def draw_board(surface, game, buttons, mouse_pos):
    surface.fill(BACKGROUND)
    pygame.draw.rect(surface, PANEL, MAP_RECT, border_radius=20)
    text(surface, "RISK  /  THE WORLD", (MAP_RECT.x + 22, MAP_RECT.y + 17), 21, MUTED)

    for continent, color in CONTINENT_COLORS.items():
        members = [t for t in game.territories.values() if t.continent == continent]
        min_x = min(t.pos[0] for t in members)
        max_x = max(t.pos[0] for t in members)
        min_y = min(t.pos[1] for t in members)
        max_y = max(t.pos[1] for t in members)
        rect = pygame.Rect(min_x - 42, min_y - 40, max_x - min_x + 84, max_y - min_y + 80)
        rect = rect.clip(MAP_RECT.inflate(-20, -70))
        pygame.draw.rect(surface, color, rect, border_radius=34)
        text(surface, continent.upper(), (rect.x + 12, rect.y + 8), 13, (190, 201, 214))

    drawn = set()
    for name, territory in game.territories.items():
        for neighbor_name in territory.neighbors:
            key = tuple(sorted((name, neighbor_name)))
            if key in drawn or neighbor_name not in game.territories:
                continue
            drawn.add(key)
            other = game.territories[neighbor_name]
            pygame.draw.line(surface, LINE, territory.pos, other.pos, 2)

    hovered = None
    for name, territory in game.territories.items():
        color = PLAYER_COLORS[territory.owner]
        distance = pygame.Vector2(mouse_pos).distance_to(territory.pos)
        if distance <= TERRITORY_RADIUS + 5:
            hovered = name
        if name == game.selected:
            pygame.draw.circle(surface, ACCENT, territory.pos, TERRITORY_RADIUS + 7, 3)
        elif name == game.target:
            pygame.draw.circle(surface, TEXT, territory.pos, TERRITORY_RADIUS + 6, 2)
        pygame.draw.circle(surface, color, territory.pos, TERRITORY_RADIUS)
        pygame.draw.circle(surface, (245, 248, 252), territory.pos, TERRITORY_RADIUS, 2)
        troop_rect = pygame.Rect(territory.pos[0] - 14, territory.pos[1] - 10, 28, 20)
        pygame.draw.rect(surface, (15, 22, 34), troop_rect, border_radius=8)
        troop_text = pygame.font.Font(None, 18).render(str(territory.armies), True, TEXT)
        surface.blit(troop_text, troop_text.get_rect(center=territory.pos))
        short = territory.name[:3].upper()
        label = pygame.font.Font(None, 14).render(short, True, (222, 230, 239))
        label_y = territory.pos[1] + TERRITORY_RADIUS + 3
        surface.blit(label, label.get_rect(center=(territory.pos[0], label_y)))

    pygame.draw.rect(surface, PANEL, PANEL_RECT, border_radius=18)
    current_color = PLAYER_COLORS[game.player]
    text(surface, "YOUR TURN", (PANEL_RECT.x + 20, PANEL_RECT.y + 19), 15, ACCENT)
    text(surface, game.players[game.player], (PANEL_RECT.x + 20, PANEL_RECT.y + 41), 29, current_color)
    text(surface, f"{game.phase.upper()} PHASE", (PANEL_RECT.x + 20, PANEL_RECT.y + 80), 16, MUTED)

    pygame.draw.rect(surface, PANEL_LIGHT, pygame.Rect(PANEL_RECT.x + 16, PANEL_RECT.y + 116, 274, 65), border_radius=12)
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
        y += 27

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
        y += 23

    log_y = PANEL_RECT.y + 469
    text(surface, "BATTLE LOG", (PANEL_RECT.x + 20, log_y), 14, MUTED)
    for i, line in enumerate(game.logs[-4:]):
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
            text(surface, part, (PANEL_RECT.x + 20, log_y + 24 + i * 31 + j * 13), 14, TEXT)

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
    pygame.init()
    pygame.display.set_caption("Risk")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    clock = pygame.time.Clock()
    game = None
    menu_buttons = draw_menu(screen)
    pygame.display.flip()
    running = True
    buttons = make_buttons()

    while running:
        mouse_pos = pygame.mouse.get_pos()
        if game is None:
            menu_buttons = draw_menu(screen)
        else:
            draw_board(screen, game, buttons, mouse_pos)
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r and game is not None and game.phase == "game_over":
                    game = None
                elif game is not None and event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    count = event.key - pygame.K_0
                    if game.phase == "attack":
                        game.attack_dice = count
                    elif game.phase == "fortify":
                        game.fortify_count = count
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game is None:
                    for rect, count in menu_buttons:
                        if rect.collidepoint(event.pos):
                            game = RiskGame(count)
                            break
                else:
                    clicked = None
                    for name, territory in game.territories.items():
                        if pygame.Vector2(event.pos).distance_to(territory.pos) <= TERRITORY_RADIUS + 4:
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

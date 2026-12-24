import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import main


def troops(tank=0, battleship=0, fighter_plane=0, infantry=0, bomber=0, submarine=0,
           aircraft_carrier=0, materials_ferry=0):
    return {
        "tank": tank, "battleship": battleship, "fighter plane": fighter_plane,
        "infantry": infantry, "bomber": bomber, "submarine": submarine,
        "aircraft carrier": aircraft_carrier,
        "materials ferry": materials_ferry,
    }


class BoardRenderingTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((main.WIDTH, main.HEIGHT))

    def tearDown(self):
        pygame.quit()

    def test_draw_board_with_and_without_hover(self):
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        game = main.RiskGame(2)
        buttons = main.make_buttons()
        territory = next(iter(game.territories.values()))

        for mouse_pos in ((0, 0), territory.pos):
            with self.subTest(mouse_pos=mouse_pos):
                main.draw_board(surface, game, buttons, mouse_pos)

    def test_draw_reinforcement_phase(self):
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        game = main.RiskGame(2)
        game.begin_turn()
        main.draw_board(surface, game, main.make_buttons(), (0, 0))

    def test_panel_views_render_distinct_content_and_visible_tabs(self):
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        game = main.RiskGame(2)
        buttons = main.make_buttons()
        with patch.object(main, "text", wraps=main.text) as render_text:
            main.draw_board(surface, game, buttons, (0, 0), panel_view="infrastructure")
        rendered = [call.args[1] for call in render_text.call_args_list]
        self.assertIn("Supply depot: 24 (8 each), +1 troop limits", rendered)
        self.assertIn("Factory: 30 (10 each), +3 materials allocatable", rendered)
        self.assertIn("Hospital: 24 (8 each), defensive infantry evacuation", rendered)
        self.assertIn("Workshop: 36 (12 each), -1 non-tank/inf troop cost", rendered)
        self.assertIn("Trading post: 30 (10 each), materials usable for anything", rendered)
        self.assertIn("Transportation post: 30 (10 each), ferry transfer", rendered)
        self.assertIn("TABLE", rendered)
        self.assertIn("CONTINENTS", rendered)
        for _, _, rect in buttons["panel_tabs"]:
            self.assertTrue(surface.get_rect().contains(rect))
            self.assertFalse(main.PANEL_RECT.colliderect(rect))
        with patch.object(main, "text", wraps=main.text) as render_text:
            main.draw_board(surface, game, buttons, (0, 0))
        self.assertIn("TABLE", [call.args[1] for call in render_text.call_args_list])

    def test_infrastructure_table_tracks_materials_and_continent_ownership(self):
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
            territory.materials = 0
        brazil = game.territories["Brazil"]
        brazil.materials = 17
        game.player = 0
        with patch.object(main, "text", wraps=main.text) as render_text:
            main.draw_infrastructure_panel(surface, game, main.make_buttons())
        calls = render_text.call_args_list
        self.assertTrue(any(call.args[1] == 17 and call.args[2][0] == main.PANEL_RECT.x + 193
                            for call in calls))
        bonus = next(call for call in calls if call.args[1] == "+6"
                     and call.args[2][1] > main.PANEL_RECT.y + 250)
        self.assertEqual(bonus.args[4], main.PLAYER_COLORS[1])
        brazil.owner = 0
        brazil.materials = 5
        with patch.object(main, "text", wraps=main.text) as render_text:
            main.draw_infrastructure_panel(surface, game, main.make_buttons())
        calls = render_text.call_args_list
        self.assertTrue(any(call.args[1] == 5 and call.args[2][0] == main.PANEL_RECT.x + 193
                            for call in calls))
        bonus = next(call for call in calls if call.args[1] == "+6"
                     and call.args[2][1] > main.PANEL_RECT.y + 250)
        self.assertEqual(bonus.args[4], main.MUTED)

    def test_tabs_switch_views_and_block_hidden_controls(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 12
        game.selected = territory.name
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, buttons["buy"].center,
                     tabs["troops"].center, buttons["buy"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        before = territory.troops["tank"]
        views = []
        draw_board = main.draw_board
        def capture_view(*args):
            views.append(args[-1])
            return draw_board(*args)
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events), \
                patch.object(main, "draw_board", side_effect=capture_view):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertIn("infrastructure", views)
        self.assertEqual(views[-1], "troops")
        self.assertEqual(territory.troops["tank"], before + 1)
        self.assertEqual(territory.materials, 9)

    def test_troop_shortcuts_are_disabled_on_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        tabs = {view: rect for view, _, rect in main.make_buttons()["panel_tabs"]}
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tabs["infrastructure"].center)],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.troop_type, "tank")

    def test_supply_depot_purchase_through_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 25
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, territory.pos, buttons["buy_depot"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(territory.supply_depots, 1)
        self.assertEqual(territory.materials, 1)

    def test_factory_purchase_through_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 31
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, territory.pos,
                     buttons["buy_factory"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(territory.factories, 1)
        self.assertEqual(territory.materials, 1)

    def test_hospital_purchase_through_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 25
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, territory.pos,
                     buttons["buy_hospital"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual((territory.hospitals, territory.materials), (1, 1))

    def test_workshop_purchase_through_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 37
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, territory.pos,
                     buttons["buy_workshop"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual((territory.workshops, territory.materials), (1, 1))

    def test_transportation_post_purchase_through_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 31
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, territory.pos,
                     buttons["buy_transportation_post"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual((territory.transportation_posts, territory.materials), (1, 1))

    def test_trading_post_purchase_through_infrastructure_tab(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.materials = 31
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        positions = [(160, 520), tabs["infrastructure"].center, territory.pos,
                     buttons["buy_trading_post"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual((territory.trading_posts, territory.materials), (1, 1))

    def test_turn_popup_blocks_controls_until_clicked_and_consumes_click(self):
        game = main.RiskGame(2)
        game.phase = "fortify"
        territory = game.owned(1)[0]
        buttons = main.make_buttons()
        click = lambda pos: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        events = [
            [click((160, 520))],
            [click(buttons["end_fortify"].center), click(main.TURN_POPUP_RECT.center)],
            [click(territory.pos), pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2),
             pygame.event.Event(pygame.MOUSEWHEEL, y=1)],
            [click(main.TURN_POPUP_RECT.center), click(territory.pos)],
            [click(territory.pos)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events), \
                patch.object(main, "draw_turn_popup", wraps=main.draw_turn_popup) as popup, \
                patch.object(game, "select", wraps=game.select) as select:
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.player, 1)
        self.assertFalse(game.turn_handoff)
        self.assertEqual(game.troop_type, "tank")
        self.assertEqual(popup.call_count, 2)
        select.assert_called_once_with(territory.name)

    def test_turn_handoffs_cover_setup_and_skip_eliminated_players(self):
        game = main.RiskGame(3)
        game.start_pools = [0, 1, 1]
        game.next_player()
        self.assertEqual((game.player, game.phase, game.turn_handoff), (1, "setup", True))
        game.turn_handoff = False
        game.next_player()
        self.assertEqual((game.player, game.phase, game.turn_handoff), (2, "setup", True))
        game.turn_handoff = False
        game.next_player()
        self.assertEqual(game.player, 0)
        self.assertTrue(game.turn_handoff)
        self.assertIn(game.phase, ("allocate", "reinforce"))
        for territory in game.territories.values():
            if territory.owner == 1:
                territory.owner = 0
        game.phase = "fortify"
        game.turn_handoff = False
        game.next_player()
        self.assertEqual(game.player, 2)
        self.assertTrue(game.turn_handoff)

    def test_setup_prevents_one_player_from_owning_all_oceans(self):
        territories = list(main.build_territories().values())
        ocean_indices = [i for i, territory in enumerate(territories) if territory.is_ocean]
        shuffle_calls = 0

        def fake_shuffle(items):
            nonlocal shuffle_calls
            shuffle_calls += 1
            if shuffle_calls == 1:
                # Force all oceans to player 0 while preserving counts.
                for ocean_index in ocean_indices:
                    if items[ocean_index] == 0:
                        continue
                    swap_index = next(
                        i for i, owner in enumerate(items)
                        if i not in ocean_indices and owner == 0
                    )
                    items[ocean_index], items[swap_index] = items[swap_index], items[ocean_index]
                return
            # Second pass gives one ocean to another player.
            ocean_index = ocean_indices[0]
            swap_index = next(
                i for i, owner in enumerate(items)
                if i not in ocean_indices and owner == 1
            )
            items[ocean_index], items[swap_index] = items[swap_index], items[ocean_index]

        with patch.object(main.random, "shuffle", side_effect=fake_shuffle):
            game = main.RiskGame(2)
        ocean_owners = {territory.owner for territory in game.territories.values() if territory.is_ocean}
        self.assertGreaterEqual(shuffle_calls, 2)
        self.assertGreater(len(ocean_owners), 1)

    def test_connections_match_adjacency_and_follow_zoom(self):
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        territories = main.build_territories()
        edges = {frozenset((name, neighbor))
                 for name, territory in territories.items()
                 for neighbor in territory.neighbors}
        zoom, offset = 2, (-100, 50)
        expected = []
        for edge in edges:
            first, second = (territories[name] for name in edge)
            for start, end in main.connection_segments(first.pos, second.pos):
                expected.append(frozenset((main.map_to_screen(start, zoom, offset),
                                           main.map_to_screen(end, zoom, offset))))
        with patch.object(pygame.draw, "line") as draw:
            main.draw_territory_connections(surface, territories, zoom, offset)
        actual = [frozenset((call.args[2], call.args[3])) for call in draw.call_args_list]
        self.assertCountEqual(actual, expected)

    def test_connection_wraps_across_map_edges(self):
        territories = main.build_territories()
        alaska = territories["Alaska"].pos
        kamchatka = territories["Kamchatka"].pos
        segments = main.connection_segments(alaska, kamchatka)
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments[0][0], alaska)
        self.assertEqual(segments[1][1], kamchatka)
        self.assertEqual(segments[0][1][0], main.MAP_RECT.left + main.MAP_LONGITUDE_INSET)
        self.assertEqual(segments[1][0][0], main.MAP_RECT.right - main.MAP_LONGITUDE_INSET)
        self.assertEqual(segments[0][1][1], segments[1][0][1])
        self.assertEqual(main.connection_segments(kamchatka, alaska), segments)

    def test_new_connections_are_drawn(self):
        territories = main.build_territories()
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        with patch.object(pygame.draw, "line") as draw:
            main.draw_territory_connections(surface, territories, 1, (0, 0))
        lines = [frozenset((call.args[2], call.args[3])) for call in draw.call_args_list]
        for first, second in (("Tonga Trench", "Wilkes Land"), ("Tonga Trench", "Peru"),
                              ("Hawaii", "Western United States")):
            with self.subTest(first=first, second=second):
                for start, end in main.connection_segments(territories[first].pos, territories[second].pos):
                    self.assertIn(frozenset((start, end)), lines)

    def test_board_draws_connections_clipped_to_map(self):
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        game = main.RiskGame(2)
        clips = []
        with patch.object(main, "draw_territory_connections",
                          side_effect=lambda canvas, *args: clips.append(canvas.get_clip())):
            main.draw_board(surface, game, main.make_buttons(), (0, 0), 2, (0, 0))
        self.assertEqual(clips, [main.MAP_RECT])

    def test_troop_button_and_map_click_buy_fighter_plane(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.material_stock = {"wood": 15, "stone": 15, "grain": 0}
        plane_button = dict(main.make_buttons()["troop_type"])["fighter plane"]
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=plane_button.center)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=territory.pos)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=main.make_buttons()["buy"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(territory.troops["fighter plane"], 1)
        self.assertEqual(territory.materials, 15)

    def test_bomber_button_purchase_through_game_loop(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = next(t for t in game.owned(0) if not t.is_ocean)
        territory.material_stock = {"wood": 0, "stone": 19, "grain": 0}
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                pos=dict(main.make_buttons()["troop_type"])["bomber"].center)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=territory.pos)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=main.make_buttons()["buy"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(territory.troops["bomber"], 1)
        self.assertEqual(territory.materials, 1)

    def test_submarine_button_purchase_through_game_loop(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = game.territories["Mariana Trench"]
        territory.owner = 0
        territory.material_stock = {"wood": 16, "stone": 0, "grain": 0}
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                pos=dict(main.make_buttons()["troop_type"])["submarine"].center)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=territory.pos)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=main.make_buttons()["buy"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(territory.troops["submarine"], 1)
        self.assertEqual(territory.materials, 1)

    def test_carrier_button_purchase_through_game_loop(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        territory = game.territories["Mariana Trench"]
        territory.owner = 0
        territory.material_stock = {"wood": 19, "stone": 0, "grain": 0}
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                pos=dict(main.make_buttons()["troop_type"])["aircraft carrier"].center)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=territory.pos)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=main.make_buttons()["buy"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(territory.troops["aircraft carrier"], 1)
        self.assertEqual(territory.materials, 1)

    def test_end_reinforcement_button_preserves_materials(self):
        game = main.RiskGame(2)
        game.phase = "reinforce"
        balance = game.material_total(0)
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1,
                pos=main.make_buttons()["end_reinforce"].center,
            )],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.phase, "attack")
        self.assertEqual(game.material_total(0), balance)

    def test_allocation_transfer_and_purchase_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        first = game.territories["Brazil"]
        second = game.territories["Peru"]
        for territory in game.territories.values():
            if territory.continent == "South America":
                territory.owner = 0
        game.begin_turn()
        buttons = main.make_buttons()
        amounts = dict(buttons["material_amount"])
        positions = [(160, 520), first.pos, amounts["+10"].center, amounts["ALL"].center,
                     second.pos, buttons["transfer"].center, amounts["+10"].center,
                     dict(buttons["troop_type"])["tank"].center, buttons["buy"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        before = second.troops["tank"]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.phase, "reinforce")
        self.assertGreaterEqual(first.materials, 0)
        self.assertGreaterEqual(second.materials, 3)
        self.assertGreaterEqual(second.troops["tank"], before)

    def test_ferry_relocation_through_game_loop(self):
        game = main.RiskGame(2)
        source, destination = game.territories["Japan"], game.territories["Brazil"]
        source.owner = destination.owner = 0
        source.troops = troops(tank=1, materials_ferry=1)
        source.materials = 12
        destination.materials = 0
        game.phase = "attack"
        buttons = main.make_buttons()
        positions = [(160, 520), buttons["end_attack"].center, source.pos, destination.pos,
                     buttons["fortify"].center, dict(buttons["ferry_amount"])["+10"].center,
                     buttons["ferry_confirm"].center, buttons["end_fortify"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.phase, "fortify")
        self.assertEqual((source.materials, destination.materials), (2, 10))
        self.assertEqual(destination.troops["materials ferry"], 1)
        self.assertEqual(destination.ferries_moved, 1)

    def test_ferry_purchase_and_attack_cargo_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        source.owner = 0
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        source.materials = 15
        game.phase = "reinforce"
        buttons = main.make_buttons()
        positions = [(160, 520), source.pos, dict(buttons["troop_type"])["materials ferry"].center,
                     buttons["buy"].center, buttons["end_reinforce"].center, source.pos,
                     target.pos, buttons["roll"].center, dict(buttons["ferry_amount"])["ALL"].center,
                     buttons["ferry_confirm"].center, dict(buttons["ferry_amount"])["ALL"].center,
                     buttons["ferry_confirm"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events), \
                patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.phase, "attack")
        self.assertEqual(target.materials, 12)
        self.assertEqual(target.troops["materials ferry"], 1)

    def test_retreat_selection_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        source = game.territories["Japan"]
        defender = game.territories["Kamchatka"]
        destination = game.territories["Yakutsk"]
        source.owner = 0
        source.troops = troops(fighter_plane=2)
        defender.troops = troops(infantry=1)
        game.phase, game.selected, game.target = "attack", source.name, defender.name
        game.roll_attack()
        self.assertEqual(game.phase, "retreat")
        previous = destination.troops["infantry"]
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=destination.pos)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=main.make_buttons()["invade_confirm"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(destination.troops["infantry"], previous + 1)
        self.assertEqual(defender.owner, 0)
        self.assertEqual(game.phase, "attack")

    def test_bomber_retreat_selection_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        source = game.territories["Japan"]
        defender = game.territories["Kamchatka"]
        destination = game.territories["Yakutsk"]
        source.owner = 0
        source.troops = troops(fighter_plane=2)
        defender.troops = troops(bomber=2)
        game.phase, game.selected, game.target = "attack", source.name, defender.name
        game.roll_attack()
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=destination.pos)],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=main.make_buttons()["invade_confirm"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(destination.troops["bomber"], 2)
        self.assertEqual(defender.owner, 0)
        self.assertEqual(game.phase, "attack")

    def test_submarine_retreat_selection_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        source = game.territories["Mariana Trench"]
        defender = game.territories["Tonga Trench"]
        destination = game.territories["South Sandwich Trench"]
        source.owner = 0
        source.troops = troops(fighter_plane=2)
        defender.troops = troops(submarine=1)
        destination.troops = troops(battleship=1)
        game.phase, game.selected, game.target = "attack", source.name, defender.name
        game.roll_attack()
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=destination.pos)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(destination.troops["submarine"], 1)
        self.assertEqual(defender.owner, 0)

    def test_carrier_retreat_selection_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        source = game.territories["Mariana Trench"]
        defender = game.territories["Tonga Trench"]
        destination = game.territories["South Sandwich Trench"]
        source.owner = 0
        source.troops = troops(battleship=2)
        defender.troops = troops(aircraft_carrier=1)
        destination.troops = troops(battleship=1)
        game.phase, game.selected, game.target = "attack", source.name, defender.name
        game.roll_attack()
        self.assertEqual(game.pending_retreat["kind"], "aircraft carrier")
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=destination.pos)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(destination.troops["aircraft carrier"], 1)
        self.assertEqual(defender.owner, 0)

    def test_naval_selection_round_lock_and_withdrawal_through_game_loop(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            territory.owner = 1
        source = game.territories["Indonesia"]
        target = game.territories["New Guinea"]
        ocean = game.territories["Mariana Trench"]
        destination = game.territories["Tonga Trench"]
        for territory in (source, ocean, destination):
            territory.owner = 0
        source.troops = troops(tank=3)
        target.troops = troops(tank=2, fighter_plane=1)
        ocean.troops = troops(battleship=3)
        destination.troops = troops(battleship=1)
        game.phase = "attack"
        buttons = main.make_buttons()
        positions = [(160, 520), source.pos, target.pos, ocean.pos, ocean.pos,
                     buttons["roll"].center, buttons["end_attack"].center,
                     buttons["roll"].center, destination.pos]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)]
                  for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        rolls = ([6] * 3 + [1] * 3 + [1] * 3 + [6] * 3 + [1] * 2 + [6] +
                 [1] * 3 + [6] * 3)
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events), \
                patch.object(main.random, "randint", side_effect=rolls):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.phase, "attack")
        self.assertIsNone(game.naval_battle)
        self.assertEqual(destination.troops["battleship"], 2)
        self.assertEqual(target.owner, 1)

    def test_naval_selection_can_be_cancelled_through_game_loop(self):
        game = main.RiskGame(2)
        source, target = game.territories["Indonesia"], game.territories["New Guinea"]
        ocean = game.territories["Mariana Trench"]
        source.owner = ocean.owner = 0
        target.owner = 1
        source.troops, ocean.troops = troops(tank=2), troops(battleship=2)
        game.phase = "attack"
        positions = [(160, 520), source.pos, target.pos, ocean.pos,
                     main.make_buttons()["end_attack"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)]
                  for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.phase, "attack")
        self.assertIsNone(game.target)
        self.assertEqual(game.naval_selection, {})
        self.assertEqual(ocean.troops["battleship"], 2)


class BlitzTests(unittest.TestCase):
    def test_blitz_mode_can_be_selected_on_home_page(self):
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 590))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.QUIT)],
        ]
        game = main.RiskGame(2, blitz=True)
        with patch.object(main, "RiskGame", return_value=game) as create_game, \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        create_game.assert_called_once_with(2, blitz=True)
        self.assertTrue(game.manual_invasion_after_capture)

    def test_blitz_doubles_income_but_not_transferred_or_recovered_materials(self):
        standard = main.RiskGame(2)
        blitz = main.RiskGame(2, blitz=True)
        for game in (standard, blitz):
            for territory in game.territories.values():
                territory.owner = 0 if territory.continent == "South America" else 1
            if game.blitz:
                game.player = 1
                game.begin_turn()
                game.player = 0
            game.begin_turn()
        self.assertEqual(blitz.material_total(0), standard.material_total(0) * 2)
        self.assertEqual(blitz.unallocated_materials, standard.unallocated_materials * 2)
        blitz.select("Brazil")
        amount = blitz.unallocated_materials
        before = blitz.material_total(0)
        blitz.allocate_materials(amount)
        self.assertEqual(blitz.material_total(0), before + amount)
        blitz.select("Brazil")
        blitz.begin_material_transfer()
        before = blitz.material_total(0)
        blitz.transfer_materials(3)
        self.assertEqual(blitz.material_total(0), before)
        source, target, destination = (blitz.territories[name] for name in ("Japan", "Kamchatka", "Yakutsk"))
        source.owner = 0
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        target.material_stock = {"wood": 2, "stone": 3, "grain": 4}
        before = destination.material_stock.copy()
        blitz.phase, blitz.selected, blitz.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            blitz.roll_attack()
        self.assertEqual(destination.material_stock,
                         {kind: before[kind] + value for kind, value in
                          {"wood": 2, "stone": 3, "grain": 4}.items()})

    def test_blitz_removes_capacity_limits_and_carrier_restrictions(self):
        game = main.RiskGame(2, blitz=True)
        source, target = game.territories["Mariana Trench"], game.territories["Tonga Trench"]
        source.owner = target.owner = 0
        source.troops = troops(battleship=1, fighter_plane=12, bomber=10, aircraft_carrier=2)
        target.troops = troops(battleship=1, fighter_plane=12, bomber=10, aircraft_carrier=3)
        self.assertEqual(target.room_for("fighter plane", 10), 10)
        self.assertEqual(target.room_for("bomber", 10), 10)
        self.assertEqual(source.movable_carriers(), 2)
        self.assertEqual(game.capture_carriers_to_move(source, target, "battleship"), 2)
        game.phase, game.selected, game.target = "fortify", source.name, target.name
        game.troop_type, game.fortify_count = "aircraft carrier", 2
        game.fortify()
        self.assertEqual(target.troops["aircraft carrier"], 5)
        land = game.territories["Japan"]
        land.owner = 0
        land.troops = troops(tank=8)
        land.material_stock = {"wood": 0, "stone": 0, "grain": 3}
        game.phase, game.selected, game.troop_type = "reinforce", land.name, "tank"
        game.buy_troop()
        self.assertEqual(land.troops["tank"], 9)

    def test_blitz_allows_full_bomber_retreat_into_full_territory(self):
        game = main.RiskGame(2, blitz=True)
        for territory in game.territories.values():
            territory.owner = 1
        source, target, destination = (game.territories[name] for name in ("Japan", "Kamchatka", "Yakutsk"))
        source.owner = 0
        source.troops = troops(fighter_plane=2)
        target.troops = troops(bomber=6)
        destination.troops = troops(tank=1, bomber=4)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        game.roll_attack()
        self.assertIn(destination.name, game.pending_retreat["destinations"])
        game.select(destination.name)
        self.assertEqual(destination.troops["bomber"], 10)
        self.assertEqual(target.owner, 0)

    def test_blitz_continent_display_doubles_bonus_and_excludes_oceans(self):
        pygame.init()
        try:
            game = main.RiskGame(2, blitz=True)
            for territory in game.territories.values():
                territory.owner = 0 if territory.continent == "North America" and not territory.is_ocean else 1
            surface = pygame.Surface((main.WIDTH, main.HEIGHT))
            with patch.object(main, "text", wraps=main.text) as render_text:
                main.draw_infrastructure_panel(surface, game, main.make_buttons())
            north_america = next(call for call in render_text.call_args_list if call.args[1] == "North America")
            bonus = next(call for call in render_text.call_args_list
                         if call.args[1] == "+30" and call.args[2][1] == north_america.args[2][1])
            self.assertEqual(bonus.args[4], main.PLAYER_COLORS[0])
        finally:
            pygame.quit()

    def test_blitz_starts_with_double_total_armies(self):
        for players in (2, 3, 4, 5, 6):
            game = main.RiskGame(players, blitz=True)
            for player in range(players):
                self.assertEqual(game.start_pools[player] + game.owned_count(player),
                                 2 * game.STARTING_ARMIES[players])

    def test_two_player_blitz_generates_inactive_player_income_at_turn_start(self):
        game = main.RiskGame(2, blitz=True)
        for territory in game.territories.values():
            territory.owner = 0 if territory.continent == "South America" else 1
        game.start_pools = [1, 1]
        game.pool = 1
        while game.phase == "setup":
            game.select(game.owned(game.player)[0].name)
        self.assertEqual(game.player, 0)
        self.assertEqual(game.phase, "reinforce")
        self.assertGreater(game.material_total(1) + game.pending_income[1], 0)
        self.assertEqual(game.material_total(0), 0)
        game.end_reinforcement()
        self.assertEqual(game.phase, "attack")
        game.next_player()
        self.assertEqual(game.player, 1)
        self.assertEqual(game.pending_income[1], 0)
        self.assertGreater(game.material_total(0), 0)
        self.assertIn(game.phase, ("allocate", "reinforce"))

    def test_standard_and_multiplayer_blitz_keep_original_opening_order(self):
        for players, blitz in ((2, False), (3, True)):
            with self.subTest(players=players, blitz=blitz):
                game = main.RiskGame(players, blitz=blitz)
                while game.phase == "setup":
                    choices = [territory for territory in game.owned(game.player)
                               if territory.room_for(territory.starting_type(), 1)]
                    game.select(choices[0].name)
                self.assertEqual(game.player, 0)

    def test_multiplayer_blitz_bonuses_accumulate_until_players_turn(self):
        game = main.RiskGame(3, blitz=True)
        for territory in game.territories.values():
            territory.owner = 0
        game.territories["Brazil"].owner = 1
        game.territories["Japan"].owner = 2
        game.player = 0
        game.begin_turn()
        self.assertEqual(game.pending_income, [0, 16, 16])
        self.assertEqual(game.territories["Brazil"].materials, 6)
        game.player = 1
        game.begin_turn()
        self.assertEqual(game.phase, "allocate")
        self.assertEqual(game.unallocated_materials, 16)
        self.assertEqual(game.pending_income[2], 32)
        self.assertEqual(game.territories["Japan"].materials, 12)
        game.select("Brazil")
        game.allocate_materials(16)
        game.player = 2
        game.begin_turn()
        self.assertEqual(game.unallocated_materials, 32)
        self.assertEqual(game.pending_income[2], 0)

    def test_blitz_allows_only_workshops_and_trading_posts(self):
        game = main.RiskGame(2, blitz=True)
        land = next(t for t in game.owned(0) if not t.is_ocean)
        land.materials = 300
        game.phase, game.selected = "reinforce", land.name
        for method in (game.buy_supply_depot, game.buy_factory, game.buy_hospital,
                       game.buy_transportation_post):
            method()
        self.assertEqual(land.materials, 300)
        self.assertEqual((land.supply_depots, land.factories, land.hospitals, land.workshops,
                          land.trading_posts, land.transportation_posts), (0, 0, 0, 0, 0, 0))
        buttons = main.make_buttons()
        tabs = {view: rect for view, _, rect in buttons["panel_tabs"]}
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tabs["infrastructure"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events), \
                patch.object(main, "draw_infrastructure_panel") as draw_infrastructure:
            with self.assertRaises(SystemExit):
                main.main()
        draw_infrastructure.assert_called()

    def test_blitz_workshops_and_trading_posts_can_be_built_and_apply_costs(self):
        game = main.RiskGame(2, blitz=True)
        land = next(t for t in game.owned(0) if not t.is_ocean)
        land.materials = 300
        game.phase, game.selected = "reinforce", land.name
        game.buy_workshop()
        self.assertEqual(land.workshops, 1)
        self.assertEqual(game.troop_cost(land, "fighter plane"), 13)
        game.buy_workshop()
        game.buy_workshop()
        self.assertEqual(land.workshops, 2)
        self.assertIn("maximum", game.logs[-1])
        self.assertEqual(game.troop_cost(land, "fighter plane"), 11)
        self.assertEqual(game.troop_cost(land, "tank"), 3)
        self.assertEqual(game.troop_cost(land, "infantry"), 1)
        game.buy_trading_post()
        self.assertEqual(land.trading_posts, 1)
        land.material_stock = {"wood": 11, "stone": 0, "grain": 0}
        before = land.troops["fighter plane"]
        game.troop_type = "fighter plane"
        game.buy_troop()
        self.assertEqual(land.troops["fighter plane"], before + 1)
        self.assertEqual(land.materials, 0)

    def test_blitz_infrastructure_panel_only_shows_available_buildings(self):
        pygame.init()
        try:
            game = main.RiskGame(2, blitz=True)
            territory = next(t for t in game.owned(0) if not t.is_ocean)
            territory.materials = 300
            game.phase, game.selected = "reinforce", territory.name
            surface = pygame.Surface((main.WIDTH, main.HEIGHT))
            with patch.object(main, "draw_button", wraps=main.draw_button) as draw:
                main.draw_infrastructure_panel(surface, game, main.make_buttons())
            self.assertEqual([call.args[2] for call in draw.call_args_list],
                             ["BUILD WORKSHOP", "BUILD TRADING POST"])
        finally:
            pygame.quit()

    def test_blitz_workshop_and_trading_post_buttons_through_game_loop(self):
        game = main.RiskGame(2, blitz=True)
        land = next(t for t in game.owned(0) if not t.is_ocean)
        land.materials = 120
        game.phase, game.selected = "reinforce", land.name
        buttons = main.make_buttons()
        tab = dict((view, rect) for view, _, rect in buttons["panel_tabs"])["infrastructure"]
        positions = [(160, 520), tab.center, buttons["buy_workshop"].center,
                     buttons["buy_trading_post"].center]
        events = [[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)] for pos in positions]
        events.append([pygame.event.Event(pygame.QUIT)])
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual((land.workshops, land.trading_posts, land.materials), (1, 1, 54))

    def test_blitz_carrier_button_and_keyboard_shortcut_are_unavailable(self):
        game = main.RiskGame(2, blitz=True)
        ocean = game.territories["Mariana Trench"]
        ocean.owner = 0
        ocean.materials = 60
        game.phase, game.selected, game.troop_type = "reinforce", ocean.name, "tank"
        buttons = main.make_buttons()
        carrier = dict(buttons["troop_type"])["aircraft carrier"]
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=carrier.center)],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_7, unicode="7")],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events), \
                patch.object(main, "draw_button", wraps=main.draw_button) as draw:
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(game.troop_type, "tank")
        self.assertFalse(any(call.args[1] == carrier and call.args[2] == "Car" for call in draw.call_args_list))
        game.troop_type = "aircraft carrier"
        game.buy_troop()
        self.assertEqual(ocean.troops["aircraft carrier"], 0)

    def test_blitz_land_troops_can_capture_and_hold_ocean_but_ships_cannot_enter_land(self):
        game = main.RiskGame(2, blitz=True)
        source, ocean = game.territories["Japan"], game.territories["Mariana Trench"]
        source.owner, ocean.owner = 0, 1
        source.troops, ocean.troops = troops(tank=2), troops(battleship=1)
        game.phase = "attack"
        game.select(source.name)
        game.select(ocean.name)
        self.assertEqual(game.target, ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 4):
            game.roll_attack()
        self.assertEqual(ocean.owner, 0)
        self.assertEqual(ocean.troops["tank"], 1)
        self.assertTrue(ocean.allows("infantry"))
        self.assertFalse(source.allows("battleship"))
        self.assertFalse(source.allows("submarine"))
        ocean.material_stock = {"wood": 0, "stone": 0, "grain": 3}
        game.phase, game.selected, game.troop_type = "reinforce", ocean.name, "tank"
        game.buy_troop()
        self.assertEqual(ocean.troops["tank"], 2)

    def test_blitz_splits_same_type_reinforcements_after_pairing_all_types(self):
        game = main.RiskGame(2, blitz=True)
        for territory in game.territories.values():
            territory.owner = 1
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        source.owner = 0
        source.troops = troops(tank=6)
        target.troops = troops(tank=1, fighter_plane=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", return_value=1):
            game.roll_attack()
        self.assertEqual([(r[0], len(r[1]), r[2]) for r in game.last_roll],
                         [("tank", 9, "tank"), ("tank", 6, "fighter plane")])
        self.assertEqual(source.troops["tank"], 1)
        self.assertEqual(target.troops["tank"], 5)
        self.assertEqual(target.owner, 0)

    def test_blitz_losing_attacking_group_is_entirely_destroyed(self):
        game = main.RiskGame(2, blitz=True)
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        source.owner, target.owner = 0, 1
        source.troops, target.troops = troops(tank=4), troops(tank=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[1] * 9 + [6] * 3):
            game.roll_attack()
        self.assertEqual(source.troops["tank"], 1)
        self.assertEqual(target.troops["tank"], 1)
        self.assertTrue(any("3 attackers" in line for line in game.logs))

    def test_blitz_defending_groups_lose_all_members(self):
        game = main.RiskGame(2, blitz=True)
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        source.owner, target.owner = 0, 1
        source.troops, target.troops = troops(tank=2), troops(tank=3)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 9):
            game.roll_attack()
        self.assertEqual(len(game.last_roll[0][3]), 9)
        self.assertEqual(target.troops["tank"], 1)
        self.assertEqual(target.owner, 0)

    def test_blitz_submarines_triple_their_dice_bonus(self):
        game = main.RiskGame(2, blitz=True)
        source, target = game.territories["Mariana Trench"], game.territories["Tonga Trench"]
        source.owner, target.owner = 0, 1
        source.troops = troops(battleship=2, submarine=2)
        target.troops = troops(battleship=1, submarine=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", return_value=1):
            game.roll_attack()
        self.assertEqual(len(game.last_roll[0][1]), 8)
        self.assertEqual(len(game.last_roll[0][3]), 7)

    def test_blitz_grouped_bombers_each_apply_infantry_bonus(self):
        game = main.RiskGame(2, blitz=True)
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        source.owner, target.owner = 0, 1
        source.troops = troops(infantry=1, bomber=3)
        target.troops = troops(tank=1, infantry=3)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 21 + [1] * 3):
            game.roll_attack()
        self.assertIn("Bombers eliminated 3 infantry after the duels.", game.logs)
        self.assertEqual(target.owner, 0)

    def test_blitz_naval_group_losses_are_removed_from_all_origins(self):
        game = main.RiskGame(2, blitz=True)
        source, target = game.territories["Indonesia"], game.territories["New Guinea"]
        source.owner, target.owner = 0, 1
        source.troops = troops(tank=2)
        target.troops = troops(tank=1, battleship=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        game.naval_battle = {"ships": {"Mariana Trench": 1, "Tonga Trench": 2}, "reserve": "tank"}
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3 + [1] * 6 + [6] * 4):
            game.roll_attack()
        self.assertEqual(game.naval_battle["ships"], {"Mariana Trench": 0, "Tonga Trench": 0})
        self.assertEqual(source.troops["tank"], 2)
        self.assertEqual(target.troops["battleship"], 1)

    def test_blitz_ferry_can_relocate_three_times_not_four(self):
        game = main.RiskGame(2, blitz=True)
        first, second = game.territories["Japan"], game.territories["Brazil"]
        first.owner = second.owner = 0
        first.troops = troops(tank=1, materials_ferry=1)
        second.troops = troops(tank=1)
        game.phase = "ferry_relocate"
        for source, target in ((first, second), (second, first), (first, second)):
            game.select(source.name)
            game.select(target.name)
            game.relocate_ferry()
            self.assertEqual(game.phase, "ferry_cargo")
            game.confirm_ferry_cargo()
        game.select(second.name)
        self.assertIsNone(game.selected)
        self.assertEqual(second.troops["materials ferry"], 1)


class NavalAttackTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.source = self.game.territories["Indonesia"]
        self.target = self.game.territories["New Guinea"]
        self.ocean = self.game.territories["Mariana Trench"]
        self.other = self.game.territories["Tonga Trench"]
        for territory in (self.source, self.ocean, self.other):
            territory.owner = 0
        self.source.troops = troops(tank=2)
        self.target.troops = troops(tank=1)
        self.ocean.troops = troops(battleship=3)
        self.other.troops = troops(battleship=1, fighter_plane=1)
        self.game.phase = "attack"

    def select_target(self):
        self.game.select(self.source.name)
        self.game.select(self.target.name)
        self.assertEqual(self.game.phase, "naval_select")

    def test_select_multiple_origins_and_keep_garrisons(self):
        self.select_target()
        self.assertEqual(self.game.naval_options(), {self.ocean.name: 2, self.other.name: 1})
        self.game.select(self.ocean.name)
        self.game.select(self.ocean.name)
        self.game.select(self.other.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.begin_naval_battle()
        self.assertEqual(self.target.troops, troops(tank=1))
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.ocean.troops, troops(battleship=1))
        self.assertEqual(self.other.troops, troops(fighter_plane=1))
        self.assertEqual(self.game.pending_retreat["count"], 3)
        self.game.select(self.other.name)
        self.assertEqual(self.other.troops, troops(battleship=3, fighter_plane=1))
        self.assertEqual(self.game.phase, "attack")
        self.assertIsNone(self.game.naval_battle)

    def test_selection_cycles_and_excludes_last_ocean_garrison(self):
        self.other.troops = troops(battleship=1, submarine=2)
        self.select_target()
        self.assertNotIn(self.other.name, self.game.naval_options())
        self.game.select(self.other.name)
        self.assertEqual(self.game.naval_selection, {})
        for expected in (1, 2, 0):
            self.game.select(self.ocean.name)
            self.assertEqual(self.game.naval_selection[self.ocean.name], expected)

    def test_ocean_source_keeps_battleship_reserve(self):
        self.source = self.ocean
        self.source.troops = troops(battleship=3, fighter_plane=1)
        self.select_target()
        self.assertEqual(self.game.naval_options()[self.ocean.name], 2)
        self.game.select(self.ocean.name)
        self.game.select(self.ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 2 + [1] * 3):
            self.game.begin_naval_battle()
        self.assertEqual(self.source.troops, troops(battleship=1))
        self.assertEqual(self.target.troops, troops(fighter_plane=1))
        self.game.select(self.ocean.name)
        self.assertEqual(self.ocean.troops, troops(battleship=3))

    def test_fleet_loss_and_round_lock_then_withdrawal(self):
        self.source.troops = troops(tank=3)
        self.target.troops = troops(tank=2, fighter_plane=1)
        self.select_target()
        self.game.select(self.ocean.name)
        self.game.select(self.ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3 +
                          [1] * 3 + [6] * 3 + [1] * 2 + [6]):
            self.game.begin_naval_battle()
        self.assertEqual(self.game.phase, "attack")
        self.assertEqual(sum(self.game.naval_battle["ships"].values()), 1)
        self.game.select(self.other.name)
        self.assertEqual((self.game.selected, self.game.target), (self.source.name, self.target.name))
        with patch.object(main.random, "randint", side_effect=[1] * 3 + [6] * 3):
            self.game.roll_attack()
        self.assertEqual(self.game.phase, "retreat")
        self.assertEqual(self.game.pending_retreat["kind"], "battleship")
        self.assertEqual(self.target.owner, 1)
        self.game.select(self.ocean.name)
        self.assertEqual(self.ocean.troops["battleship"], 2)
        self.assertEqual(self.source.troops, troops(tank=1))

    def test_last_land_attacker_death_stops_remaining_ship_duels(self):
        self.target.troops = troops(tank=1, fighter_plane=1)
        self.select_target()
        self.game.select(self.ocean.name)
        with patch.object(main.random, "randint", side_effect=[1] * 3 + [6] * 3) as roll:
            self.game.begin_naval_battle()
        self.assertEqual(roll.call_count, 6)
        self.assertEqual(self.target.troops, troops(tank=1, fighter_plane=1))
        self.assertEqual(self.game.pending_retreat["kind"], "battleship")
        self.assertEqual(self.game.pending_retreat["count"], 1)

    def test_attacker_infantry_retreat_ends_battle(self):
        self.source.troops = troops(infantry=2)
        self.target.troops = troops(fighter_plane=1)
        retreat = self.game.territories["Southeast Asia"]
        retreat.owner = 0
        self.select_target()
        self.game.select(self.ocean.name)
        self.game.select(self.ocean.name)
        with patch.object(main.random, "randint", side_effect=[1, 1, 6]):
            self.game.begin_naval_battle()
        self.assertEqual(self.game.pending_retreat["kind"], "infantry")
        self.game.select(retreat.name)
        self.assertEqual(self.game.pending_retreat["kind"], "battleship")
        self.assertEqual(self.target.owner, 1)
        self.game.select(self.other.name)
        self.assertEqual(self.game.phase, "attack")

    def test_defender_retreat_precedes_capture_and_withdrawal(self):
        self.source.owner = 1
        self.source = self.ocean
        self.source.troops = troops(battleship=3, fighter_plane=1)
        self.target.troops = troops(infantry=1)
        self.select_target()
        self.game.select(self.ocean.name)
        self.game.begin_naval_battle()
        self.assertEqual(self.game.pending_retreat["kind"], "infantry")
        self.assertEqual(self.game.pending_retreat["source"], self.target.name)
        self.game.select("Indonesia")
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.game.pending_retreat["kind"], "battleship")
        self.game.select(self.ocean.name)
        self.assertEqual(self.target.troops, troops(fighter_plane=1))

    def test_defending_bomber_retreat_precedes_withdrawal(self):
        self.target.troops = troops(bomber=1)
        self.select_target()
        self.game.select(self.ocean.name)
        self.game.begin_naval_battle()
        self.assertEqual(self.game.pending_retreat["kind"], "bomber")
        self.game.select("Eastern Australia")
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.game.pending_retreat["kind"], "battleship")
        self.game.select(self.target.name)
        self.assertEqual(self.game.phase, "retreat")
        self.game.select(self.ocean.name)
        self.assertEqual(self.game.phase, "attack")

    def test_all_ships_lost_still_locks_battle_until_capture(self):
        self.source.troops = troops(tank=3)
        self.target.troops = troops(tank=2, fighter_plane=1)
        self.select_target()
        self.game.select(self.ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3 +
                          [1] * 3 + [6] * 3 + [1] * 2 + [6]):
            self.game.begin_naval_battle()
        self.assertEqual(sum(self.game.naval_battle["ships"].values()), 0)
        self.game.select(self.other.name)
        self.assertEqual(self.game.target, self.target.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(self.target.owner, 1)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1]):
            self.game.roll_attack()
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.game.phase, "attack")
        self.assertIsNone(self.game.naval_battle)

    def test_victory_waits_for_withdrawal(self):
        for territory in self.game.territories.values():
            territory.owner = 0
        self.target.owner = 1
        self.select_target()
        self.game.select(self.ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.begin_naval_battle()
        self.assertEqual(self.game.winner, 0)
        self.assertEqual(self.game.phase, "retreat")
        self.game.select(self.other.name)
        self.assertEqual(self.game.phase, "game_over")

    def test_zero_selected_ships_runs_normal_battle(self):
        self.select_target()
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.begin_naval_battle()
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.ocean.troops["battleship"], 3)
        self.assertIsNone(self.game.naval_battle)
        self.assertEqual(self.game.phase, "attack")


class TerritoryShapeTests(unittest.TestCase):
    def test_every_territory_has_a_selectable_shape_and_marker(self):
        territories = main.build_territories()
        shapes = main.territory_shapes()
        self.assertEqual(set(shapes), set(territories))
        for name, territory in territories.items():
            with self.subTest(territory=name):
                self.assertGreater(shapes[name][0].count(), 0)
                self.assertEqual(main.territory_at(territory.pos, territories), name)

    def test_land_regions_cover_country_outlines_without_ocean_spill(self):
        territories = main.build_territories()
        shapes = main.territory_shapes()
        land_surface = pygame.Surface(main.MAP_RECT.size, pygame.SRCALPHA)
        for country in main.load_countries():
            for polygon in country["polygons"]:
                points = [
                    (x - main.MAP_RECT.left, y - main.MAP_RECT.top)
                    for x, y in (main.project_coordinates(lon, lat) for lon, lat in polygon)
                ]
                if len(points) >= 3:
                    pygame.draw.polygon(land_surface, (255, 255, 255, 255), points)
        land = pygame.mask.from_surface(land_surface)
        covered = pygame.Mask(main.MAP_RECT.size)
        for name, territory in territories.items():
            shape = shapes[name][0]
            if territory.is_ocean:
                self.assertEqual(shape.overlap_mask(land, (0, 0)).count(), 0, name)
            else:
                covered.draw(shape, (0, 0))
        missing = land.copy()
        missing.erase(covered, (0, 0))
        self.assertEqual(missing.count(), 0)
        extra = covered.copy()
        extra.erase(land, (0, 0))
        self.assertEqual(extra.count(), 0)

    def test_hit_testing_follows_land_and_zoom(self):
        territories = main.build_territories()
        self.assertIsNone(main.territory_at((450, 450), territories))
        shape = main.territory_shapes()["Brazil"][0]
        point = next(
            (x + main.MAP_RECT.left, y + main.MAP_RECT.top)
            for y in range(main.MAP_RECT.height)
            for x in range(main.MAP_RECT.width)
            if shape.get_at((x, y))
            and main.territory_at((x + main.MAP_RECT.left, y + main.MAP_RECT.top), territories) == "Brazil"
            and (x + main.MAP_RECT.left - territories["Brazil"].pos[0]) ** 2
            + (y + main.MAP_RECT.top - territories["Brazil"].pos[1]) ** 2 > 20 ** 2
        )
        self.assertEqual(main.territory_at(point, territories), "Brazil")
        zoom, offset = main.zoom_map(1, (0, 0), 2, point)
        screen_point = main.map_to_screen(point, zoom, offset)
        self.assertEqual(main.territory_at(main.screen_to_map(screen_point, zoom, offset), territories), "Brazil")


class LandBorderLinkTests(unittest.TestCase):
    def test_southeast_asia_name_and_bering_link_in_both_modes(self):
        for blitz in (False, True):
            with self.subTest(blitz=blitz):
                game = main.RiskGame(2, blitz=blitz)
                self.assertIn("Southeast Asia", game.territories)
                self.assertNotIn("Siam", game.territories)
                self.assertIn("Southeast Asia", main.territory_shapes())
                self.assertEqual(main.TERRITORY_LABELS["Southeast Asia"], "SEA")
                self.assertIn("Alaska", game.territories["Kamchatka"].neighbors)
                self.assertIn("Kamchatka", game.territories["Alaska"].neighbors)

    def test_all_land_links_follow_visible_borders_and_are_bidirectional(self):
        territories = main.build_territories()
        shapes = main.territory_shapes()
        for territory in territories.values():
            for name in territory.neighbors:
                neighbor = territories[name]
                with self.subTest(source=territory.name, destination=name):
                    self.assertIn(territory.name, neighbor.neighbors)
                    if (territory.is_ocean or neighbor.is_ocean or "Iceland" in (territory.name, name)
                            or frozenset((territory.name, name)) in main.SPECIAL_LAND_LINKS):
                        continue
                    shape = shapes[territory.name][0]
                    other = shapes[name][0]
                    self.assertTrue(any(shape.overlap(other, offset) is not None
                                        for offset in ((0, 0), (1, 0), (-1, 0),
                                                       (0, 1), (0, -1))))

    def test_ocean_connections_unchanged_in_both_directions(self):
        original = main.build_base_territories()
        territories = main.build_territories()
        for name, territory in original.items():
            original_ocean_links = {neighbor for neighbor in territory.neighbors
                                    if territory.is_ocean or original[neighbor].is_ocean}
            actual_ocean_links = {neighbor for neighbor in territories[name].neighbors
                                  if territory.is_ocean or territories[neighbor].is_ocean}
            with self.subTest(territory=name):
                self.assertEqual(actual_ocean_links, original_ocean_links)

    def test_iceland_retains_its_original_links(self):
        original = main.build_base_territories()
        territories = main.build_territories()
        self.assertEqual(territories["Iceland"].neighbors, original["Iceland"].neighbors)
        for name in original["Iceland"].neighbors:
            self.assertIn("Iceland", territories[name].neighbors)

    def test_wilkes_land_and_antarctic_peninsula_are_connected_for_attacks(self):
        for source_name, target_name in (("Wilkes Land", "Antarctic Peninsula"),
                                         ("Antarctic Peninsula", "Wilkes Land")):
            with self.subTest(source=source_name):
                game = main.RiskGame(2)
                source, target = game.territories[source_name], game.territories[target_name]
                source.owner, target.owner = 0, 1
                source.troops, target.troops = troops(tank=2), troops(tank=1)
                game.phase = "attack"
                game.select(source.name)
                game.select(target.name)
                self.assertEqual(game.target, target.name)
                with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
                    game.roll_attack()
                self.assertEqual(target.owner, 0)

    def test_special_land_links_draw_and_allow_attacks_in_both_directions(self):
        pygame.init()
        self.addCleanup(pygame.quit)
        surface = pygame.Surface((main.WIDTH, main.HEIGHT))
        territories = main.build_territories()
        with patch.object(pygame.draw, "line") as draw:
            main.draw_territory_connections(surface, territories, 1, (0, 0))
        lines = [frozenset((call.args[2], call.args[3])) for call in draw.call_args_list]
        pairs = (("Argentina", "Antarctic Peninsula"), ("Wilkes Land", "Eastern Australia"),
                 ("South Africa", "Enderby Land"), ("North Africa", "Brazil"),
                 ("Congo", "Egypt"),
                 ("Mongolia", "Afghanistan"), ("Alaska", "Kamchatka"))
        for first, second in pairs:
            for start, end in main.connection_segments(territories[first].pos, territories[second].pos):
                self.assertIn(frozenset((start, end)), lines)
            for source_name, target_name in ((first, second), (second, first)):
                with self.subTest(source=source_name, target=target_name):
                    game = main.RiskGame(2)
                    source, target = game.territories[source_name], game.territories[target_name]
                    source.owner, target.owner = 0, 1
                    source.troops, target.troops = troops(tank=2), troops(tank=1)
                    game.phase = "attack"
                    game.select(source.name)
                    game.select(target.name)
                    self.assertEqual(game.target, target.name)
                    with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
                        game.roll_attack()
                    self.assertEqual(target.owner, 0)

    def test_nonbordering_land_cannot_be_selected_or_attacked(self):
        game = main.RiskGame(2)
        game.phase = "attack"
        source, target = game.territories["Kamchatka"], game.territories["Mongolia"]
        source.owner, target.owner = 0, 1
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        self.assertIn(target.name, main.build_base_territories()[source.name].neighbors)
        self.assertNotIn(target.name, source.neighbors)
        game.select(source.name)
        game.select(target.name)
        self.assertIsNone(game.target)
        game.target = target.name
        with patch.object(main.random, "randint") as roll:
            game.roll_attack()
        roll.assert_not_called()
        self.assertEqual(target.owner, 1)


class MaterialsTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 0 if territory.continent == "South America" else 1

    def test_income_uses_territory_minimum_and_continent_bonus(self):
        self.game.begin_turn()
        self.assertEqual(self.game.material_total(0), 12)
        self.assertTrue(all(t.materials == 3 for t in self.game.owned(0)))
        self.assertEqual(self.game.unallocated_materials, 11)
        self.assertEqual(self.game.phase, "allocate")

    def test_factory_income_does_not_reduce_minimum_or_continent_bonus(self):
        self.game.territories["Brazil"].factories = 3
        self.game.begin_turn()
        self.assertEqual(self.game.territories["Brazil"].materials, 3)
        self.assertEqual(self.game.material_total(0), 12)
        self.assertEqual(self.game.unallocated_materials, 20)

    def test_income_counts_each_territory_including_remainder(self):
        game = self.game
        for territory in game.territories.values():
            territory.owner = 1
        for territory in list(game.territories.values())[1:12]:
            territory.owner = 0
        game.begin_turn()
        self.assertEqual(game.material_total(0), 33)
        self.assertEqual(game.phase, "reinforce")

    def test_continent_bonuses_are_tripled(self):
        self.assertEqual(main.CONTINENT_BONUSES, {
            "North America": 15, "South America": 6, "Europe": 15,
            "Africa": 9, "Asia": 21, "Australia": 6, "Antarctica": 9,
        })

    def test_ocean_ownership_does_not_affect_continent_bonus(self):
        game = self.game
        for territory in game.territories.values():
            territory.owner = 0 if territory.continent == "North America" and not territory.is_ocean else 1
        self.assertEqual(game.continent_owner("North America"), 0)
        game.begin_turn()
        self.assertEqual(game.unallocated_materials, main.CONTINENT_BONUSES["North America"])
        game.territories["Alaska"].owner = 1
        self.assertIsNone(game.continent_owner("North America"))

    def test_store_spend_and_collect_on_later_turn(self):
        game = self.game
        game.begin_turn()
        owned = game.territories["Brazil"]
        enemy = game.territories["Alaska"]
        initial_armies = owned.armies
        game.select(enemy.name)
        self.assertIsNone(game.selected)
        game.select(owned.name)
        game.allocate_materials(11)
        self.assertEqual(owned.materials, 14)
        game.select(owned.name)
        self.assertEqual(owned.armies, initial_armies)
        total_before_buy = game.material_total(0)
        game.buy_troop()
        self.assertEqual(owned.armies, initial_armies + 1)
        self.assertEqual(game.material_total(0), total_before_buy - main.TROOP_TYPES["tank"].cost)
        game.end_reinforcement()
        self.assertEqual(game.phase, "attack")
        self.assertIsNone(game.selected)
        game.next_player()
        self.assertEqual(game.player, 1)
        player_one_bonus_income = max(0, 9 - game.owned_count(1)) + sum(
            bonus for continent, bonus in main.CONTINENT_BONUSES.items()
            if all(t.owner == 1 for t in game.territories.values() if t.continent == continent)
        )
        owned_oceans = {t.name for t in game.owned(1) if t.is_ocean}
        player_one_local_income = sum(
            (1 + sum(
                1 for name in territory.neighbors
                if name in owned_oceans and game.territories[name].is_ocean
            ))
            for territory in game.owned(1)
            if not territory.is_ocean
        )
        self.assertGreaterEqual(
            game.material_total(1) + game.unallocated_materials,
            player_one_local_income + player_one_bonus_income,
        )
        if game.phase == "allocate":
            game.select(game.owned(1)[0].name)
            game.allocate_materials(game.unallocated_materials)
        game.end_reinforcement()
        game.next_player()
        self.assertEqual(game.material_total(0) + game.unallocated_materials, 43)
        self.assertGreaterEqual(game.material_total(1), player_one_local_income + player_one_bonus_income)

    def test_setup_still_uses_starting_armies(self):
        game = main.RiskGame(2)
        while game.phase == "setup":
            territory = next(t for t in game.owned(game.player)
                             if t.room_for(t.starting_type(), 1))
            game.select(territory.name)
        self.assertEqual(game.player, 0)
        self.assertIn(game.phase, ("reinforce", "allocate"))
        self.assertTrue(all(pool == 0 for pool in game.start_pools))
        self.assertEqual(game.material_total(1), 0)
        self.assertGreaterEqual(game.material_total(0) + game.unallocated_materials, 9)

    def test_income_changes_with_control(self):
        game = self.game
        game.begin_turn()
        game.select("Peru")
        game.allocate_materials(game.unallocated_materials)
        game.territories["Brazil"].owner = 1
        game.end_reinforcement()
        game.next_player()
        if game.phase == "allocate":
            game.select(game.owned(1)[0].name)
            game.allocate_materials(game.unallocated_materials)
        game.end_reinforcement()
        game.next_player()
        self.assertEqual(game.material_total(0) + game.unallocated_materials, 35)

    def test_allocation_can_be_split_among_any_owned_territories(self):
        game = self.game
        game.begin_turn()
        game.allocate_materials(1)
        self.assertEqual(game.unallocated_materials, 11)
        game.select("Brazil")
        game.allocate_materials(3)
        game.select("Peru")
        game.allocate_materials(100)
        self.assertEqual(game.territories["Brazil"].materials, 6)
        self.assertEqual(game.territories["Peru"].materials, 11)
        self.assertEqual(game.phase, "reinforce")
        self.assertIsNone(game.selected)

    def test_purchase_uses_only_selected_local_balance(self):
        game = self.game
        game.phase = "reinforce"
        brazil, peru = game.territories["Brazil"], game.territories["Peru"]
        brazil.materials, peru.materials = 2, 100
        before = brazil.troops["tank"]
        game.buy_troop()
        self.assertIsNone(game.selected)
        game.select(brazil.name)
        self.assertEqual(brazil.troops["tank"], before)
        game.buy_troop()
        self.assertEqual(brazil.materials, 2)
        self.assertEqual(peru.materials, 100)
        self.assertIn("Not enough local", game.logs[-1])

    def test_transfers_follow_adjacency_and_can_continue_same_turn(self):
        game = self.game
        game.phase = "reinforce"
        brazil, peru, venezuela = (game.territories[name] for name in ("Brazil", "Peru", "Venezuela"))
        brazil.materials, peru.materials, venezuela.materials = 0, 12, 7
        game.select(brazil.name)
        game.begin_material_transfer()
        game.transfer_materials(7)
        self.assertEqual((brazil.materials, peru.materials, venezuela.materials), (7, 12, 0))
        self.assertEqual(game.selected, brazil.name)
        game.begin_material_transfer()
        game.transfer_materials(100)
        self.assertEqual((brazil.materials, peru.materials, venezuela.materials), (19, 0, 0))
        self.assertEqual(game.material_total(0), 19)

    def test_capture_redistributes_materials_to_former_owner(self):
        game = self.game
        source, target, destination = (game.territories[name] for name in ("Japan", "Kamchatka", "Yakutsk"))
        source.owner = 0
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        target.materials = 12
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.phase, "attack")
        self.assertEqual(target.materials, 0)
        self.assertEqual(destination.materials, 12)
        self.assertEqual(game.player, 0)

    def test_capture_of_last_territory_loses_materials_before_victory(self):
        game = self.game
        for territory in game.territories.values():
            territory.owner = 0
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        target.owner = 1
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        target.materials = 8
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.phase, "game_over")
        self.assertEqual(target.materials, 0)
        self.assertTrue(any("no territories" in line for line in game.logs))

    def test_naval_capture_withdraws_before_former_owner_allocates(self):
        game = self.game
        source, target = game.territories["Indonesia"], game.territories["New Guinea"]
        ocean = game.territories["Mariana Trench"]
        source.owner = ocean.owner = 0
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        ocean.troops = troops(battleship=2)
        target.materials = 9
        game.phase = "attack"
        game.select(source.name)
        game.select(target.name)
        game.select(ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.begin_naval_battle()
        self.assertEqual(game.phase, "retreat")
        self.assertEqual(game.pending_retreat["kind"], "battleship")
        game.select(ocean.name)
        self.assertEqual(game.phase, "attack")
        destination = game.closest_owned_territory(1, target.name)
        self.assertIsNotNone(destination)
        self.assertEqual(destination.materials, 9)
        self.assertIsNone(game.naval_battle)

    def test_invalid_transfer_does_not_reuse_previous_target(self):
        game = self.game
        game.phase = "reinforce"
        source, target, enemy = game.territories["Brazil"], game.territories["Peru"], game.territories["Alaska"]
        source.materials, target.materials = 5, 0
        game.select(target.name)
        game.begin_material_transfer()
        game.select(enemy.name)
        game.transfer_materials(5)
        self.assertEqual(source.materials, 0)
        self.assertEqual(target.materials, 5)
        self.assertIsNone(game.target)


class HospitalTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
            territory.materials = 0
        self.land = self.game.territories["Japan"]
        self.land.owner = 0
        self.game.phase = "reinforce"

    def test_purchase_requires_owned_selection_local_materials_and_reinforcement(self):
        game = self.game
        self.land.materials = 23
        game.territories["Mariana Trench"].materials = 100
        game.buy_hospital()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = "Kamchatka"
        game.buy_hospital()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = self.land.name
        game.buy_hospital()
        self.assertEqual((self.land.hospitals, self.land.materials), (0, 23))
        self.assertIn("Not enough local", game.logs[-1])
        self.land.materials = 48
        game.buy_hospital()
        game.buy_hospital()
        self.assertEqual((self.land.hospitals, self.land.materials), (1, 24))
        self.assertIn("maximum", game.logs[-1])
        self.assertEqual(game.territories["Mariana Trench"].materials, 100)
        game.phase = "attack"
        game.buy_hospital()
        self.assertEqual(self.land.hospitals, 1)
        self.assertIn("only be built during reinforcement", game.logs[-1])

    def test_hospital_remains_on_capture(self):
        game = self.game
        target = game.territories["Kamchatka"]
        self.land.troops = troops(tank=8)
        target.troops = troops(tank=1)
        target.hospitals = 1
        game.phase, game.selected, game.target = "attack", self.land.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual((target.owner, target.hospitals), (0, 1))


class InfrastructureLimitTests(unittest.TestCase):
    def test_workshops_stop_at_useful_limit_without_spending(self):
        for blitz, limit in ((False, 3), (True, 2)):
            with self.subTest(blitz=blitz):
                game = main.RiskGame(2, blitz=blitz)
                territory = next(t for t in game.owned(0) if not t.is_ocean)
                territory.materials = 300
                game.phase, game.selected = "reinforce", territory.name
                for _ in range(limit):
                    game.buy_workshop()
                remaining = territory.materials
                game.buy_workshop()
                self.assertEqual((territory.workshops, territory.materials), (limit, remaining))
                self.assertIn("maximum", game.logs[-1])

    def test_limits_are_per_territory_and_stacking_buildings_remain_unlimited(self):
        game = main.RiskGame(2)
        first, second = list(game.territories.values())[:2]
        first.owner = second.owner = 0
        first.materials = second.materials = 300
        game.phase, game.selected = "reinforce", first.name
        for _ in range(3):
            game.buy_factory()
            game.buy_supply_depot()
        game.buy_hospital()
        game.selected = second.name
        game.buy_hospital()
        self.assertEqual((first.factories, first.supply_depots), (3, 3))
        self.assertEqual((first.hospitals, second.hospitals), (1, 1))

    def test_build_buttons_disable_at_limit(self):
        pygame.init()
        try:
            for blitz in (False, True):
                with self.subTest(blitz=blitz):
                    game = main.RiskGame(2, blitz=blitz)
                    territory = next(t for t in game.owned(0) if not t.is_ocean)
                    territory.materials = 300
                    territory.workshops = 2 if blitz else 3
                    territory.trading_posts = territory.hospitals = territory.transportation_posts = 1
                    game.phase, game.selected = "reinforce", territory.name
                    with patch.object(main, "draw_button") as draw:
                        main.draw_infrastructure_panel(
                            pygame.Surface((main.WIDTH, main.HEIGHT)), game, main.make_buttons()
                        )
                    states = {call.args[2]: call.args[3] for call in draw.call_args_list}
                    self.assertFalse(states["BUILD WORKSHOP"])
                    self.assertFalse(states["BUILD TRADING POST"])
                    if not blitz:
                        self.assertFalse(states["BUILD HOSPITAL"])
                        self.assertFalse(states["BUILD TRANSPORT POST"])
                        self.assertTrue(states["BUILD FACTORY"])
                        self.assertTrue(states["BUILD SUPPLY DEPOT"])
        finally:
            pygame.quit()


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
            territory.materials = 0
        self.land = self.game.territories["Japan"]
        self.ocean = self.game.territories["Mariana Trench"]
        self.land.owner = self.ocean.owner = 0
        self.game.phase = "reinforce"

    def test_purchase_requires_reinforcement_owned_selection_local_materials(self):
        game = self.game
        self.land.materials, self.ocean.materials = 35, 100
        game.buy_workshop()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = "Kamchatka"
        game.buy_workshop()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = self.land.name
        game.buy_workshop()
        self.assertEqual((self.land.materials, self.land.workshops), (35, 0))
        self.assertIn("Not enough local", game.logs[-1])
        self.land.materials = 72
        game.buy_workshop()
        game.buy_workshop()
        self.assertEqual((self.land.materials, self.land.workshops), (0, 2))
        self.assertEqual(self.ocean.materials, 100)
        game.phase = "attack"
        game.buy_workshop()
        self.assertEqual(self.land.workshops, 2)
        self.assertIn("only be built during reinforcement", game.logs[-1])

    def test_workshops_reduce_non_tank_infantry_troop_costs(self):
        game = self.game
        self.land.materials = 100
        self.land.workshops = 2
        game.selected = self.land.name
        game.troop_type = "tank"
        game.buy_troop()
        self.assertEqual(self.land.materials, 97)
        game.troop_type = "infantry"
        game.buy_troop()
        self.assertEqual(self.land.materials, 96)
        game.troop_type = "fighter plane"
        game.buy_troop()
        self.assertEqual(self.land.materials, 83)
        self.land.workshops = 20
        game.troop_type = "materials ferry"
        game.buy_troop()
        self.assertEqual(self.land.materials, 83)


class TransportationPostTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
            territory.materials = 0
        self.land = self.game.territories["Japan"]
        self.other = self.game.territories["Brazil"]
        self.land.owner = self.other.owner = 0
        self.game.phase = "reinforce"

    def test_purchase_requires_reinforcement_owned_selection_local_materials(self):
        game = self.game
        self.land.materials, self.other.materials = 29, 100
        game.buy_transportation_post()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = "Kamchatka"
        game.buy_transportation_post()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = self.land.name
        game.buy_transportation_post()
        self.assertEqual((self.land.materials, self.land.transportation_posts), (29, 0))
        self.assertIn("Not enough local", game.logs[-1])
        self.land.materials = 60
        game.buy_transportation_post()
        game.buy_transportation_post()
        self.assertEqual((self.land.materials, self.land.transportation_posts), (30, 1))
        self.assertIn("maximum", game.logs[-1])
        self.assertEqual(self.other.materials, 100)
        game.phase = "attack"
        game.buy_transportation_post()
        self.assertEqual(self.land.transportation_posts, 1)
        self.assertIn("only be built during reinforcement", game.logs[-1])

    def test_transport_between_posts_during_ferry_phase(self):
        game = self.game
        source, destination = self.land, self.other
        source.materials = 40
        source.transportation_posts = 1
        destination.transportation_posts = 1
        game.phase = "ferry_relocate"
        game.select(source.name)
        game.select(destination.name)
        game.transport_materials_via_post()
        self.assertEqual(game.phase, "ferry_cargo")
        game.adjust_ferry_cargo(10)
        game.adjust_ferry_cargo("all")
        game.confirm_ferry_cargo()
        self.assertEqual((source.materials, destination.materials), (0, 40))
        self.assertEqual(game.phase, "ferry_relocate")

    def test_transport_between_adjacent_territories_needs_one_post(self):
        game = self.game
        source = game.territories["Brazil"]
        destination = game.territories["Peru"]
        source.owner = destination.owner = 0
        source.materials = 12
        source.transportation_posts = 1
        destination.transportation_posts = 0
        game.phase = "ferry_relocate"
        game.select(source.name)
        game.select(destination.name)
        game.transport_materials_via_post()
        self.assertEqual(game.phase, "ferry_cargo")
        game.adjust_ferry_cargo("all")
        game.confirm_ferry_cargo()
        self.assertEqual((source.materials, destination.materials), (0, 12))

    def test_transport_between_adjacent_territories_without_posts_fails(self):
        game = self.game
        source = game.territories["Brazil"]
        destination = game.territories["Peru"]
        source.owner = destination.owner = 0
        source.materials = 12
        source.transportation_posts = 0
        destination.transportation_posts = 0
        game.phase, game.selected, game.target = "ferry_relocate", source.name, destination.name
        game.transport_materials_via_post()
        self.assertEqual(game.phase, "ferry_relocate")
        self.assertIn("one post on adjacent territories", game.logs[-1])


class TradingPostTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
            territory.materials = 0
        self.land = self.game.territories["Japan"]
        self.other = self.game.territories["Brazil"]
        self.land.owner = self.other.owner = 0
        self.game.phase = "reinforce"

    def test_purchase_requires_reinforcement_owned_selection_local_materials(self):
        game = self.game
        self.land.materials, self.other.materials = 29, 100
        game.buy_trading_post()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = "Kamchatka"
        game.buy_trading_post()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = self.land.name
        game.buy_trading_post()
        self.assertEqual((self.land.materials, self.land.trading_posts), (29, 0))
        self.assertIn("Not enough local", game.logs[-1])
        self.land.materials = 60
        game.buy_trading_post()
        game.buy_trading_post()
        self.assertEqual((self.land.materials, self.land.trading_posts), (30, 1))
        self.assertIn("maximum", game.logs[-1])
        self.assertEqual(self.other.materials, 100)
        game.phase = "attack"
        game.buy_trading_post()
        self.assertEqual(self.land.trading_posts, 1)
        self.assertIn("only be built during reinforcement", game.logs[-1])

    def test_trading_post_makes_all_materials_fungible_for_purchases(self):
        game = self.game
        game.selected = self.land.name
        game.troop_type = "fighter plane"
        self.land.material_stock = {"wood": 45, "stone": 0, "grain": 0}
        game.buy_troop()
        self.assertEqual(self.land.troops["fighter plane"], 0)
        self.assertIn("Not enough local stone", game.logs[-1])
        self.land.trading_posts = 1
        game.buy_troop()
        self.assertEqual(self.land.troops["fighter plane"], 1)
        self.assertEqual(self.land.material_stock, {"wood": 30, "stone": 0, "grain": 0})
        game.buy_factory()
        self.assertEqual(self.land.factories, 1)
        self.assertEqual(self.land.material_stock, {"wood": 0, "stone": 0, "grain": 0})


class FactoryTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
            territory.materials = 0
        self.land = self.game.territories["Japan"]
        self.ocean = self.game.territories["Mariana Trench"]
        self.land.owner = self.ocean.owner = 0
        self.game.phase = "reinforce"

    def test_purchase_requires_reinforcement_owned_selection_and_local_materials(self):
        game = self.game
        self.land.materials, self.ocean.materials = 29, 100
        game.buy_factory()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = "Kamchatka"
        game.buy_factory()
        self.assertIn("Select an owned", game.logs[-1])
        game.selected = self.land.name
        game.buy_factory()
        self.assertEqual((self.land.materials, self.land.factories), (29, 0))
        self.assertIn("Not enough local", game.logs[-1])
        self.land.material_stock = {"wood": 20, "stone": 20, "grain": 20}
        game.buy_factory()
        game.buy_factory()
        self.assertEqual((self.land.materials, self.land.factories), (0, 2))
        self.assertEqual(self.ocean.materials, 100)
        game.phase = "attack"
        game.buy_factory()
        self.assertEqual(self.land.factories, 2)
        self.assertIn("only be built during reinforcement", game.logs[-1])

    def test_production_is_allocatable_stacks_and_does_not_reduce_bonus(self):
        game = self.game
        self.land.factories, self.ocean.factories = 2, 1
        enemy = game.territories["Kamchatka"]
        enemy.factories = 4
        remote = game.territories["Brazil"]
        remote.owner = 0
        game.begin_turn()
        self.assertEqual((self.land.materials, self.ocean.materials, remote.materials, enemy.materials),
                         (6, 0, 3, 0))
        self.assertEqual(game.unallocated_materials, 15)
        self.assertTrue(any("9 local materials and 15 bonus materials" in line for line in game.logs))
        game.select(remote.name)
        game.allocate_materials(6)
        self.assertEqual(remote.materials, 9)
        game.select(self.land.name)
        game.allocate_materials(9)
        self.assertEqual(game.phase, "reinforce")
        game.begin_turn()
        self.assertEqual((self.land.materials, self.ocean.materials, remote.materials), (21, 0, 12))
        self.assertEqual(game.unallocated_materials, 15)

    def test_capture_transfers_factory_and_its_production(self):
        game = self.game
        target = game.territories["Kamchatka"]
        self.land.troops = troops(tank=8)
        target.troops = troops(tank=1)
        target.factories = 2
        game.phase, game.selected, game.target = "attack", self.land.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual((target.owner, target.factories), (0, 2))
        game.begin_turn()
        self.assertEqual(target.materials, 3)
        self.assertEqual(game.unallocated_materials, 12)


class SupplyDepotTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.land = self.game.territories["Japan"]
        self.ocean = self.game.territories["Mariana Trench"]
        self.land.owner = self.ocean.owner = 0
        self.game.phase = "reinforce"

    def test_purchase_uses_local_materials_and_requires_selection_and_reinforcement(self):
        game = self.game
        self.land.materials, self.ocean.materials = 23, 100
        game.buy_supply_depot()
        self.assertIn("Select an owned", game.logs[-1])
        game.select(self.land.name)
        game.buy_supply_depot()
        self.assertEqual((self.land.materials, self.land.supply_depots), (23, 0))
        self.assertIn("Not enough local", game.logs[-1])
        self.land.materials = 48
        game.buy_supply_depot()
        game.buy_supply_depot()
        self.assertEqual((self.land.materials, self.land.supply_depots), (0, 2))
        self.assertEqual(self.ocean.materials, 100)
        game.phase = "attack"
        game.buy_supply_depot()
        self.assertEqual(self.land.supply_depots, 2)
        self.assertIn("only be built during reinforcement", game.logs[-1])

    def test_each_limited_type_gets_stacking_capacity(self):
        for territory in (self.land, self.ocean):
            territory.supply_depots = 2
        for kind, base in main.TROOP_LIMITS.items():
            with self.subTest(kind=kind):
                territory = self.ocean if kind in ("battleship", "submarine", "aircraft carrier") else self.land
                territory.troops = troops()
                territory.troops[kind] = base + 1
                territory.materials = 100
                self.game.selected, self.game.troop_type = territory.name, kind
                self.game.buy_troop()
                self.assertEqual(territory.troops[kind], base + 2)
                self.game.buy_troop()
                self.assertEqual(territory.troops[kind], base + 2)
        self.land.troops = troops(infantry=100, materials_ferry=100)
        self.assertEqual(self.land.room_for("infantry", 10), 10)
        self.assertEqual(self.land.room_for("materials ferry", 10), 10)

    def test_depots_and_carriers_share_air_capacity_correctly(self):
        self.ocean.supply_depots = 1
        self.ocean.troops = troops(battleship=1, aircraft_carrier=1, fighter_plane=8, bomber=5)
        self.assertEqual(self.ocean.room_for("bomber", 3), 1)
        self.ocean.troops["bomber"] += 1
        self.assertEqual(self.ocean.room_for("fighter plane", 1), 0)
        self.assertEqual(self.ocean.room_for("bomber", 1), 0)
        self.assertEqual(self.ocean.movable_carriers(), 0)
        self.ocean.troops["fighter plane"] = 6
        self.ocean.troops["bomber"] = 5
        self.assertEqual(self.ocean.movable_carriers(), 1)

    def test_fortification_and_retreat_use_depot_capacity(self):
        game = self.game
        destination = game.territories["Tonga Trench"]
        destination.owner = 0
        self.ocean.troops = troops(battleship=1, submarine=2)
        destination.troops = troops(battleship=1, submarine=2)
        destination.supply_depots = 1
        game.phase, game.selected, game.target = "fortify", self.ocean.name, destination.name
        game.troop_type, game.fortify_count = "submarine", 2
        with patch.object(game, "next_player"):
            game.fortify()
        self.assertEqual(destination.troops["submarine"], 3)
        self.assertEqual(self.ocean.troops["submarine"], 1)
        defender = game.territories["South Sandwich Trench"]
        defender.troops = troops(submarine=1)
        game.player = 1
        game.pending_battle = {"source": destination.name, "defender": defender.name}
        self.ocean.owner = 1
        self.ocean.troops = troops(battleship=1, submarine=2)
        self.ocean.supply_depots = 1
        self.assertTrue(game.start_retreat(defender, 1, "submarine"))
        self.assertIn(self.ocean.name, game.pending_retreat["destinations"])

    def test_capture_transfers_depot_and_enables_extra_capacity(self):
        game = self.game
        source, target = self.land, game.territories["Kamchatka"]
        source.troops = troops(tank=8)
        source.supply_depots = 2
        target.troops = troops(tank=1)
        target.supply_depots = 1
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(target.owner, 0)
        self.assertEqual(target.supply_depots, 1)
        self.assertEqual(source.supply_depots, 2)
        self.assertEqual(target.room_for("tank", 10), 2)

    def test_capture_keeps_carriers_if_needed_for_aircraft_left_behind(self):
        game = self.game
        destination = game.territories["Tonga Trench"]
        self.ocean.supply_depots = 4
        self.ocean.troops = troops(battleship=1, fighter_plane=18, bomber=17, aircraft_carrier=7)
        destination.troops = troops(battleship=1)
        game.phase, game.selected, game.target = "attack", self.ocean.name, destination.name
        with patch.object(main.random, "randint", side_effect=[6] * 7 + [1] * 4):
            game.roll_attack()
        self.assertEqual(destination.owner, 0)
        for territory in (self.ocean, destination):
            extra = sum(max(0, territory.troops[k] - main.TROOP_LIMITS[k] - territory.supply_depots)
                        for k in main.AIR_TYPES)
            self.assertLessEqual(extra, territory.troops["aircraft carrier"] * main.AIR_CAPACITY_PER_CARRIER)
        self.assertGreater(self.ocean.troops["aircraft carrier"], 0)


class TerritoryLimitTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.land = self.game.territories["Japan"]
        self.ocean = self.game.territories["Mariana Trench"]
        self.land.owner = self.ocean.owner = 0

    def test_purchase_limits_and_unlimited_infantry(self):
        game = self.game
        for kind, limit in main.TROOP_LIMITS.items():
            with self.subTest(kind=kind):
                territory = self.ocean if kind in ("battleship", "submarine", "aircraft carrier") else self.land
                territory.troops = troops()
                territory.troops[kind] = limit - 1
                game.phase, game.troop_type, territory.materials = "reinforce", kind, 100
                game.select(territory.name)
                game.buy_troop()
                self.assertEqual(territory.troops[kind], limit)
                balance = territory.materials
                game.buy_troop()
                self.assertEqual(territory.troops[kind], limit)
                self.assertEqual(territory.materials, balance)
                self.assertIn("maximum", game.logs[-1])
        self.land.troops = troops(infantry=30)
        game.phase, game.troop_type = "reinforce", "infantry"
        self.land.material_stock = {"wood": 0, "stone": 0, "grain": 2}
        game.select(self.land.name)
        game.buy_troop()
        self.assertEqual(self.land.troops["infantry"], 31)

    def test_setup_respects_tank_and_ship_limits_without_spending_pool(self):
        game = self.game
        game.phase = "setup"
        for territory, kind in ((self.land, "tank"), (self.ocean, "battleship")):
            with self.subTest(kind=kind):
                territory.troops = troops()
                territory.troops[kind] = main.TROOP_LIMITS[kind]
                pool, start_pool = game.pool, game.start_pools[game.player]
                game.select(territory.name)
                self.assertEqual(territory.troops[kind], main.TROOP_LIMITS[kind])
                self.assertEqual((game.pool, game.start_pools[game.player]), (pool, start_pool))

    def test_fortification_moves_only_available_capacity(self):
        game = self.game
        for kind, limit in main.TROOP_LIMITS.items():
            with self.subTest(kind=kind):
                source = self.ocean if kind in ("battleship", "submarine", "aircraft carrier") else self.land
                destination = game.territories["Tonga Trench" if source.is_ocean else "Kamchatka"]
                destination.owner = 0
                source.troops = troops()
                destination.troops = troops()
                source.troops[kind] = 3
                destination.troops[kind] = limit - 1
                if kind in main.SUPPORT_TYPES:
                    source.troops[kind] = min(3, limit)
                    source.troops["battleship"] = 1
                    destination.troops["battleship"] = 1
                game.phase, game.selected, game.target = "fortify", source.name, destination.name
                game.troop_type, game.fortify_count = kind, 2
                with patch.object(game, "next_player"):
                    game.fortify()
                self.assertEqual(destination.troops[kind], limit)
                self.assertEqual(source.troops[kind], 1 if kind == "submarine" else 2)

    def test_fortification_cannot_move_into_full_territory(self):
        destination = self.game.territories["Kamchatka"]
        destination.owner = 0
        self.land.troops = troops(tank=3)
        destination.troops = troops(tank=8)
        self.game.phase, self.game.selected, self.game.target = "fortify", self.land.name, destination.name
        self.game.troop_type, self.game.fortify_count = "tank", 2
        self.game.fortify()
        self.assertEqual((self.land.troops["tank"], destination.troops["tank"]), (3, 8))
        self.assertEqual(self.game.phase, "fortify")
        self.assertIn("capacity", self.game.logs[-1])

    def test_capture_keeps_all_troop_counts_within_limits(self):
        source, target = self.land, self.game.territories["Kamchatka"]
        source.troops = troops(tank=8, fighter_plane=5, infantry=10, bomber=4)
        target.troops = troops(tank=1)
        self.game.phase, self.game.selected, self.game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(target.owner, 0)
        for kind, limit in main.TROOP_LIMITS.items():
            self.assertLessEqual(target.troops[kind], limit)
            self.assertLessEqual(source.troops[kind], limit)
        self.assertEqual(target.troops["infantry"], 9)

    def test_bombers_split_retreat_and_excess_is_lost(self):
        game = self.game
        source, defender = self.land, game.territories["Kamchatka"]
        first, second = game.territories["Brazil"], game.territories["Peru"]
        source.troops = troops(fighter_plane=2)
        defender.troops = troops(bomber=4)
        defender.hospitals = 1
        for territory in game.territories.values():
            if territory.owner == 1 and territory != defender:
                territory.troops["bomber"] = 4
        first.troops["bomber"], second.troops["bomber"] = 3, 3
        game.phase, game.selected, game.target = "attack", source.name, defender.name
        game.roll_attack()
        self.assertEqual(set(game.pending_retreat["destinations"]), {first.name, second.name})
        game.select(first.name)
        self.assertEqual(game.pending_retreat["count"], 3)
        game.select(second.name)
        self.assertEqual(first.troops["bomber"], 4)
        self.assertEqual(second.troops["bomber"], 4)
        self.assertEqual(defender.owner, 0)
        self.assertTrue(any("could not retreat" in line for line in game.logs))

    def test_battleships_split_withdrawal_between_oceans(self):
        game = self.game
        source, target = game.territories["Indonesia"], game.territories["New Guinea"]
        first, second = self.ocean, game.territories["Tonga Trench"]
        source.owner = second.owner = 0
        source.troops, target.troops = troops(tank=2), troops(tank=1)
        first.troops, second.troops = troops(battleship=6), troops(battleship=6)
        game.phase = "attack"
        game.select(source.name)
        game.select(target.name)
        for _ in range(3):
            game.select(first.name)
            game.select(second.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.begin_naval_battle()
        self.assertEqual(game.pending_retreat["count"], 6)
        game.select(first.name)
        self.assertEqual(first.troops["battleship"], 6)
        self.assertEqual(game.pending_retreat["count"], 3)
        self.assertEqual(game.pending_retreat["destinations"], [second.name])
        game.select(second.name)
        self.assertEqual(second.troops["battleship"], 6)
        self.assertEqual(game.phase, "attack")
        self.assertIsNone(game.naval_battle)


class MaterialsFerryTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.source = self.game.territories["Japan"]
        self.target = self.game.territories["Kamchatka"]
        self.destination = self.game.territories["Brazil"]
        self.source.owner = self.destination.owner = 0
        self.source.troops = troops(tank=2, materials_ferry=1)
        self.target.troops = troops(tank=1)

    def test_purchase_and_capacity(self):
        game = self.game
        self.source.material_stock = {"wood": 12, "stone": 0, "grain": 0}
        game.phase, game.troop_type = "reinforce", "materials ferry"
        game.buy_troop()
        self.assertEqual(self.source.troops["materials ferry"], 1)
        game.select(self.source.name)
        for _ in range(4):
            game.buy_troop()
        self.assertEqual(self.source.troops["materials ferry"], 5)
        self.assertEqual(self.source.materials, 0)
        self.assertEqual(main.TROOP_TYPES["materials ferry"], main.TroopType(3, 0, 0))
        ocean = game.territories["Mariana Trench"]
        self.assertTrue(ocean.allows("materials ferry"))
        ocean.troops = troops(fighter_plane=5, bomber=4, materials_ferry=10)
        self.assertEqual(ocean.room_for("fighter plane", 1), 0)

    def test_relocation_can_move_one_ferry_once_to_any_friendly_territory(self):
        game = self.game
        self.source.troops["materials ferry"] = 2
        self.source.materials = 26
        game.phase = "ferry_relocate"
        game.select(self.source.name)
        game.select(self.destination.name)
        game.relocate_ferry()
        game.adjust_ferry_cargo(10)
        game.adjust_ferry_cargo(10)
        game.adjust_ferry_cargo(-1)
        game.confirm_ferry_cargo()
        self.assertEqual((self.source.materials, self.destination.materials), (7, 19))
        self.assertEqual(self.destination.ferries_moved, 1)
        game.select(self.destination.name)
        self.assertIsNone(game.selected)
        game.select(self.source.name)
        game.select(self.destination.name)
        game.relocate_ferry()
        game.adjust_ferry_cargo("all")
        game.confirm_ferry_cargo()
        self.assertEqual(self.destination.materials, 26)
        self.assertEqual(self.destination.ferries_moved, 2)
        game.select(self.destination.name)
        self.assertIsNone(game.selected)
        game.begin_turn()
        self.assertEqual(self.destination.ferries_moved, 0)

    def test_defender_ferries_destroyed_only_after_capture_and_materials_returned(self):
        game = self.game
        self.source.troops = troops(tank=3)
        self.target.troops = troops(tank=2, materials_ferry=3)
        self.target.materials = 14
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3 + [1] * 3 + [6] * 3):
            game.roll_attack()
        self.assertEqual(self.target.troops, troops(tank=1, materials_ferry=3))
        self.assertEqual(self.target.materials, 14)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.phase, "attack")
        self.assertEqual(self.target.troops["materials ferry"], 0)
        self.assertEqual(game.territories["Yakutsk"].materials, 14)

    def test_attack_moves_ferries_and_chosen_cargo_without_using_relocation(self):
        game = self.game
        self.source.troops = troops(tank=2, materials_ferry=2)
        self.source.materials = 30
        self.target.troops = troops(tank=1, materials_ferry=2)
        self.target.materials = 8
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.phase, "ferry_cargo")
        self.assertEqual(self.target.troops, troops(tank=1, materials_ferry=2))
        game.adjust_ferry_cargo(10)
        game.adjust_ferry_cargo(1)
        game.confirm_ferry_cargo()
        self.assertEqual((self.source.materials, self.target.materials), (19, 11))
        self.assertEqual(game.phase, "attack")
        self.assertEqual(game.territories["Yakutsk"].materials, 8)
        self.assertEqual(self.target.ferries_moved, 0)
        game.phase = "ferry_relocate"
        game.select(self.target.name)
        game.select(self.destination.name)
        game.relocate_ferry()
        game.adjust_ferry_cargo("all")
        game.confirm_ferry_cargo()
        self.assertEqual(self.destination.materials, 11)

    def test_ferries_do_not_count_as_attackers_or_garrison(self):
        game = self.game
        self.source.troops = troops(tank=1, materials_ferry=2)
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        game.roll_attack()
        self.assertEqual(self.target.owner, 1)
        self.assertIn("No eligible troops", game.logs[-1])
        self.destination.troops = troops(tank=1)
        game.phase, game.troop_type = "fortify", "tank"
        game.target = self.destination.name
        self.destination = game.territories["Mongolia"]
        self.destination.owner = 0
        game.target = self.destination.name
        game.fortify()
        self.assertEqual(self.source.troops["tank"], 1)

    def test_defender_retreat_precedes_ferry_destruction(self):
        game = self.game
        self.source.troops = troops(fighter_plane=2, materials_ferry=1)
        self.target.troops = troops(bomber=1, materials_ferry=1)
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        game.roll_attack()
        self.assertEqual(game.pending_retreat["kind"], "bomber")
        self.assertEqual(self.target.troops["materials ferry"], 1)
        game.select("Yakutsk")
        self.assertEqual(game.phase, "ferry_cargo")
        self.assertEqual(self.target.troops["materials ferry"], 1)
        game.confirm_ferry_cargo()
        self.assertEqual(game.phase, "attack")

    def test_naval_capture_withdraws_before_cargo_and_defender_redistribution(self):
        game = self.game
        source, target = game.territories["Indonesia"], game.territories["New Guinea"]
        ocean = game.territories["Mariana Trench"]
        source.owner = ocean.owner = 0
        source.troops = troops(tank=2, materials_ferry=1)
        source.materials = 12
        target.troops = troops(tank=1, materials_ferry=1)
        target.materials = 4
        ocean.troops = troops(battleship=2)
        game.phase = "attack"
        game.select(source.name)
        game.select(target.name)
        game.select(ocean.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.begin_naval_battle()
        self.assertEqual(game.phase, "retreat")
        game.select(ocean.name)
        self.assertEqual(game.phase, "ferry_cargo")
        game.adjust_ferry_cargo("all")
        game.confirm_ferry_cargo()
        self.assertEqual(target.materials, 12)
        self.assertEqual(game.phase, "attack")
        destination = game.closest_owned_territory(1, target.name)
        self.assertIsNotNone(destination)
        self.assertEqual(destination.materials, 4)

    def test_final_capture_allows_cargo_before_victory(self):
        game = self.game
        for territory in game.territories.values():
            territory.owner = 0
        self.target.owner = 1
        self.source.materials = 9
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.phase, "ferry_cargo")
        game.adjust_ferry_cargo("all")
        game.confirm_ferry_cargo()
        self.assertEqual(self.target.materials, 9)
        self.assertEqual(game.phase, "game_over")


class AircraftCarrierTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.source = self.game.territories["Mariana Trench"]
        self.target = self.game.territories["Tonga Trench"]
        self.source.owner = 0
        self.source.troops = troops(battleship=2)
        self.target.troops = troops(battleship=1)

    def test_carrier_specs_terrain_and_shared_capacity(self):
        game, ocean = self.game, self.source
        self.assertEqual(main.TROOP_TYPES["aircraft carrier"], main.TroopType(18, 0, 0))
        land = game.territories["Japan"]
        land.owner = 0
        game.phase, game.troop_type = "reinforce", "aircraft carrier"
        ocean.material_stock = {"wood": 100, "stone": 0, "grain": 0}
        land.material_stock = {"wood": 100, "stone": 0, "grain": 0}
        game.select(land.name)
        game.buy_troop()
        self.assertEqual(land.materials, 100)
        game.select(ocean.name)
        game.buy_troop()
        self.assertEqual(ocean.materials, 82)
        ocean.troops["fighter plane"] = 7
        ocean.troops["bomber"] = 5
        self.assertEqual(ocean.room_for("fighter plane", 5), 0)
        self.assertEqual(ocean.room_for("bomber", 5), 0)
        game.buy_troop()
        self.assertEqual(ocean.room_for("fighter plane", 5), 3)
        self.assertEqual(ocean.room_for("bomber", 5), 3)
        game.troop_type = "fighter plane"
        game.buy_troop()
        game.buy_troop()
        game.troop_type = "bomber"
        game.buy_troop()
        self.assertEqual(ocean.room_for("fighter plane", 1), 1)
        self.assertEqual(ocean.room_for("bomber", 1), 1)

    def test_carriers_cannot_hold_or_attack_alone(self):
        game = self.game
        self.source.troops = troops(battleship=1, aircraft_carrier=2)
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        game.roll_attack()
        self.assertEqual(self.target.owner, 1)
        self.assertIn("No eligible troops", game.logs[-1])
        self.source.troops = troops(battleship=1, submarine=1, aircraft_carrier=1)
        self.target.owner = 0
        game.phase, game.troop_type = "fortify", "battleship"
        game.fortify()
        self.assertEqual(self.source.troops["battleship"], 1)

    def test_fortify_carrier_preserves_air_capacity(self):
        game = self.game
        self.target.owner = 0
        self.source.troops = troops(battleship=1, fighter_plane=7, bomber=5, aircraft_carrier=2)
        self.target.troops = troops(battleship=1)
        game.phase, game.selected, game.target = "fortify", self.source.name, self.target.name
        game.troop_type, game.fortify_count = "aircraft carrier", 2
        with patch.object(game, "next_player"):
            game.fortify()
        self.assertEqual(self.source.troops["aircraft carrier"], 1)
        self.assertEqual(self.target.troops["aircraft carrier"], 1)
        game.phase, game.selected, game.target = "fortify", self.source.name, self.target.name
        game.fortify()
        self.assertEqual(self.source.troops["aircraft carrier"], 1)
        self.assertIn("capacity", game.logs[-1])

    def test_fortify_aircraft_uses_shared_carrier_spaces(self):
        game = self.game
        self.target.owner = 0
        self.source.troops = troops(battleship=1, bomber=2)
        self.target.troops = troops(battleship=1, fighter_plane=7, bomber=4, aircraft_carrier=1)
        game.phase, game.selected, game.target = "fortify", self.source.name, self.target.name
        game.troop_type, game.fortify_count = "bomber", 2
        with patch.object(game, "next_player"):
            game.fortify()
        self.assertEqual(self.target.troops["bomber"], 5)
        self.assertEqual(self.source.troops["bomber"], 1)
        self.assertEqual(self.target.room_for("fighter plane", 1), 0)

    def test_carriers_capture_ocean_with_fighters_and_do_not_duel(self):
        self.source.troops = troops(battleship=1, fighter_plane=8, aircraft_carrier=1)
        self.target.troops = troops(battleship=1)
        self.game.phase, self.game.selected, self.game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[6] * 5 + [1] * 4):
            self.game.roll_attack()
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(fighter_plane=8, aircraft_carrier=1))
        self.assertEqual(self.source.troops, troops(battleship=1))
        self.assertEqual(len(self.game.last_roll), 1)
        self.assertEqual(self.game.last_roll[0][0], "fighter plane")

    def test_land_capture_leaves_excess_aircraft_and_carrier_at_source(self):
        target = self.game.territories["Japan"]
        self.source.troops = troops(battleship=1, fighter_plane=8, aircraft_carrier=1)
        target.troops = troops(tank=1)
        self.game.phase, self.game.selected, self.game.target = "attack", self.source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 5 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(target.owner, 0)
        self.assertEqual(target.troops, troops(fighter_plane=5))
        self.assertEqual(self.source.troops, troops(battleship=1, fighter_plane=3, aircraft_carrier=1))

    def test_defending_carriers_retreat_or_are_lost_after_submarines(self):
        game = self.game
        game.territories["Hawaii"].owner = 0
        destination = game.territories["South Sandwich Trench"]
        destination.troops = troops(battleship=1, aircraft_carrier=2)
        self.target.troops = troops(battleship=1, submarine=1, aircraft_carrier=2)
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[6] * 2 + [1] * 5):
            game.roll_attack()
        self.assertEqual(game.pending_retreat["kind"], "submarine")
        game.select(destination.name)
        self.assertEqual(game.pending_retreat["kind"], "aircraft carrier")
        game.select(destination.name)
        self.assertEqual(destination.troops["aircraft carrier"], 3)
        self.assertEqual(self.target.owner, 0)
        self.assertTrue(any("could not retreat" in line for line in game.logs))

    def test_carrier_does_not_force_retreat_when_attacking_troops_die(self):
        self.source.troops = troops(battleship=2, aircraft_carrier=1)
        self.target.troops = troops(battleship=1, aircraft_carrier=1)
        self.game.phase, self.game.selected, self.game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[1] * 2 + [6] * 4):
            self.game.roll_attack()
        self.assertEqual(self.target.owner, 1)
        self.assertEqual(self.target.troops["aircraft carrier"], 1)
        self.assertEqual(self.source.troops["aircraft carrier"], 1)
        self.assertEqual(self.game.phase, "attack")

    def test_bomber_retreat_uses_carrier_capacity(self):
        game = self.game
        destination = game.territories["Hawaii"]
        destination.troops = troops(battleship=1, fighter_plane=7, bomber=4, aircraft_carrier=1)
        self.target.troops = troops(bomber=2)
        game.phase, game.selected, game.target = "attack", self.source.name, self.target.name
        game.roll_attack()
        self.assertEqual(game.pending_retreat["kind"], "bomber")
        self.assertIn(destination.name, game.pending_retreat["destinations"])
        game.select(destination.name)
        self.assertEqual(destination.troops["bomber"], 5)
        self.assertEqual(game.pending_retreat["count"], 1)
        self.assertNotIn(destination.name, game.pending_retreat["destinations"])


class TroopTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        self.game.player = 0
        self.land = self.game.territories["Japan"]
        self.ocean = self.game.territories["Mariana Trench"]
        self.land.owner = self.ocean.owner = 0
        self.land.troops = troops(tank=1)
        self.ocean.troops = troops(battleship=1)

    def test_setup_garrisons_use_terrain_type(self):
        game = main.RiskGame(2)
        for territory in game.territories.values():
            self.assertEqual(territory.troops[territory.starting_type()], 1)
            self.assertEqual(territory.armies, 1)
        owned = next(t for t in game.territories.values() if t.is_ocean)
        owned.owner = game.player
        game.select(owned.name)
        self.assertEqual(owned.troops["battleship"], 2)

    def test_hawaii_ocean_terrain_setup_purchase_and_continent(self):
        game = main.RiskGame(2)
        hawaii = game.territories["Hawaii"]
        hawaii.owner = 0
        self.assertTrue(hawaii.is_ocean)
        self.assertEqual(hawaii.continent, "North America")
        self.assertEqual(hawaii.troops, troops(battleship=1))
        self.assertTrue(hawaii.allows("battleship"))
        self.assertTrue(hawaii.allows("submarine"))
        self.assertTrue(hawaii.allows("aircraft carrier"))
        self.assertTrue(hawaii.allows("fighter plane"))
        self.assertFalse(hawaii.allows("infantry"))
        self.assertFalse(hawaii.allows("tank"))
        game.select(hawaii.name)
        self.assertEqual(hawaii.troops["battleship"], 2)
        hawaii.materials = 20
        game.phase, game.selected, game.troop_type = "reinforce", hawaii.name, "infantry"
        game.buy_troop()
        self.assertEqual(hawaii.materials, 20)
        game.troop_type = "submarine"
        hawaii.material_stock["wood"] = 20
        hawaii.material_stock["stone"] = 0
        hawaii.material_stock["grain"] = 0
        game.buy_troop()
        self.assertEqual(hawaii.troops["submarine"], 1)

    def test_hawaii_allows_ocean_attacks_but_not_land_only_attackers(self):
        game = self.game
        source = game.territories["Alaska"]
        hawaii = game.territories["Hawaii"]
        source.owner, hawaii.owner = 0, 1
        source.troops, hawaii.troops = troops(tank=1, infantry=2), troops(battleship=1)
        game.phase = "attack"
        game.select(source.name)
        game.select(hawaii.name)
        self.assertIsNone(game.target)
        source.troops = troops(tank=1, fighter_plane=1)
        game.select(hawaii.name)
        self.assertEqual(game.target, hawaii.name)
        with patch.object(main.random, "randint", side_effect=[6] * 5 + [1] * 4):
            game.roll_attack()
        self.assertEqual(hawaii.owner, 0)
        self.assertEqual(hawaii.troops, troops(fighter_plane=1))

    def test_hawaii_can_support_land_attacks_and_receive_ship_withdrawal(self):
        game = self.game
        hawaii = game.territories["Hawaii"]
        source = game.territories["Alberta"]
        target = game.territories["Western United States"]
        for territory in game.territories.values():
            territory.owner = 1
        source.owner = hawaii.owner = 0
        source.troops = troops(tank=2)
        hawaii.troops = troops(battleship=2)
        target.troops = troops(tank=1)
        game.phase = "attack"
        game.select(source.name)
        game.select(target.name)
        self.assertIn(hawaii.name, game.naval_options())
        game.select(hawaii.name)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.begin_naval_battle()
        self.assertIn(hawaii.name, game.pending_retreat["destinations"])
        game.select(hawaii.name)
        self.assertEqual(hawaii.troops["battleship"], 2)

    def test_purchase_costs_and_terrain(self):
        game = self.game
        game.phase = "reinforce"
        self.land.material_stock = {"wood": 0, "stone": 30, "grain": 18}
        self.ocean.material_stock = {"wood": 27, "stone": 30, "grain": 0}
        game.troop_type = "battleship"
        game.select(self.land.name)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 105)
        game.select(self.ocean.name)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 96)
        self.assertEqual(self.ocean.troops["battleship"], 2)
        game.troop_type = "tank"
        game.buy_troop()
        self.assertEqual(game.material_total(0), 96)
        game.select(self.land.name)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 93)
        game.troop_type = "fighter plane"
        game.select(self.land.name)
        game.buy_troop()
        game.select(self.ocean.name)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 63)
        self.assertEqual(self.land.troops["fighter plane"], 1)
        self.assertEqual(self.ocean.troops["fighter plane"], 1)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 48)
        self.assertEqual(self.ocean.troops["fighter plane"], 2)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 48)
        self.assertIn("Not enough local stone", game.logs[-1])

    def test_duels_use_matching_types_and_dice_totals(self):
        game = self.game
        source = self.land
        target = game.territories["Kamchatka"]
        target.owner = 1
        source.troops = troops(tank=2, fighter_plane=1)
        target.troops = troops(tank=1, fighter_plane=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        # Tank ties and loses; fighter plane wins its separate duel.
        with patch.object(main.random, "randint", side_effect=[2] * 6 + [6] * 5 + [1]):
            game.roll_attack()
        self.assertEqual(source.troops, troops(tank=1, fighter_plane=1))
        self.assertEqual(target.troops, troops(tank=1))
        self.assertEqual([(r[0], r[2], r[4]) for r in game.last_roll],
                         [("tank", "tank", False), ("fighter plane", "fighter plane", True)])

    def test_capture_moves_eligible_survivors_and_leaves_garrison(self):
        game = self.game
        source, target = self.land, self.ocean
        target.owner = 1
        source.troops = troops(tank=2, fighter_plane=2)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 5 + [1] * 4):
            game.roll_attack()
        self.assertEqual(target.owner, 0)
        self.assertEqual(source.troops, troops(tank=2))
        self.assertEqual(target.troops, troops(fighter_plane=2))
        self.assertEqual(len(game.last_roll[0][1]), 5)
        self.assertEqual(len(game.last_roll[0][3]), 4)

    def test_capture_reserves_one_eligible_troop(self):
        game = self.game
        source, target = self.land, game.territories["Kamchatka"]
        source.troops = troops(tank=3)
        target.owner = 1
        target.troops = troops(tank=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(source.troops["tank"], 1)
        self.assertEqual(target.troops["tank"], 2)

    def test_manual_invasion_allows_choosing_how_many_to_move(self):
        game = self.game
        game.manual_invasion_after_capture = True
        source, target = self.land, game.territories["Kamchatka"]
        source.troops = troops(tank=4)
        target.owner = 1
        target.troops = troops(tank=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.phase, "invade")
        self.assertEqual(game.pending_invasion["max"], 3)
        game.adjust_invasion_count(-2)
        game.confirm_invasion()
        self.assertEqual(game.phase, "attack")
        self.assertEqual(source.troops["tank"], 3)
        self.assertEqual(target.troops["tank"], 1)

    def test_invasion_count_can_be_typed_in_through_game_loop(self):
        game = main.RiskGame(2)
        source, target = game.territories["Japan"], game.territories["Kamchatka"]
        source.owner = 0
        source.troops = troops(tank=20)
        target.supply_depots = 5
        target_tanks = target.troops["tank"]
        game.phase = "invade"
        game.selected, game.target = source.name, target.name
        game.pending_invasion = {
            "source": source.name, "destination": target.name, "reserve": "tank",
            "max": 12, "count": 12,
        }
        buttons = main.make_buttons()
        events = [
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(160, 520))],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=buttons["invasion_count"].center)],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1, unicode="1")],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2, unicode="2")],
            [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=buttons["invade_confirm"].center)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch.object(main, "RiskGame", return_value=game), \
                patch.object(pygame.event, "get", side_effect=events):
            with self.assertRaises(SystemExit):
                main.main()
        self.assertEqual(source.troops["tank"], 8)
        self.assertEqual(target.troops["tank"], target_tanks + 12)

    def test_cannot_attack_across_terrain_without_eligible_troops(self):
        game = self.game
        self.land.troops["tank"] = 3
        self.ocean.owner = 1
        game.phase, game.selected, game.target = "attack", self.land.name, self.ocean.name
        game.roll_attack()
        self.assertEqual(self.land.armies, 3)
        self.assertEqual(self.ocean.armies, 1)
        self.assertIn("No eligible troops", game.logs[-1])
        game.selected, game.target = self.land.name, None
        game.select(self.ocean.name)
        self.assertIsNone(game.target)

    def test_new_connections_allow_attacks_in_both_directions(self):
        pairs = (("Tonga Trench", "Wilkes Land"), ("Tonga Trench", "Peru"),
                 ("Hawaii", "Western United States"))
        for first, second in pairs:
            for source_name, target_name in ((first, second), (second, first)):
                with self.subTest(source=source_name, target=target_name):
                    game = main.RiskGame(2)
                    for territory in game.territories.values():
                        territory.owner = 1
                    source, target = game.territories[source_name], game.territories[target_name]
                    source.owner = 0
                    source.troops = troops(fighter_plane=2)
                    target.troops = troops(fighter_plane=1)
                    game.phase = "attack"
                    game.select(source_name)
                    game.select(target_name)
                    self.assertEqual(game.target, target_name)
                    with patch.object(main.random, "randint", side_effect=[6] * 5 + [1]):
                        game.roll_attack()
                    self.assertEqual(target.owner, 0)
                    self.assertEqual(target.troops, troops(fighter_plane=1))

    def test_battleship_against_fighter_plane_uses_correct_dice(self):
        game = self.game
        source = self.ocean
        target = game.territories["Tonga Trench"]
        source.troops = troops(battleship=2)
        target.owner = 1
        target.troops = troops(fighter_plane=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        with patch.object(main.random, "randint", side_effect=[2, 2, 4]):
            game.roll_attack()
        self.assertEqual(source.troops["battleship"], 1)
        self.assertEqual(target.troops["fighter plane"], 1)
        self.assertEqual(game.last_roll[0], ("battleship", [2, 2], "fighter plane", [4], False))

    def test_fortify_moves_chosen_type_and_respects_terrain(self):
        game = self.game
        source, target = self.land, self.ocean
        source.troops = troops(tank=2, fighter_plane=2)
        game.phase, game.selected, game.target = "fortify", source.name, target.name
        game.troop_type = "tank"
        game.fortify()
        self.assertEqual(source.armies, 4)
        self.assertEqual(game.phase, "fortify")
        game.troop_type = "fighter plane"
        game.fortify_count = 2
        game.fortify()
        self.assertEqual(source.troops["fighter plane"], 0)
        self.assertEqual(target.troops["fighter plane"], 2)
        self.assertEqual(game.player, 0)


class BomberTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.source = self.game.territories["Japan"]
        self.target = self.game.territories["Kamchatka"]
        self.source.owner = 0
        self.game.phase, self.game.selected, self.game.target = "attack", self.source.name, self.target.name

    def test_purchase_and_fortify_on_land_and_ocean(self):
        game = self.game
        ocean = game.territories["Mariana Trench"]
        ocean.owner = 0
        game.phase, game.troop_type = "reinforce", "bomber"
        self.source.material_stock = {"wood": 0, "stone": 18, "grain": 0}
        ocean.material_stock = {"wood": 0, "stone": 19, "grain": 0}
        game.select(self.source.name)
        game.buy_troop()
        game.select(ocean.name)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 1)
        self.assertEqual(self.source.troops["bomber"], 1)
        self.assertEqual(ocean.troops["bomber"], 1)
        game.buy_troop()
        self.assertEqual(game.material_total(0), 1)
        self.assertIn("Not enough local stone", game.logs[-1])
        game.phase, game.selected, game.target = "fortify", self.source.name, ocean.name
        game.fortify()
        self.assertEqual(self.source.troops["bomber"], 0)
        self.assertEqual(ocean.troops["bomber"], 2)

    def test_bomber_win_removes_infantry_after_duels(self):
        self.source.troops = troops(infantry=1, bomber=1)
        self.target.troops = troops(tank=1, infantry=1)
        with patch.object(main.random, "randint", side_effect=[6] * 7 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(self.game.last_roll, [("bomber", [6] * 7, "tank", [1] * 3, True)])
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(bomber=1))
        self.assertIn("Bombers eliminated 1 infantry after the duels.", self.game.logs)

    def test_bombing_occurs_after_paired_infantry_fight(self):
        self.source.troops = troops(infantry=2, bomber=1)
        self.target.troops = troops(tank=2, infantry=1)
        with patch.object(main.random, "randint", side_effect=[6] * 7 + [1] * 3 + [1] + [6] * 3):
            self.game.roll_attack()
        self.assertEqual([(r[0], r[2]) for r in self.game.last_roll],
                         [("bomber", "tank"), ("infantry", "tank")])
        self.assertEqual(self.source.troops, troops(infantry=1, bomber=1))
        self.assertEqual(self.target.troops, troops(tank=1))
        self.assertEqual(self.target.owner, 1)

    def test_bombing_only_for_wins_against_tanks_and_capped_by_infantry(self):
        self.source.troops = troops(infantry=1, bomber=2)
        self.target.troops = troops(tank=2, infantry=1)
        with patch.object(main.random, "randint", side_effect=([6] * 7 + [1] * 3) * 2):
            self.game.roll_attack()
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(bomber=2))
        self.assertIn("Bombers eliminated 1 infantry after the duels.", self.game.logs)

        self.source.troops = troops(infantry=1, bomber=1)
        self.target.owner = 1
        self.target.troops = troops(tank=1, infantry=1)
        self.game.phase, self.game.selected, self.game.target = "attack", self.source.name, self.target.name
        with patch.object(main.random, "randint", side_effect=[1] * 7 + [6] * 3):
            self.game.roll_attack()
        self.assertEqual(self.target.troops, troops(tank=1, infantry=1))

    def test_bomber_target_order(self):
        game = self.game
        self.source.troops = troops(infantry=1, bomber=3)
        self.target.troops = troops(tank=1, battleship=1, fighter_plane=1)
        with patch.object(main.random, "randint", return_value=6):
            game.roll_attack()
        self.assertEqual([r[2] for r in game.last_roll], ["fighter plane", "tank", "battleship"])

    def test_bombers_retreat_only_to_adjacent_friendly_territories(self):
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(bomber=2)
        with patch.object(main.random, "randint") as roll:
            self.game.roll_attack()
        roll.assert_not_called()
        self.assertEqual(self.game.phase, "retreat")
        self.assertEqual(self.game.pending_retreat["kind"], "bomber")
        self.assertNotIn("Brazil", self.game.pending_retreat["destinations"])
        self.assertTrue(set(self.game.pending_retreat["destinations"]) <= set(self.target.neighbors))
        destination = self.game.territories["Yakutsk"]
        self.game.select(destination.name)
        self.assertEqual(destination.troops["bomber"], 2)
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(fighter_plane=1))

    def test_bombers_without_adjacent_retreat_need_hospital_for_distant_escape(self):
        for hospital in (0, 1):
            with self.subTest(hospital=hospital):
                self.setUp()
                self.source.troops = troops(fighter_plane=2)
                self.target.troops = troops(bomber=2)
                self.target.hospitals = hospital
                for name in self.target.neighbors:
                    self.game.territories[name].owner = 0
                self.game.roll_attack()
                if hospital:
                    self.assertIn("Brazil", self.game.pending_retreat["destinations"])
                    self.game.select("Brazil")
                    self.assertEqual(self.game.territories["Brazil"].troops["bomber"], 2)
                else:
                    self.assertIsNone(self.game.pending_retreat)
                    self.assertTrue(any("could not retreat" in line for line in self.game.logs))
                self.assertEqual(self.target.owner, 0)
                self.assertEqual(self.target.troops, troops(fighter_plane=1))

    def test_bomber_hospital_prefers_adjacent_space(self):
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(bomber=2)
        self.target.hospitals = 1
        self.game.roll_attack()
        self.assertEqual(set(self.game.pending_retreat["destinations"]), {"Alaska", "Yakutsk"})

    def test_bomber_hospital_cannot_save_bombers_without_friendly_space(self):
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(bomber=2)
        self.target.hospitals = 1
        for territory in self.game.territories.values():
            if territory.owner == 1 and territory != self.target:
                territory.troops["bomber"] = main.TROOP_LIMITS["bomber"]
        self.game.roll_attack()
        self.assertIsNone(self.game.pending_retreat)
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops["bomber"], 0)
        self.assertTrue(any("could not retreat" in line for line in self.game.logs))

    def test_trapped_bombers_are_lost_and_attackers_capture(self):
        for territory in self.game.territories.values():
            territory.owner = 0
        self.target.owner = 1
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(bomber=1)
        self.game.roll_attack()
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(fighter_plane=1))

    def test_bombers_with_no_friendly_room_are_destroyed(self):
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(bomber=2)
        for territory in self.game.territories.values():
            if territory.owner == 1 and territory != self.target:
                territory.troops["bomber"] = main.TROOP_LIMITS["bomber"]
        self.game.roll_attack()
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(fighter_plane=1))
        self.assertTrue(any("could not retreat and were lost" in line for line in self.game.logs))

    def test_bombers_hold_when_all_attackers_die(self):
        self.source.troops = troops(tank=2)
        self.target.troops = troops(tank=1, bomber=1)
        with patch.object(main.random, "randint", side_effect=[1] * 3 + [6] * 3):
            self.game.roll_attack()
        self.assertEqual(self.game.phase, "attack")
        self.assertEqual(self.target.owner, 1)
        self.assertEqual(self.target.troops, troops(tank=1, bomber=1))

    def test_bombers_stay_when_other_defenders_survive_round(self):
        self.source.troops = troops(bomber=2)
        self.target.troops = troops(tank=2, bomber=1)
        with patch.object(main.random, "randint", side_effect=[6] * 7 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(self.game.phase, "attack")
        self.assertEqual(self.target.troops, troops(tank=1, bomber=1))
        self.assertEqual(self.target.owner, 1)

    def test_bomber_retreat_precedes_unmatched_infantry_retreat(self):
        self.source.troops = troops(infantry=2)
        self.target.troops = troops(bomber=1)
        self.game.roll_attack()
        self.assertEqual(self.game.pending_retreat["kind"], "bomber")
        self.game.select("Yakutsk")
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(infantry=1))


class SubmarineTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.game.territories["Hawaii"].owner = 0
        self.source = self.game.territories["Mariana Trench"]
        self.target = self.game.territories["Tonga Trench"]
        self.retreat = self.game.territories["South Sandwich Trench"]
        self.source.owner = 0
        self.source.troops = troops(battleship=2, submarine=2)
        self.target.troops = troops(battleship=1, submarine=2)
        self.retreat.troops = troops(battleship=1)
        self.game.phase, self.game.selected, self.game.target = "attack", self.source.name, self.target.name

    def test_purchase_terrain_and_two_unit_limit(self):
        game = self.game
        land = game.territories["Japan"]
        land.owner = 0
        self.source.troops = troops(battleship=1)
        game.phase, game.troop_type = "reinforce", "submarine"
        self.source.material_stock = {"wood": 46, "stone": 0, "grain": 0}
        land.material_stock = {"wood": 46, "stone": 0, "grain": 0}
        game.select(land.name)
        game.buy_troop()
        self.assertEqual(land.materials, 46)
        game.select(self.source.name)
        for _ in range(3):
            game.buy_troop()
        self.assertEqual(self.source.troops["submarine"], 2)
        self.assertEqual(self.source.materials, 16)
        self.assertIn("maximum", game.logs[-1])

    def test_both_sides_stack_dice_against_battleships(self):
        game = self.game
        with patch.object(main.random, "randint", side_effect=[6] * 4 + [1] * 6):
            game.roll_attack()
        self.assertEqual(game.last_roll[0], ("battleship", [6] * 4, "battleship", [1] * 6, True))
        self.assertEqual(game.phase, "retreat")
        self.assertEqual(game.pending_retreat["kind"], "submarine")
        game.select(self.retreat.name)
        self.assertEqual(game.phase, "retreat")
        game.select(self.retreat.name)
        self.assertEqual(self.retreat.troops["submarine"], 2)
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(battleship=1, submarine=2))
        self.assertEqual(self.source.troops, troops(battleship=1))

    def test_attacker_bonus_for_every_battleship_duel(self):
        self.source.troops = troops(battleship=3, submarine=1)
        self.target.troops = troops(battleship=2)
        with patch.object(main.random, "randint", return_value=6):
            self.game.roll_attack()
        self.assertEqual(len(self.game.last_roll), 2)
        self.assertTrue(all(len(r[1]) == 3 and len(r[3]) == 4 for r in self.game.last_roll))

    def test_bonus_not_applied_against_fighter_plane(self):
        self.source.troops = troops(battleship=2, submarine=2)
        self.target.troops = troops(fighter_plane=1, submarine=2)
        with patch.object(main.random, "randint", side_effect=[2, 2, 1, 1, 1]):
            self.game.roll_attack()
        self.assertEqual(self.game.last_roll[0], ("battleship", [2, 2], "fighter plane", [1, 1, 1], True))

    def test_submarines_do_not_defend_against_non_battleships(self):
        self.source.troops = troops(fighter_plane=2, submarine=2)
        self.target.troops = troops(fighter_plane=1, submarine=2)
        with patch.object(main.random, "randint", side_effect=[6] * 5 + [1]):
            self.game.roll_attack()
        self.assertEqual(self.game.last_roll[0], ("fighter plane", [6] * 5, "fighter plane", [1], True))

    def test_submarines_cannot_attack_without_non_submarine_participant(self):
        self.source.troops = troops(battleship=1, submarine=2)
        self.game.target = None
        self.game.select(self.target.name)
        self.assertIsNone(self.game.target)
        self.game.target = self.target.name
        self.game.roll_attack()
        self.assertEqual(self.target.owner, 1)

    def test_submarines_do_not_capture_or_force_retreat_when_attacker_dies(self):
        self.source.troops = troops(battleship=2, submarine=1)
        self.target.troops = troops(battleship=1, submarine=1)
        with patch.object(main.random, "randint", side_effect=[1] * 3 + [6] * 5):
            self.game.roll_attack()
        self.assertEqual(self.game.phase, "attack")
        self.assertEqual(self.target.owner, 1)
        self.assertEqual(self.source.troops, troops(battleship=1, submarine=1))
        self.assertEqual(self.target.troops, troops(battleship=1, submarine=1))

    def test_cannot_fortify_last_non_submarine(self):
        game = self.game
        self.source.troops = troops(battleship=1, submarine=1)
        self.target.owner = 0
        game.phase, game.troop_type = "fortify", "battleship"
        game.fortify()
        self.assertEqual(self.source.troops, troops(battleship=1, submarine=1))
        self.assertEqual(game.phase, "fortify")

    def test_fortify_caps_submarines(self):
        game = self.game
        self.target.owner = 0
        self.target.troops = troops(battleship=1, submarine=1)
        game.phase, game.troop_type, game.fortify_count = "fortify", "submarine", 2
        game.fortify()
        self.assertEqual(self.target.troops["submarine"], 2)
        self.assertEqual(self.source.troops["submarine"], 1)
        self.assertEqual(game.player, 0)

    def test_submarines_retreat_one_at_a_time_and_excess_dies(self):
        self.retreat.troops = troops(battleship=1, submarine=1)
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(submarine=2)
        with patch.object(main.random, "randint") as roll:
            self.game.roll_attack()
        roll.assert_not_called()
        self.assertEqual(self.game.pending_retreat["destinations"], [self.retreat.name])
        self.game.select(self.retreat.name)
        self.assertEqual(self.retreat.troops["submarine"], 2)
        self.assertEqual(self.target.owner, 0)
        self.assertEqual(self.target.troops, troops(fighter_plane=1))
        self.assertTrue(any("could not retreat" in line for line in self.game.logs))

    def test_submarines_can_retreat_to_different_territories(self):
        game = self.game
        source = game.territories["Japan"]
        target = self.source
        first = self.target
        second = self.retreat
        source.owner = 0
        target.owner = first.owner = second.owner = 1
        source.troops = troops(fighter_plane=2)
        target.troops = troops(submarine=2)
        first.troops = troops(battleship=1, submarine=1)
        second.troops = troops(battleship=1, submarine=1)
        game.phase, game.selected, game.target = "attack", source.name, target.name
        game.roll_attack()
        self.assertEqual(set(game.pending_retreat["destinations"]), {first.name, second.name})
        game.select(first.name)
        self.assertEqual(game.pending_retreat["destinations"], [second.name])
        game.select(second.name)
        self.assertEqual(first.troops["submarine"], 2)
        self.assertEqual(second.troops["submarine"], 2)
        self.assertEqual(target.owner, 0)

    def test_submarine_and_bomber_retreats_resolve_in_order(self):
        self.source.troops = troops(fighter_plane=2)
        self.target.troops = troops(bomber=1, submarine=1)
        self.game.roll_attack()
        self.assertEqual(self.game.pending_retreat["kind"], "bomber")
        self.game.select("New Guinea")
        self.assertEqual(self.game.pending_retreat["kind"], "submarine")
        self.game.select(self.retreat.name)
        self.assertEqual(self.retreat.troops["submarine"], 1)
        self.assertEqual(self.target.owner, 0)


class InfantryTests(unittest.TestCase):
    def setUp(self):
        self.game = main.RiskGame(2)
        for territory in self.game.territories.values():
            territory.owner = 1
        self.source = self.game.territories["Japan"]
        self.defender = self.game.territories["Kamchatka"]
        self.source.owner = 0
        self.source.troops = troops(tank=1)
        self.defender.troops = troops(tank=1)
        self.game.phase = "attack"
        self.game.selected = self.source.name
        self.game.target = self.defender.name

    def test_purchase_infantry_for_one_material_on_land_only(self):
        game = self.game
        self.assertEqual(main.TROOP_TYPES["infantry"], main.TroopType(1, 1, 1))
        game.phase = "reinforce"
        game.troop_type = "infantry"
        self.source.material_stock = {"wood": 2, "stone": 0, "grain": 0}
        ocean = game.territories["Mariana Trench"]
        ocean.owner = 0
        game.select(ocean.name)
        game.buy_troop()
        self.assertEqual(self.source.materials, 2)
        game.select(self.source.name)
        game.buy_troop()
        self.assertEqual(self.source.materials, 1)
        self.assertEqual(self.source.troops["infantry"], 1)
        self.assertEqual(self.source.material_stock, {"wood": 1, "stone": 0, "grain": 0})

    def test_infantry_duels_only_tanks(self):
        self.source.troops = troops(infantry=2)
        self.defender.troops = troops(tank=1, fighter_plane=1)
        with patch.object(main.random, "randint", side_effect=[6, 1, 1, 1]):
            self.game.roll_attack()
        self.assertEqual(self.game.last_roll, [("infantry", [6], "tank", [1, 1, 1], True)])
        self.assertEqual(self.source.troops, troops(infantry=2))
        self.assertEqual(self.defender.troops, troops(fighter_plane=1))

    def test_attacking_infantry_reinforcements_are_evenly_split_and_lost_together(self):
        self.source.troops = troops(infantry=6)
        self.defender.troops = troops(tank=2)
        with patch.object(main.random, "randint", return_value=1):
            self.game.roll_attack()
        self.assertEqual(
            self.game.last_roll,
            [("infantry", [1, 1, 1], "tank", [1, 1, 1], False),
             ("infantry", [1, 1], "tank", [1, 1, 1], False)],
        )
        self.assertEqual(self.source.troops, troops(infantry=1))
        self.assertTrue(any("5 attackers" in line for line in self.game.logs))

    def test_infantry_reinforcement_cap_leaves_excess_unmatched(self):
        self.source.troops = troops(infantry=10)
        self.defender.troops = troops(tank=2)
        with patch.object(main.random, "randint", return_value=1):
            self.game.roll_attack()
        self.assertEqual([len(roll[1]) for roll in self.game.last_roll], [3, 3])
        self.assertEqual(self.source.troops, troops(infantry=4))
        self.assertEqual(self.defender.troops, troops(tank=2))

    def test_defending_infantry_reinforcements_add_dice_and_die_together(self):
        self.source.troops = troops(tank=3)
        self.defender.troops = troops(infantry=5)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3 + [1] * 3 + [6] * 2):
            self.game.roll_attack()
        self.assertEqual(
            self.game.last_roll,
            [("tank", [6, 6, 6], "infantry", [1, 1, 1], True),
             ("tank", [1, 1, 1], "infantry", [6, 6], False)],
        )
        self.assertEqual(self.defender.troops, troops(infantry=2))
        self.assertEqual(self.source.troops, troops(tank=2))
        self.assertTrue(any("3 defenders lost" in line for line in self.game.logs))

    def test_hospital_evacuates_entire_losing_infantry_group(self):
        self.source.troops = troops(tank=2)
        self.defender.troops = troops(infantry=3)
        self.defender.hospitals = 1
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(self.game.pending_retreat["count"], 3)
        destination = self.game.territories["Yakutsk"]
        before = destination.troops["infantry"]
        self.game.choose_retreat(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 3)
        self.assertEqual(self.defender.owner, 0)

    def test_defender_retreat_choice_before_capture(self):
        game = self.game
        self.source.troops = troops(fighter_plane=2)
        self.defender.troops = troops(infantry=2)
        game.roll_attack()
        self.assertEqual(game.phase, "retreat")
        self.assertEqual(game.pending_retreat["source"], self.defender.name)
        self.assertEqual(self.defender.owner, 1)
        self.assertIn("Yakutsk", game.pending_retreat["destinations"])
        game.select(self.source.name)
        self.assertEqual(game.phase, "retreat")
        destination = game.territories["Yakutsk"]
        before = destination.troops["infantry"]
        game.select(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 2)
        self.assertEqual(self.defender.owner, 0)
        self.assertEqual(self.defender.troops, troops(fighter_plane=1))
        self.assertEqual(game.phase, "attack")

    def test_trapped_defender_infantry_die_without_dice(self):
        game = self.game
        self.source.troops = troops(fighter_plane=2)
        self.defender.troops = troops(infantry=2)
        for name in self.defender.neighbors:
            game.territories[name].owner = 0
        with patch.object(main.random, "randint") as roll:
            game.roll_attack()
        roll.assert_not_called()
        self.assertEqual(self.defender.owner, 0)
        self.assertEqual(self.defender.troops, troops(fighter_plane=1))

    def test_hospital_saves_trapped_defender_with_choice_of_distant_land(self):
        game = self.game
        self.source.troops = troops(fighter_plane=2)
        self.defender.troops = troops(infantry=2)
        self.defender.hospitals = 1
        for name in self.defender.neighbors:
            game.territories[name].owner = 0
        destination = game.territories["Brazil"]
        other = game.territories["Egypt"]
        ocean = game.territories["Hawaii"]
        ocean.owner = 1
        game.roll_attack()
        self.assertEqual(game.phase, "retreat")
        self.assertIn(destination.name, game.pending_retreat["destinations"])
        self.assertIn(other.name, game.pending_retreat["destinations"])
        self.assertNotIn(ocean.name, game.pending_retreat["destinations"])
        before = destination.troops["infantry"]
        game.select(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 2)
        self.assertEqual((self.defender.owner, self.defender.hospitals), (0, 1))

    def test_hospital_does_not_save_trapped_attacker(self):
        game = self.game
        self.source.troops = troops(infantry=2)
        self.source.hospitals = 1
        self.defender.troops = troops(fighter_plane=1)
        destination = game.territories["Brazil"]
        destination.owner = 0
        before = destination.troops["infantry"]
        game.roll_attack()
        self.assertEqual(game.phase, "attack")
        self.assertEqual(destination.troops["infantry"], before)
        self.assertEqual(self.source.troops, troops(infantry=1))
        self.assertEqual(self.defender.owner, 1)

    def test_hospital_does_not_prevent_bomber_bonus_losses(self):
        game = self.game
        self.source.troops = troops(bomber=2)
        self.defender.troops = troops(tank=1, infantry=2)
        self.defender.hospitals = 1
        for name in self.defender.neighbors:
            game.territories[name].owner = 0
        destination = game.territories["Brazil"]
        before = destination.troops["infantry"]
        with patch.object(main.random, "randint", side_effect=[6] * 7 + [1] * 3):
            game.roll_attack()
        self.assertEqual(game.pending_retreat["count"], 1)
        game.select(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 1)
        self.assertEqual(self.defender.troops, troops(bomber=1))

    def test_hospital_evacuates_defenders_losing_duels_before_capture(self):
        game = self.game
        self.source.troops = troops(tank=3)
        self.defender.troops = troops(infantry=2)
        self.defender.hospitals = 1
        destination = game.territories["Yakutsk"]
        before = destination.troops["infantry"]
        with patch.object(main.random, "randint", side_effect=[6, 6, 6, 1] * 2):
            game.roll_attack()
        self.assertEqual(game.phase, "retreat")
        self.assertEqual(game.pending_retreat["count"], 2)
        self.assertEqual(self.defender.owner, 1)
        self.assertIn(destination.name, game.pending_retreat["destinations"])
        self.assertTrue(any("0 attackers and 0 defenders lost" in line for line in game.logs))
        game.select(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 2)
        self.assertEqual(self.defender.owner, 0)
        self.assertEqual(self.defender.troops, troops(tank=2))

    def test_hospital_evacuates_losing_infantry_while_unmatched_remain(self):
        game = self.game
        self.source.troops = troops(tank=2, fighter_plane=1)
        self.defender.troops = troops(infantry=4)
        self.defender.hospitals = 1
        for name in self.defender.neighbors:
            game.territories[name].owner = 0
        destination = game.territories["Brazil"]
        before = destination.troops["infantry"]
        with patch.object(main.random, "randint", side_effect=[6, 6, 6, 1, 1, 1]):
            game.roll_attack()
        self.assertEqual(game.pending_retreat["count"], 3)
        game.select(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 3)
        self.assertEqual(self.defender.owner, 1)
        self.assertEqual(self.defender.troops, troops(infantry=1))

    def test_hospital_evacuates_losing_infantry_to_distant_land(self):
        game = self.game
        self.source.troops = troops(tank=2)
        self.defender.troops = troops(infantry=1)
        self.defender.hospitals = 1
        for name in self.defender.neighbors:
            game.territories[name].owner = 0
        destination = game.territories["Brazil"]
        before = destination.troops["infantry"]
        with patch.object(main.random, "randint", side_effect=[6, 6, 6, 1]):
            game.roll_attack()
        self.assertIn(destination.name, game.pending_retreat["destinations"])
        game.select(destination.name)
        self.assertEqual(destination.troops["infantry"], before + 1)
        self.assertEqual(self.defender.owner, 0)

    def test_losing_infantry_die_without_hospital_or_available_retreat(self):
        for hospital in (0, 1):
            with self.subTest(hospital=hospital):
                game = main.RiskGame(2)
                for territory in game.territories.values():
                    territory.owner = 0
                source, defender = game.territories["Japan"], game.territories["Kamchatka"]
                source.troops, defender.troops = troops(tank=2), troops(infantry=1)
                defender.owner, defender.hospitals = 1, hospital
                game.phase, game.selected, game.target = "attack", source.name, defender.name
                with patch.object(main.random, "randint", side_effect=[6, 6, 6, 1]):
                    game.roll_attack()
                self.assertEqual((defender.owner, defender.troops["infantry"]), (0, 0))
                self.assertIsNone(game.pending_retreat)

    def test_hospital_does_not_evacuate_attacking_infantry_losing_duel(self):
        game = self.game
        self.source.troops = troops(infantry=2)
        self.source.hospitals = 1
        self.defender.troops = troops(tank=1)
        destination = game.territories["Brazil"]
        destination.owner = 0
        before = destination.troops["infantry"]
        with patch.object(main.random, "randint", side_effect=[1, 6, 6, 6]):
            game.roll_attack()
        self.assertEqual(self.source.troops, troops(infantry=1))
        self.assertEqual(destination.troops["infantry"], before)
        self.assertIsNone(game.pending_retreat)

    def test_hospital_keeps_adjacent_retreat_preferred(self):
        self.source.troops = troops(fighter_plane=2)
        self.defender.troops = troops(infantry=2)
        self.defender.hospitals = 1
        self.game.roll_attack()
        self.assertIn("Yakutsk", self.game.pending_retreat["destinations"])
        self.assertNotIn("Brazil", self.game.pending_retreat["destinations"])

    def test_hospital_cannot_save_infantry_without_another_friendly_land(self):
        game = self.game
        self.source.troops = troops(fighter_plane=2)
        self.defender.troops = troops(infantry=2)
        self.defender.hospitals = 1
        for territory in game.territories.values():
            territory.owner = 0
        self.defender.owner = 1
        game.territories["Hawaii"].owner = 1
        game.roll_attack()
        self.assertEqual(self.defender.owner, 0)
        self.assertEqual(self.defender.troops, troops(fighter_plane=1))
        self.assertTrue(any("could not retreat and were lost" in line for line in game.logs))

    def test_defending_infantry_rolls_one_die_against_tank(self):
        self.source.troops = troops(tank=2)
        self.defender.troops = troops(infantry=1)
        with patch.object(main.random, "randint", side_effect=[1, 1, 1, 6]):
            self.game.roll_attack()
        self.assertEqual(self.game.last_roll, [("tank", [1, 1, 1], "infantry", [6], False)])
        self.assertEqual(self.defender.troops, troops(infantry=1))
        self.assertEqual(self.source.troops, troops(tank=1))

    def test_infantry_do_not_fight_each_other_and_defender_retreats_first(self):
        self.source.troops = troops(infantry=2)
        self.defender.troops = troops(infantry=1)
        with patch.object(main.random, "randint") as roll:
            self.game.roll_attack()
        roll.assert_not_called()
        self.assertEqual(self.game.pending_retreat["source"], self.defender.name)
        self.game.select("Yakutsk")
        self.assertEqual(self.defender.owner, 0)
        self.assertEqual(self.defender.troops, troops(infantry=1))
        self.assertEqual(self.source.troops, troops(infantry=1))

    def test_attacker_retreats_to_chosen_friendly_land(self):
        game = self.game
        self.source.troops = troops(infantry=2)
        self.defender.troops = troops(fighter_plane=1)
        retreat = game.territories["Mongolia"]
        retreat.owner = 0
        before = retreat.troops["infantry"]
        with patch.object(main.random, "randint") as roll:
            game.roll_attack()
        roll.assert_not_called()
        self.assertEqual(game.phase, "retreat")
        self.assertEqual(game.pending_retreat["count"], 1)
        game.select(retreat.name)
        self.assertEqual(retreat.troops["infantry"], before + 1)
        self.assertEqual(self.source.troops, troops(infantry=1))
        self.assertEqual(self.defender.owner, 1)
        self.assertEqual(game.phase, "attack")

    def test_trapped_attacker_dies_but_garrison_remains(self):
        self.source.troops = troops(infantry=2)
        self.defender.troops = troops(fighter_plane=1)
        self.game.roll_attack()
        self.assertEqual(self.source.troops, troops(infantry=1))
        self.assertEqual(self.defender.troops, troops(fighter_plane=1))
        self.assertEqual(self.game.phase, "attack")

    def test_unmatched_attacking_infantry_captures_empty_territory(self):
        self.source.troops = troops(tank=2, infantry=2)
        self.defender.troops = troops(tank=1)
        with patch.object(main.random, "randint", side_effect=[6] * 3 + [1] * 3):
            self.game.roll_attack()
        self.assertEqual(self.defender.owner, 0)
        self.assertEqual(self.source.troops, troops(infantry=1))
        self.assertEqual(self.defender.troops, troops(tank=2, infantry=1))

    def test_infantry_can_fortify_to_land_but_not_ocean(self):
        game = self.game
        self.source.troops = troops(tank=1, infantry=2)
        ocean = game.territories["Mariana Trench"]
        ocean.owner = 0
        game.phase, game.selected, game.target = "fortify", self.source.name, ocean.name
        game.troop_type, game.fortify_count = "infantry", 2
        game.fortify()
        self.assertEqual(self.source.troops["infantry"], 2)
        self.defender.owner = 0
        game.target = self.defender.name
        game.fortify()
        self.assertEqual(self.source.troops["infantry"], 0)
        self.assertEqual(self.defender.troops["infantry"], 2)


if __name__ == "__main__":
    unittest.main()

"""The Lost Vault: Shattered Seal - Integrated AI Dungeon Adventure v3.3.5.

Visual assets are loaded by visual_assets.py. The logical 25x20 navigation
grid remains independent from the presentation layer and is defined in world.py.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from dataclasses import dataclass, field

import pygame

from ai.pathfinding import PathResult, astar_to_any_goal
from ai.agent import IntelligentAgent, build_tour_problem
from ai.genetic_algorithm import GAConfig
from game.visual_assets import VisualAssets
from game.display_layout import choose_display_mode, fit_viewport, fit_windowed_size
from game.hud_theme import HUD_PALETTE, MINIMAP_CELL_SIZE, keycap_width, minimap_geometry
from game.header_design import (
    HEADER_BRAND_POS, HEADER_FRAME, HEADER_LOCATION_POS, HEADER_OBJECTIVE_LABEL_POS,
    HEADER_OBJECTIVE_MAX_WIDTH, HEADER_OBJECTIVE_VALUE_POS, HEADER_SEAL_PANEL,
    HEADER_SURFACE_HEIGHT, HEADER_TITLE_POS, fit_text, objective_text,
)
from game.combat_animation import (
    ATTACK_COOLDOWN, ATTACK_DURATION, animation_frame_index, attack_phase,
    should_apply_attack_hit, slash_progress,
)
from game.boss_animation import (
    BOSS_DEATH_DURATION, BOSS_RECOVERY_DURATION, BOSS_WINDUP_DURATION,
    boss_animation_action, boss_frame_index,
)
from game.effects import QuestBurst, burst_alpha, burst_ring_radius
from game.minimap import cell_origin as minimap_cell_origin, marker_color as minimap_marker_color, tile_color as minimap_tile_color
from game.visual_layout import (
    ARCH_CELLS, CRYSTAL_CLUSTER_CELLS, ENTRANCE_RUNNER_CELLS, FLOOR_DECORATIONS,
    MOSS_ACCENT_CELLS, TREASURE_ROOM_RUG_CENTERS, VISUAL_TORCH_CELLS, WALL_DECORATIONS,
)

from systems.world import (
    BOSS_CELL, ENEMY_SPAWNS, EXIT_APPROACH_CELL, EXIT_CELL, HEALING_CELL, MAP_HEIGHT,
    MAP_WIDTH, PILLAR_CELLS, PICKUPS, RUBBLE_CELLS, cell_base_cost, ROOM_BY_ID, ROOMS, RUNE_SHRINES,
    SEAL_TREASURE_IDS, OPTIONAL_TREASURE_IDS, START_CELL, TORCH_CELLS,
    TRAP_CELLS, TREASURES, MAIN_ROUTE_CELLS, WAYFINDING_MARKERS, ROOM_SHORT_NAMES,
    build_world, cell_room, validate_world,
)
from systems.quest_system import QuestProgress, RUNE_ORDER

# ---------------------------------------------------------------------------
# Display and game constants
# ---------------------------------------------------------------------------
SCREEN_WIDTH, SCREEN_HEIGHT = 1400, 840
FPS = 60
TILE = 32
MAP_X, MAP_Y = 28, 110
MAP_PIXEL_W, MAP_PIXEL_H = MAP_WIDTH * TILE, MAP_HEIGHT * TILE
PANEL_X, PANEL_Y, PANEL_W, PANEL_H = 856, 110, 516, 694
MESSAGE_RECT = pygame.Rect(MAP_X, 766, MAP_PIXEL_W, 42)
PLAYER_SPEED = 168.0

COLORS = {
    "background": (15, 17, 26),
    "panel": (27, 31, 44),
    "panel_inner": (36, 41, 57),
    "cream": (239, 229, 205),
    "muted": (158, 164, 179),
    "gold": (232, 187, 83),
    "green": (92, 187, 119),
    "red": (209, 83, 87),
    "blue": (82, 154, 214),
    "purple": (157, 120, 201),
    "ancient_floor": (66, 67, 77),
    "crystal_floor": (53, 65, 81),
    "sanctuary_floor": (62, 69, 62),
}
ZONE_COLORS = {
    "ancient": (66, 67, 77),
    "crystal": (53, 65, 81),
    "sanctuary": (62, 69, 62),
}
ZONE_ACCENTS = {
    "ancient": (112, 94, 76),
    "crystal": (84, 139, 173),
    "sanctuary": (119, 147, 95),
}

ITEM_ORDER = ("relic_shard", "health_potion", "energy_potion", "ancient_key", "mystic_gem", "old_coin")
ITEM_INFO = {
    "relic_shard": {"label": "SHARD", "color": (230, 190, 82), "kind": "quest"},
    "health_potion": {"label": "HP POT", "color": (210, 76, 83), "kind": "consumable"},
    "energy_potion": {"label": "EN POT", "color": (74, 153, 218), "kind": "consumable"},
    "ancient_key": {"label": "KEY", "color": (225, 189, 79), "kind": "quest"},
    "mystic_gem": {"label": "GEM", "color": (157, 111, 210), "kind": "quest"},
    "old_coin": {"label": "COIN", "color": (204, 157, 65), "kind": "currency"},
}

SEAL_NAMES = {"relic_1": "EMBER SEAL", "relic_3": "TIDE SEAL", "relic_7": "VERDANT SEAL"}
CACHE_REWARDS = {
    "relic_2": {"gold": 45, "item": None},
    "relic_4": {"gold": 35, "item": "energy_potion"},
    "relic_5": {"gold": 55, "item": "health_potion"},
    "relic_6": {"gold": 25, "item": "runeblade"},
    "relic_8": {"gold": 80, "item": None},
}
RUNE_COLORS = {"ember": (239, 118, 61), "tide": (80, 190, 230), "verdant": (133, 190, 96)}



FUZZY_KEYS = {
    pygame.K_i: (0, 5), pygame.K_k: (0, -5),
    pygame.K_o: (1, 5), pygame.K_l: (1, -5),
    pygame.K_u: (2, 5), pygame.K_j: (2, -5),
}


@dataclass
class Inventory:
    items: dict[str, int] = field(default_factory=dict)
    max_slots: int = 6

    def add(self, item_id: str, quantity: int = 1) -> bool:
        if item_id not in ITEM_INFO or quantity <= 0:
            return False
        if item_id not in self.items and len(self.items) >= self.max_slots:
            return False
        self.items[item_id] = self.items.get(item_id, 0) + quantity
        return True

    def remove(self, item_id: str, quantity: int = 1) -> bool:
        if quantity <= 0 or self.items.get(item_id, 0) < quantity:
            return False
        self.items[item_id] -= quantity
        if self.items[item_id] == 0:
            del self.items[item_id]
        return True

    def count(self, item_id: str) -> int:
        return self.items.get(item_id, 0)

    def item_at(self, slot_index: int) -> str | None:
        if 0 <= slot_index < len(ITEM_ORDER):
            item_id = ITEM_ORDER[slot_index]
            return item_id if self.count(item_id) else None
        return None


@dataclass
class Player:
    rect: pygame.Rect
    health: float = 100.0
    energy: float = 100.0
    treasure: int = 0
    gold: int = 0
    inventory: Inventory = field(default_factory=Inventory)
    selected_slot: int = 0
    facing: str = "down"
    moving: bool = False
    damage_cooldown: float = 0.0
    attack_cooldown: float = 0.0
    attack_timer: float = 0.0
    attack_elapsed: float = 0.0
    attack_facing: str = "down"
    attack_hit_done: bool = False
    attack_impact_timer: float = 0.0
    attack_impact_pos: tuple[int, int] | None = None
    attack_impact_damage: int = 0
    dodge_timer: float = 0.0
    dodge_cooldown: float = 0.0
    invulnerability_timer: float = 0.0
    weapon_name: str = "Wanderer's Blade"
    weapon_damage: float = 30.0


@dataclass
class Chest:
    chest_id: str
    name: str
    cell: tuple[int, int]
    rect: pygame.Rect
    opened: bool = False
    objective_type: str = "cache"


@dataclass
class Pickup:
    item_id: str
    cell: tuple[int, int]
    rect: pygame.Rect
    quantity: int = 1
    collected: bool = False


@dataclass
class Trap:
    cell: tuple[int, int]
    rect: pygame.Rect
    damage: float = 18.0
    armed: bool = True
    rearm_timer: float = 0.0
    rearm_delay: float = 2.8


@dataclass
class Enemy:
    enemy_id: str
    kind: str
    room_id: str
    rect: pygame.Rect
    patrol_min_x: int
    patrol_max_x: int
    direction: int = 1
    patrol_speed: float = 55.0
    chase_speed: float = 82.0
    detection_range: float = 142.0
    state: str = "PATROL"
    attack_damage: float = 12.0
    health: float = 55.0
    max_health: float = 55.0
    alive: bool = True
    is_boss: bool = False
    hit_cooldown: float = 0.0
    attack_cooldown: float = 0.0
    windup_timer: float = 0.0
    recover_timer: float = 0.0
    facing: str = "down"
    animation_elapsed: float = 0.0
    death_timer: float = -1.0


class LostVaultGame:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("The Lost Vault: Shattered Seal")

        # Render the game on a fixed logical canvas, then fit it to the actual
        # desktop/window. This prevents the HUD and right edge of the dungeon
        # from being clipped on laptops or high-DPI Windows displays.
        info = pygame.display.Info()
        desktop_size = (int(info.current_w or SCREEN_WIDTH), int(info.current_h or SCREEN_HEIGHT))
        mode, initial_size = choose_display_mode((SCREEN_WIDTH, SCREEN_HEIGHT), desktop_size)
        self.fullscreen = mode == "fullscreen"
        self.windowed_size = fit_windowed_size((SCREEN_WIDTH, SCREEN_HEIGHT), desktop_size)
        if self.fullscreen:
            self.window = pygame.display.set_mode(initial_size, pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(initial_size, pygame.RESIZABLE)
        self.screen = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT)).convert()
        self.visual = VisualAssets(Path(__file__).resolve().parents[1])
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 27)
        self.small_font = pygame.font.Font(None, 20)
        self.tiny_font = pygame.font.Font(None, 16)
        self.hud_micro_font = pygame.font.Font(None, 12)
        self.title_font = pygame.font.Font(None, 76)
        # Dedicated header typography: high-contrast, serif fantasy title with
        # compact sans-serif metadata so the title band reads as a game plaque.
        self.header_title_font = pygame.font.SysFont("georgia", 29, bold=True)
        self.header_meta_font = pygame.font.SysFont("trebuchetms", 16, bold=True)
        self.header_objective_font = pygame.font.SysFont("trebuchetms", 15, bold=True)
        self.header_label_font = pygame.font.SysFont("trebuchetms", 11, bold=True)
        self.header_seal_font = pygame.font.SysFont("trebuchetms", 10, bold=True)
        self.header_plate = self._build_header_plate()
        self.running = True
        self.state = "menu"
        self.hud_tab = "expedition"
        self.map_open = False
        self.minimap_visible = True
        self.debug_collision = False
        self.hazard_debug = False
        self.torch_phase = 0.0
        self.animation_time = 0.0
        self.combat_particles: list[dict[str, float | tuple[int, int, int]]] = []
        self.quest_bursts: list[QuestBurst] = []
        self.ai_enabled = False
        self.ai_show_path = True
        self.ai_path: list[tuple[int, int]] = []
        self.ai_path_index = 0
        self.ai_target_chest_id: str | None = None
        self.ai_target_enemy_id: str | None = None
        self.ai_target_index: int | None = None
        self.ai_target_name = "NONE"
        self.ai_goal_cell: tuple[int, int] | None = None
        self.ai_path_cost = 0.0
        self.ai_expanded_nodes = 0
        self.ai_elapsed_ms = 0.0
        self.ai_stuck_time = 0.0
        self.ai_resting = False
        self.ai_action_status = "MANUAL"
        self.agent = IntelligentAgent(GAConfig(
            population_size=40, generations=75, crossover_rate=0.90,
            mutation_rate=0.16, elite_count=3, tournament_size=4,
        ))
        self.ai_tour_ids: list[str] = []
        self.ai_tour_cost = 0.0
        self.ai_ga_generations = 0
        self.ai_ga_evaluations = 0
        self.ai_plan_count = 0
        self.ai_target_kind = "none"
        self.ai_recovery_pending = False
        self.ai_fuzzy_priority = 0.0
        self.ai_fuzzy_label = "LOW"
        self.ai_danger_level = 0.0
        self.ai_decision_timer = 0.0
        self.fuzzy_override = False
        self.fuzzy_inputs = [100.0, 100.0, 8.0]  # health, energy, danger
        self.message = "Find the three Ancient Seals, solve the rune sequence, and defeat the Vault Guardian."
        self.message_timer = 5.0
        self.game_over_reason = ""
        self.world_tiles, self.room_ids, self.zones = build_world()
        self.world_errors = validate_world()
        self._reset_run()

    # ------------------------------------------------------------------
    # World / run setup
    # ------------------------------------------------------------------
    def _cell_rect(self, cell: tuple[int, int], inset: int = 0, size: int | None = None) -> pygame.Rect:
        x, y = cell
        s = size if size is not None else TILE - inset * 2
        return pygame.Rect(MAP_X + x * TILE + inset, MAP_Y + y * TILE + inset, s, s)

    def _center_rect(self, cell: tuple[int, int], width: int, height: int) -> pygame.Rect:
        center_x = MAP_X + cell[0] * TILE + TILE // 2
        center_y = MAP_Y + cell[1] * TILE + TILE // 2
        return pygame.Rect(center_x - width // 2, center_y - height // 2, width, height)

    def _reset_run(self) -> None:
        self.player = Player(self._center_rect(START_CELL, 22, 27))
        self.combat_particles = []
        self.quest_bursts = []
        self.map_open = False
        self.minimap_visible = True
        self.quest = QuestProgress()
        self.chests = [
            Chest(cid, name, cell, self._center_rect(cell, 27, 23), objective_type=("seal" if cid in SEAL_TREASURE_IDS else "cache"))
            for cid, name, cell in TREASURES
        ]
        self.pickups = [
            Pickup(item, cell, self._center_rect(cell, 18, 23)) for item, cell in PICKUPS
        ]
        self.traps = [
            Trap(cell, self._center_rect(cell, 23, 17)) for cell in TRAP_CELLS
        ]
        self.enemies: list[Enemy] = []
        for enemy_id, kind, room_id, cell in ENEMY_SPAWNS:
            room = ROOM_BY_ID[room_id]
            ox, oy = room.origin
            center = self._center_rect(cell, 24, 26)
            base_health = 48.0 if kind == "slime" else 68.0
            base_damage = 9.0 if kind == "slime" else 13.0
            self.enemies.append(Enemy(
                enemy_id=enemy_id,
                kind=kind,
                room_id=room_id,
                rect=center,
                patrol_min_x=MAP_X + (ox + 1) * TILE + 5,
                patrol_max_x=MAP_X + (ox + 4) * TILE - 29,
                health=base_health,
                max_health=base_health,
                attack_damage=base_damage,
            ))
        self.boss_spawned = False
        self.chest_opened = set()
        self.healing_used = False
        self.game_over_reason = ""
        self.ai_enabled = False
        self.ai_path = []
        self.ai_path_index = 0
        self.ai_target_chest_id = None
        self.ai_target_enemy_id = None
        self.ai_target_index = None
        self.ai_target_name = "NONE"
        self.ai_goal_cell = None
        self.ai_path_cost = 0.0
        self.ai_expanded_nodes = 0
        self.ai_elapsed_ms = 0.0
        self.ai_stuck_time = 0.0
        self.ai_resting = False
        self.ai_action_status = "MANUAL"
        self.ai_tour_ids = []
        self.ai_tour_cost = 0.0
        self.ai_ga_generations = 0
        self.ai_ga_evaluations = 0
        self.ai_plan_count = 0
        self.ai_target_kind = "none"
        self.ai_recovery_pending = False
        self.ai_fuzzy_priority = 0.0
        self.ai_fuzzy_label = "LOW"
        self.ai_danger_level = 0.0
        self.ai_decision_timer = 0.0
        self.agent = IntelligentAgent(GAConfig(
            population_size=40, generations=75, crossover_rate=0.90,
            mutation_rate=0.16, elite_count=3, tournament_size=4,
        ))
        self.message_timer = 0.0
        self.state = "playing"

    def _player_cell(self) -> tuple[int, int]:
        x = (self.player.rect.centerx - MAP_X) // TILE
        y = (self.player.rect.centery - MAP_Y) // TILE
        return int(x), int(y)

    def _player_room_id(self) -> str | None:
        return cell_room(self.room_ids, self._player_cell())

    def _set_message(self, text: str, duration: float = 2.8) -> None:
        self.message = text
        self.message_timer = duration

    def _spawn_quest_burst(
        self, position: tuple[int, int], color: tuple[int, int, int], label: str, duration: float = 1.35
    ) -> None:
        """Spawn presentation-only feedback; it never changes gameplay state."""
        self.quest_bursts.append(QuestBurst(position, color, label, duration=duration))
        if len(self.quest_bursts) > 12:
            self.quest_bursts = self.quest_bursts[-12:]

    def _update_quest_bursts(self, dt: float) -> None:
        for burst in self.quest_bursts:
            burst.update(dt)
        self.quest_bursts = [burst for burst in self.quest_bursts if burst.alive]

    def _set_enemy_state(self, enemy: Enemy, state: str) -> None:
        if enemy.state != state:
            enemy.state = state
            enemy.animation_elapsed = 0.0

    # ------------------------------------------------------------------
    # Input and interactions
    # ------------------------------------------------------------------
    def run(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.04)
            self.torch_phase += dt
            self.animation_time += dt
            self._events()
            if self.state == "playing" and not self.map_open:
                self._update(dt)
            self._draw()
        pygame.quit()
        sys.exit()

    def _events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE and not self.fullscreen:
                width = max(900, int(event.w))
                height = max(560, int(event.h))
                self.windowed_size = (width, height)
                self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    self._toggle_fullscreen()
                    continue
                if self.state == "menu":
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self._reset_run()
                        self._set_message("Find three Ancient Seals, activate the runes, and defeat the Vault Guardian.", 4.5)
                    elif event.key == pygame.K_ESCAPE:
                        self.running = False
                elif self.state in ("game_over", "victory"):
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self._reset_run()
                        self._set_message("A new Shattered Seal expedition begins.", 3.0)
                    elif event.key == pygame.K_ESCAPE:
                        self.state = "menu"
                elif self.state == "playing":
                    # While the full-screen quest map is open, only allow the
                    # map toggle or main-menu escape; gameplay actions stay paused.
                    if self.map_open and event.key not in (pygame.K_m, pygame.K_ESCAPE):
                        continue
                    if event.key == pygame.K_ESCAPE:
                        self.state = "menu"
                    elif event.key == pygame.K_e:
                        self._interact()
                    elif event.key == pygame.K_SPACE:
                        if not self.ai_enabled:
                            self._player_attack()
                    elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                        if not self.ai_enabled:
                            self._start_dodge()
                    elif event.key == pygame.K_g:
                        if self.ai_enabled:
                            self._stop_ai("AI navigation stopped. Manual control active.")
                        else:
                            self._start_ai()
                    elif event.key == pygame.K_x:
                        self._stop_ai("AI navigation stopped.")
                    elif event.key == pygame.K_m:
                        self.map_open = not self.map_open
                        self._set_message("Quest map opened" if self.map_open else "Quest map closed", 1.4)
                    elif event.key == pygame.K_n:
                        self.minimap_visible = not self.minimap_visible
                        self._set_message("Minimap shown" if self.minimap_visible else "Minimap hidden", 1.2)
                    elif event.key == pygame.K_TAB:
                        self.hud_tab = "ai" if self.hud_tab == "expedition" else "expedition"
                        self._set_message("AI telemetry panel" if self.hud_tab == "ai" else "Expedition status panel", 1.3)
                    elif event.key == pygame.K_F5:
                        self.ai_show_path = not self.ai_show_path
                        self._set_message("A* route overlay ON" if self.ai_show_path else "A* route overlay OFF", 1.6)
                    elif event.key == pygame.K_F3:
                        self.debug_collision = not self.debug_collision
                        self._set_message("Collision overlay ON" if self.debug_collision else "Collision overlay OFF", 1.6)
                    elif event.key == pygame.K_F4:
                        self.hazard_debug = not self.hazard_debug
                        self._set_message("Hazard overlay ON" if self.hazard_debug else "Hazard overlay OFF", 1.6)
                    elif pygame.K_1 <= event.key <= pygame.K_6:
                        self.player.selected_slot = event.key - pygame.K_1
                        selected = self.player.inventory.item_at(self.player.selected_slot)
                        self._set_message(
                            f"Selected {ITEM_INFO[selected]['label']}. Press Q to use." if selected
                            else "That inventory slot is empty.", 1.6
                        )
                    elif event.key == pygame.K_q:
                        self._use_selected_item()
                    elif event.key == pygame.K_F6 or (self.fuzzy_override and event.key in FUZZY_KEYS):
                        self._change_fuzzy_inputs(event.key)

    def _distance_to_rect(self, rect: pygame.Rect) -> float:
        return math.dist(self.player.rect.center, rect.center)

    def _collect_chest(self, chest: Chest) -> bool:
        if chest.opened:
            return False
        kind = self.quest.collect_chest(chest.chest_id)
        if kind is None:
            return False
        chest.opened = True
        self.chest_opened.add(chest.chest_id)
        self.player.treasure = self.quest.total_chests

        if kind == "seal":
            self.player.gold += 30
            seal_name = SEAL_NAMES.get(chest.chest_id, chest.name.upper())
            seal_colors = {"relic_1": RUNE_COLORS["ember"], "relic_3": RUNE_COLORS["tide"], "relic_7": RUNE_COLORS["verdant"]}
            self._spawn_quest_burst(chest.rect.center, seal_colors.get(chest.chest_id, COLORS["gold"]), f"{seal_name} RECOVERED!")
            self._set_message(f"{seal_name} recovered! Ancient Seals: {self.quest.seal_count}/3  (+30 Gold)", 3.4)
            if self.quest.seal_count == 3:
                self._set_message("All three Ancient Seals recovered. Find and activate the runes in order: EMBER, TIDE, VERDANT.", 5.0)
        else:
            self._spawn_quest_burst(chest.rect.center, (235, 190, 91), "TREASURE CACHE FOUND!", 1.05)
            reward = CACHE_REWARDS.get(chest.chest_id, {"gold": 35, "item": None})
            self.player.gold += int(reward["gold"])
            reward_text = f"+{int(reward['gold'])} Gold"
            reward_item = reward.get("item")
            if reward_item == "runeblade":
                self.player.weapon_name = "Runebound Blade"
                self.player.weapon_damage = 44.0
                reward_text += " | Weapon upgraded!"
            elif reward_item:
                if self.player.inventory.add(reward_item, 1):
                    reward_text += f" | {ITEM_INFO[reward_item]['label']}"
                else:
                    self.player.gold += 20
                    reward_text += " | Inventory full: +20 bonus Gold"
            self._set_message(f"{chest.name} opened. {reward_text}", 3.2)
        return True

    def _spawn_boss(self) -> None:
        if self.boss_spawned:
            return
        room = ROOM_BY_ID["exit_room"]
        ox, oy = room.origin
        boss_rect = self._center_rect(BOSS_CELL, 42, 48)
        self.enemies.append(Enemy(
            enemy_id="vault_guardian",
            kind="boss",
            room_id="exit_room",
            rect=boss_rect,
            patrol_min_x=MAP_X + (ox + 1) * TILE + 4,
            patrol_max_x=MAP_X + (ox + 5) * TILE - 46,
            patrol_speed=34.0,
            chase_speed=62.0,
            detection_range=220.0,
            state="DORMANT",
            attack_damage=19.0,
            health=240.0,
            max_health=240.0,
            is_boss=True,
        ))
        self.boss_spawned = True
        self._spawn_quest_burst(boss_rect.center, (212, 70, 85), "THE GUARDIAN AWAKENS!", 1.6)
        self._set_message("THE VAULT GUARDIAN AWAKENS! Prepare to fight.", 4.0)

    def _boss(self) -> Enemy | None:
        return next((enemy for enemy in self.enemies if enemy.is_boss and enemy.alive), None)

    def _activate_rune(self, rune_index: int) -> bool:
        if not 0 <= rune_index < len(RUNE_SHRINES):
            return False
        rune_id, rune_name, rune_cell = RUNE_SHRINES[rune_index]
        result = self.quest.activate_rune(rune_id)
        if result == "locked":
            self._set_message("The runes remain dormant. Recover all three Ancient Seals first.", 3.0)
            return False
        if result == "already_solved":
            self._set_message("The rune sequence is already complete.", 2.0)
            return True
        if result == "wrong_order":
            self._set_message("Wrong rune sequence! The puzzle resets. Follow EMBER → TIDE → VERDANT.", 3.2)
            return False
        if result == "solved":
            self._spawn_quest_burst(
                (MAP_X + rune_cell[0] * TILE + TILE // 2, MAP_Y + rune_cell[1] * TILE + TILE // 2),
                RUNE_COLORS[rune_id], "THREE RUNES RESTORED!", 1.6,
            )
            self._spawn_boss()
            self._set_message("THE SEAL IS BROKEN! The Vault Guardian has awakened.", 4.0)
            return True
        self._spawn_quest_burst(
            (MAP_X + rune_cell[0] * TILE + TILE // 2, MAP_Y + rune_cell[1] * TILE + TILE // 2),
            RUNE_COLORS[rune_id], f"{rune_name.upper()} RUNE ACTIVATED", 1.3,
        )
        self._set_message(f"{rune_name} activated ({self.quest.rune_progress}/3). Next: {RUNE_ORDER[self.quest.rune_progress].upper()}.", 2.8)
        return True

    def _activate_sanctuary(self) -> bool:
        """Use the one-time Healing Room interaction; return whether consumed."""
        if self.healing_used:
            self._set_message("The sanctuary has already been used on this expedition.")
            return False
        if self.player.health >= 100 and self.player.energy >= 100:
            self.healing_used = True
            self._set_message("The sanctuary is not needed; resources are already full.")
            return True
        hp = min(35.0, 100.0 - self.player.health)
        en = min(45.0, 100.0 - self.player.energy)
        self.player.health += hp
        self.player.energy += en
        self.healing_used = True
        self._set_message(f"Sanctuary restored +{int(hp)} Health and +{int(en)} Energy.", 3.0)
        return True

    def _interact(self) -> None:
        # 1. Chests and objectives.
        nearby_chests = [c for c in self.chests if not c.opened and self._distance_to_rect(c.rect) < 66]
        if nearby_chests:
            chest = min(nearby_chests, key=lambda c: self._distance_to_rect(c.rect))
            self._collect_chest(chest)
            return

        # 2. Ordered rune puzzle.
        nearby_runes = [
            (index, rune) for index, rune in enumerate(RUNE_SHRINES)
            if self._distance_to_rect(self._center_rect(rune[2], 28, 28)) < 62
        ]
        if nearby_runes:
            index, _rune = min(nearby_runes, key=lambda pair: self._distance_to_rect(self._center_rect(pair[1][2], 28, 28)))
            self._activate_rune(index)
            return

        # 3. Sanctuary recovery.
        altar_rect = self._center_rect(HEALING_CELL, 28, 28)
        if self._distance_to_rect(altar_rect) < 76:
            self._activate_sanctuary()
            return

        # 4. Nearby consumables.
        nearby_pickups = [p for p in self.pickups if not p.collected and self._distance_to_rect(p.rect) < 60]
        if nearby_pickups:
            pickup = min(nearby_pickups, key=lambda p: self._distance_to_rect(p.rect))
            if self.player.inventory.add(pickup.item_id, pickup.quantity):
                pickup.collected = True
                label = ITEM_INFO[pickup.item_id]["label"]
                self._set_message(f"Collected {label} x{pickup.quantity}.")
            else:
                self._set_message("Inventory full. Cannot carry another item type.")
            return

        # 5. Exit is available only after seals, rune puzzle, and final boss.
        exit_rect = self._center_rect(EXIT_CELL, 30, 30)
        if self._distance_to_rect(exit_rect) < 78:
            if self.quest.can_exit:
                self.state = "victory"
                self.ai_enabled = False
                self._set_message("The Shattered Seal is restored. The Lost Vault is conquered!", 5.0)
            else:
                self._set_message(self.quest.gate_status(), 3.0)
            return

        # 6. Fight prompt when an enemy is close enough.
        enemy = self._nearest_enemy(max_distance=86.0)
        if enemy is not None:
            self._set_message(f"{enemy.kind.upper()} nearby. Press SPACE to attack; SHIFT to dodge.", 2.5)
            return
        self._set_message("Nothing to interact with nearby. Explore, collect, or fight.", 2.0)

    # ------------------------------------------------------------------
    # Intelligent Agent: Fuzzy assessment + GA tour + A* leg navigation
    # ------------------------------------------------------------------
    def _danger_level(self) -> float:
        """Estimate local danger from traps, monster rooms, and enemy states."""
        cell = self._player_cell()
        danger = 8.0
        if cell in TRAP_CELLS:
            danger = 100.0
        else:
            nearest_trap = min((math.dist(self.player.rect.center, self._center_rect(t, 24, 18).center)
                                for t in TRAP_CELLS), default=9999.0)
            if nearest_trap < 42:
                danger = max(danger, 82.0)
            elif nearest_trap < 82:
                danger = max(danger, 56.0)

        room_id = self._player_room_id()
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            distance = math.dist(enemy.rect.center, self.player.rect.center)
            if enemy.is_boss and enemy.state == "WINDUP" and distance < 120:
                danger = max(danger, 100.0)
            elif enemy.state in ("CHASE", "WINDUP") and distance < enemy.detection_range + 20:
                danger = max(danger, 98.0)
            elif room_id == enemy.room_id:
                danger = max(danger, 76.0 if distance < enemy.detection_range else 62.0)
        return max(0.0, min(100.0, danger))

    def _assess_ai_state(self):
        if self.fuzzy_override:
            health, energy, self.ai_danger_level = self.fuzzy_inputs
        else:
            health, energy = self.player.health, self.player.energy
            self.ai_danger_level = self._danger_level()
        result = self.agent.assess(health, energy, self.ai_danger_level)
        self.ai_fuzzy_priority = result.recovery_priority
        self.ai_fuzzy_label = result.label
        return result

    def _change_fuzzy_inputs(self, key: int) -> None:
        """F6 switches simulated fuzzy inputs on/off; I/K, O/L, U/J change them."""
        if key == pygame.K_F6:
            self.fuzzy_override = not self.fuzzy_override
            if self.fuzzy_override:
                self.fuzzy_inputs = [float(round(v)) for v in (
                    self.player.health, self.player.energy, self._danger_level())]
        else:
            index, step = FUZZY_KEYS[key]
            self.fuzzy_inputs[index] = max(0.0, min(100.0, self.fuzzy_inputs[index] + step))
        self._assess_ai_state()
        if self.ai_enabled:
            self._plan_ai_tour()

    def _draw_fuzzy_panel(self) -> None:
        health, energy, danger = self.fuzzy_inputs
        lines = (
            "SIMULATED FUZZY INPUT  (press F6 to turn off)",
            f"Health {health:.0f} [I/K]   Energy {energy:.0f} [O/L]   Danger {danger:.0f} [U/J]",
            f"Recovery priority {self.ai_fuzzy_priority:.1f} ({self.ai_fuzzy_label})",
        )
        panel = pygame.Rect(MAP_X + 8, MAP_Y + 8, 430, 68)
        pygame.draw.rect(self.screen, COLORS["panel"], panel, border_radius=8)
        pygame.draw.rect(self.screen, COLORS["gold"], panel, 1, border_radius=8)
        for row, text in enumerate(lines):
            surface = self.small_font.render(text, True, COLORS["cream"])
            self.screen.blit(surface, (panel.x + 10, panel.y + 8 + row * 19))

    def _navigation_model(self):
        """Build the dynamic walkability and weighted-cost model for A*.

        Fuzzy recovery priority increases the cost of dangerous cells. This
        makes A* prefer safer alternatives when the agent is vulnerable.
        """
        blocked: set[tuple[int, int]] = set(PILLAR_CELLS)
        costs: dict[tuple[int, int], float] = {}
        risk_factor = 1.0 + (self.ai_fuzzy_priority / 100.0) * 0.65
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                cell = (x, y)
                if self.world_tiles[y][x] == "wall":
                    blocked.add(cell)
                    continue
                room_id = self.room_ids[y][x]
                risky = cell not in RUBBLE_CELLS and (cell in TRAP_CELLS or room_id in ("monster_1", "monster_2"))
                costs[cell] = cell_base_cost(cell, room_id) * (risk_factor if risky else 1.0)

        for chest in self.chests:
            if not chest.opened:
                blocked.add(chest.cell)

        for enemy in self.enemies:
            if not enemy.alive:
                continue
            ex = (enemy.rect.centerx - MAP_X) // TILE
            ey = (enemy.rect.centery - MAP_Y) // TILE
            if 0 <= ex < MAP_WIDTH and 0 <= ey < MAP_HEIGHT:
                blocked.add((int(ex), int(ey)))

        blocked.discard(self._player_cell())
        return blocked, costs

    def _approach_cells(self, target_cell: tuple[int, int], blocked: set[tuple[int, int]]) -> list[tuple[int, int]]:
        x, y = target_cell
        result = []
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            cx, cy = cell
            if 0 <= cx < MAP_WIDTH and 0 <= cy < MAP_HEIGHT:
                if cell not in blocked and self.world_tiles[cy][cx] != "wall":
                    result.append(cell)
        return result

    def _find_path_to_chest(self, chest: Chest) -> PathResult:
        blocked, costs = self._navigation_model()
        goals = self._approach_cells(chest.cell, blocked)
        return astar_to_any_goal(
            self.world_tiles, self._player_cell(), goals,
            blocked_cells=blocked, cell_costs=costs,
        )

    def _plan_path_to_cell(self, goal: tuple[int, int], target_name: str, target_kind: str) -> bool:
        blocked, costs = self._navigation_model()
        result = astar_to_any_goal(
            self.world_tiles, self._player_cell(), [goal],
            blocked_cells=blocked, cell_costs=costs,
        )
        if not result.found:
            return False
        self.ai_target_chest_id = None
        self.ai_target_enemy_id = None
        self.ai_target_index = None
        self.ai_target_name = target_name
        self.ai_target_kind = target_kind
        self.ai_goal_cell = result.goal
        self._set_ai_path_result(result)
        self.ai_action_status = "TO " + target_kind.upper()
        return True

    def _plan_path_to_chest(self, chest: Chest) -> bool:
        result = self._find_path_to_chest(chest)
        if not result.found:
            return False
        self.ai_target_chest_id = chest.chest_id
        self.ai_target_enemy_id = None
        self.ai_target_index = None
        self.ai_target_name = chest.name
        self.ai_target_kind = "treasure"
        self.ai_goal_cell = result.goal
        self._set_ai_path_result(result)
        self.ai_action_status = "NAVIGATING"
        return True


    def _plan_path_to_rune(self, rune_index: int) -> bool:
        if not 0 <= rune_index < len(RUNE_SHRINES):
            return False
        rune_id, rune_name, rune_cell = RUNE_SHRINES[rune_index]
        if not self._plan_path_to_cell(rune_cell, rune_name.upper(), "rune"):
            return False
        self.ai_target_index = rune_index
        self.ai_target_name = rune_name.upper()
        return True

    def _plan_path_to_boss(self) -> bool:
        boss = self._boss()
        if boss is None:
            return False
        boss_cell = ((boss.rect.centerx - MAP_X) // TILE, (boss.rect.centery - MAP_Y) // TILE)
        blocked, costs = self._navigation_model()
        goals = self._approach_cells((int(boss_cell[0]), int(boss_cell[1])), blocked)
        result = astar_to_any_goal(
            self.world_tiles, self._player_cell(), goals,
            blocked_cells=blocked, cell_costs=costs,
        )
        if not result.found:
            return False
        self.ai_target_chest_id = None
        self.ai_target_enemy_id = boss.enemy_id
        self.ai_target_index = None
        self.ai_target_name = "VAULT GUARDIAN"
        self.ai_target_kind = "boss"
        self.ai_goal_cell = result.goal
        self._set_ai_path_result(result)
        self.ai_action_status = "APPROACHING BOSS"
        return True

    def _plan_ai_tour(self, force_recovery: bool | None = None) -> bool:
        """Optimize the remaining treasure permutation with GA.

        If Mamdani Fuzzy Logic reports high recovery priority, the GA fitness
        includes a Healing Room visit before the remaining treasure tour.
        A* then calculates and executes each individual route leg.
        """
        self._assess_ai_state()
        remaining = [chest for chest in self.chests if not chest.opened]
        if not remaining:
            self.ai_tour_ids = []
            include_recovery = (
                force_recovery if force_recovery is not None
                else (self.ai_fuzzy_priority >= 66.0 and not self.healing_used)
            )
            if include_recovery and not self.healing_used:
                if self._plan_path_to_cell(HEALING_CELL, "SANCTUARY OF LIGHT", "healing"):
                    self.ai_recovery_pending = True
                    self._set_message(
                        f"Fuzzy priority HIGH ({self.ai_fuzzy_priority:.0f}). Recover before the rune trial.",
                        3.2,
                    )
                    return True
            self.ai_recovery_pending = False
            return self._plan_next_tour_target()

        include_recovery = (
            force_recovery if force_recovery is not None
            else (self.ai_fuzzy_priority >= 66.0 and not self.healing_used)
        )
        if self.healing_used:
            include_recovery = False

        blocked, costs = self._navigation_model()
        treasure_cells = [(chest.chest_id, chest.cell) for chest in remaining]
        try:
            problem = build_tour_problem(
                self.world_tiles, self._player_cell(), treasure_cells,
                EXIT_APPROACH_CELL, HEALING_CELL,
                blocked_cells=blocked, cell_costs=costs,
            )
        except ValueError as exc:
            self._set_message(f"GA planning error: {exc}", 3.0)
            return False

        # Include the Healing Room only when it is reachable and not already used.
        if include_recovery and not math.isfinite(problem.distance_matrix[0][problem.healing_index]):
            include_recovery = False
        self.ai_plan_count += 1
        ga_result = self.agent.optimize_tour(
            problem, seed=42 + self.ai_plan_count + self.player.treasure * 17,
            include_recovery=include_recovery,
        )
        self.ai_tour_ids = [problem.node_names[index] for index in ga_result.route]
        self.ai_tour_cost = ga_result.best_cost
        self.ai_ga_generations = len(ga_result.best_history)
        self.ai_ga_evaluations = ga_result.evaluations
        self.ai_recovery_pending = include_recovery

        if include_recovery:
            if self._plan_path_to_cell(HEALING_CELL, "SANCTUARY OF LIGHT", "healing"):
                self._set_message(
                    f"Fuzzy priority HIGH ({self.ai_fuzzy_priority:.0f}). GA includes sanctuary before treasure route.",
                    3.5,
                )
                return True
            self.ai_recovery_pending = False

        return self._plan_next_tour_target()

    def _plan_next_tour_target(self) -> bool:
        if self.ai_tour_ids:
            next_id = self.ai_tour_ids[0]
            chest = next((c for c in self.chests if c.chest_id == next_id and not c.opened), None)
            if chest is not None and self._plan_path_to_chest(chest):
                return True
            # A moving enemy may temporarily block an approach; re-optimize.
            return self._plan_ai_tour(force_recovery=False)
        # Once the GA loot tour is complete, the agent solves the ordered rune
        # puzzle, fights the Vault Guardian, and finally reaches the gate.
        if not self.quest.puzzle_solved:
            return self._plan_path_to_rune(self.quest.rune_progress)
        if not self.quest.boss_defeated:
            return self._plan_path_to_boss()
        return self._plan_path_to_cell(EXIT_APPROACH_CELL, "EXIT GATE", "exit")

    def _start_ai(self) -> None:
        self.ai_enabled = True
        self.ai_action_status = "PLANNING"
        self.ai_stuck_time = 0.0
        self.ai_resting = False
        if not self._plan_ai_tour():
            self.ai_enabled = False
            self.ai_action_status = "IDLE"
            self._set_message("AI could not construct a reachable GA treasure tour.", 3.0)
            return
        self._set_message(
            f"Intelligent Agent started. GA tour cost: {self.ai_tour_cost:.1f}.", 3.0
        )

    def _stop_ai(self, message: str = "AI navigation stopped.") -> None:
        self.ai_enabled = False
        self.ai_path = []
        self.ai_path_index = 0
        self.ai_target_chest_id = None
        self.ai_target_enemy_id = None
        self.ai_target_index = None
        self.ai_target_name = "NONE"
        self.ai_target_kind = "none"
        self.ai_goal_cell = None
        self.ai_action_status = "MANUAL"
        self.ai_resting = False
        self.ai_stuck_time = 0.0
        self.ai_recovery_pending = False
        self._set_message(message, 2.2)

    def _set_ai_path_result(self, result: PathResult) -> None:
        self.ai_path = list(result.path)
        self.ai_path_index = 1 if len(self.ai_path) > 1 else 0
        self.ai_path_cost = float(result.cost)
        self.ai_expanded_nodes = result.expanded_nodes
        self.ai_elapsed_ms = result.elapsed_ms
        self.ai_stuck_time = 0.0

    def _replan_ai_target(self) -> bool:
        if self.ai_target_kind == "healing":
            return self._plan_path_to_cell(HEALING_CELL, "SANCTUARY OF LIGHT", "healing")
        if self.ai_target_kind == "exit":
            return self._plan_path_to_cell(EXIT_APPROACH_CELL, "EXIT GATE", "exit")
        if self.ai_target_kind == "rune" and self.ai_target_index is not None:
            return self._plan_path_to_rune(self.quest.rune_progress)
        if self.ai_target_kind == "boss":
            if self.quest.boss_defeated:
                return self._plan_ai_tour(force_recovery=False)
            return self._plan_path_to_boss()
        if self.ai_target_kind == "treasure" and self.ai_target_chest_id:
            chest = next((c for c in self.chests if c.chest_id == self.ai_target_chest_id and not c.opened), None)
            if chest is not None:
                return self._plan_path_to_chest(chest)
        return self._plan_ai_tour()

    def _complete_ai_target(self) -> None:
        if self.ai_target_kind == "healing":
            self._activate_sanctuary()
            self.ai_recovery_pending = False
            # If the sanctuary could be used, it has now restored resources.
            self._assess_ai_state()
            if self.healing_used:
                self._set_message("Recovery complete. GA tour resumes.", 2.5)
            self._plan_ai_tour(force_recovery=False)
            return

        if self.ai_target_kind == "exit":
            self._interact()
            if self.state == "victory":
                self.ai_enabled = False
                self.ai_action_status = "COMPLETE"
            else:
                self.ai_action_status = "AT EXIT"
                self.ai_enabled = False
            return

        if self.ai_target_kind == "rune" and self.ai_target_index is not None:
            self._activate_rune(self.ai_target_index)
            self._plan_ai_tour(force_recovery=False)
            return

        if self.ai_target_kind == "boss":
            self.ai_path = []
            self.ai_path_index = 0
            self.ai_action_status = "FIGHTING BOSS"
            return

        if self.ai_target_kind == "treasure" and self.ai_target_chest_id:
            chest = next((c for c in self.chests if c.chest_id == self.ai_target_chest_id), None)
            if chest is not None and not chest.opened and self._distance_to_rect(chest.rect) < 66:
                if self._collect_chest(chest):
                    self.ai_tour_ids = [item for item in self.ai_tour_ids if item != chest.chest_id]
                    self._plan_ai_tour()
                    return
        if not self._replan_ai_target():
            self.ai_enabled = False
            self.ai_action_status = "NO PATH"
            self._set_message("AI route unavailable. Manual control or retry is available.", 3.0)

    def _auto_collect_nearby_pickups(self) -> None:
        """Collect consumables opportunistically when the AI passes nearby."""
        for pickup in self.pickups:
            if pickup.collected or self._distance_to_rect(pickup.rect) >= 54:
                continue
            if self.player.inventory.add(pickup.item_id, pickup.quantity):
                pickup.collected = True
                self._set_message(f"AI collected {ITEM_INFO[pickup.item_id]['label']}.", 1.8)

    def _auto_use_ai_consumables(self) -> None:
        if self.player.health <= 42 and self.player.inventory.count("health_potion") > 0:
            amount = min(35.0, 100.0 - self.player.health)
            self.player.health += amount
            self.player.inventory.remove("health_potion")
            self._set_message(f"AI used Health Potion: +{int(amount)} HP.", 2.2)
        if self.player.energy <= 23 and self.player.inventory.count("energy_potion") > 0:
            amount = min(40.0, 100.0 - self.player.energy)
            self.player.energy += amount
            self.player.inventory.remove("energy_potion")
            self._set_message(f"AI used Energy Potion: +{int(amount)} Energy.", 2.2)

    def _update_ai_navigation(self, dt: float) -> bool:
        """Execute A* legs while Fuzzy Logic and GA update strategic decisions."""
        if not self.ai_enabled:
            return False

        self.ai_decision_timer -= dt
        if self.ai_decision_timer <= 0.0:
            self.ai_decision_timer = 0.55
            self._auto_collect_nearby_pickups()
            self._auto_use_ai_consumables()
            fuzzy_result = self._assess_ai_state()
            # High fuzzy recovery priority changes the strategic route.
            if (not self.healing_used and fuzzy_result.recovery_priority >= 66.0
                    and self.ai_target_kind != "healing"):
                self._plan_ai_tour(force_recovery=True)

        # Once the one-time sanctuary has been used, severe low energy triggers
        # a stationary rest. The fuzzy priority gates this recovery behavior.
        if (self.healing_used and self.ai_fuzzy_priority >= 70.0
                and self.player.energy <= 30.0):
            self.ai_resting = True
        if self.ai_resting:
            self.ai_action_status = "RESTING"
            self.player.energy = min(100.0, self.player.energy + 22.0 * dt)
            if self.player.energy >= 58.0:
                self.ai_resting = False
                self.ai_action_status = "NAVIGATING"
                self._set_message("Energy restored. GA route resumed.", 2.0)
            return False

        # Combat behavior: the agent attacks a nearby threat instead of walking
        # into it. The boss telegraphs a heavy slam, which the agent can dodge.
        if self.ai_target_kind == "boss":
            boss = self._boss()
            if boss is None:
                self._plan_ai_tour(force_recovery=False)
                return False
            boss_distance = math.dist(boss.rect.center, self.player.rect.center)
            if 0 < boss.windup_timer <= 0.32 and boss_distance < 112 and self.player.energy >= 12 and self.player.dodge_cooldown <= 0:
                self._face_toward(boss.rect.center)
                self._start_dodge()
                return True
            if boss_distance <= 76:
                self._face_toward(boss.rect.center)
                if self.player.attack_cooldown <= 0:
                    self._player_attack()
                self.ai_action_status = "FIGHTING BOSS"
                return False
        else:
            nearby_enemy = self._nearest_enemy(55.0)
            if nearby_enemy is not None:
                self._face_toward(nearby_enemy.rect.center)
                if self.player.attack_cooldown <= 0:
                    self._player_attack()
                self.ai_action_status = "ENGAGING ENEMY"
                return False

        if not self.ai_path:
            if not self._replan_ai_target():
                self.ai_enabled = False
                self.ai_action_status = "NO PATH"
                self._set_message("A* could not find a route to the current GA waypoint.", 3.0)
                return False

        if self.ai_path_index >= len(self.ai_path):
            self._complete_ai_target()
            return False

        next_cell = self.ai_path[self.ai_path_index]
        blocked, _ = self._navigation_model()
        if next_cell in blocked or self.world_tiles[next_cell[1]][next_cell[0]] == "wall":
            if not self._replan_ai_target():
                self.ai_enabled = False
                self.ai_action_status = "NO PATH"
                self._set_message("Path blocked by a moving obstacle. AI paused.", 3.0)
            return False

        target_x = MAP_X + next_cell[0] * TILE + TILE // 2
        target_y = MAP_Y + next_cell[1] * TILE + TILE // 2
        dx = target_x - self.player.rect.centerx
        dy = target_y - self.player.rect.centery
        distance = math.hypot(dx, dy)
        if distance <= 3.0:
            self.player.rect.center = (target_x, target_y)
            self.ai_path_index += 1
            self.ai_stuck_time = 0.0
            if self.ai_path_index >= len(self.ai_path):
                self._complete_ai_target()
            return False

        before = self.player.rect.topleft
        if self.ai_path_index > 0:
            current_cell = self.ai_path[self.ai_path_index - 1]
            horizontal_step = next_cell[1] == current_cell[1]
        else:
            horizontal_step = True

        if horizontal_step and abs(dy) > 3.0:
            amount = math.copysign(min(abs(dy), PLAYER_SPEED * dt), dy)
            self._move_player(0.0, amount)
            self.player.facing = "down" if dy > 0 else "up"
        elif not horizontal_step and abs(dx) > 3.0:
            amount = math.copysign(min(abs(dx), PLAYER_SPEED * dt), dx)
            self._move_player(amount, 0.0)
            self.player.facing = "right" if dx > 0 else "left"
        elif abs(dx) > 3.0:
            amount = math.copysign(min(abs(dx), PLAYER_SPEED * dt), dx)
            self._move_player(amount, 0.0)
            self.player.facing = "right" if dx > 0 else "left"
        else:
            amount = math.copysign(min(abs(dy), PLAYER_SPEED * dt), dy)
            self._move_player(0.0, amount)
            self.player.facing = "down" if dy > 0 else "up"

        moved = self.player.rect.topleft != before
        if moved:
            self.player.energy = max(0.0, self.player.energy - 2.8 * dt)
            self.ai_stuck_time = 0.0
        else:
            self.ai_stuck_time += dt
            if self.ai_stuck_time >= 0.35:
                if not self._replan_ai_target():
                    self.ai_enabled = False
                    self.ai_action_status = "BLOCKED"
                    self._set_message("AI cannot pass the current obstacle. Manual control available.", 3.0)
                self.ai_stuck_time = 0.0
        return moved

    def _use_selected_item(self) -> None:
        item_id = self.player.inventory.item_at(self.player.selected_slot)
        if item_id is None:
            self._set_message("Selected inventory slot is empty.")
            return
        if item_id == "health_potion":
            if self.player.health >= 100:
                self._set_message("Health is already full. Save the potion.")
                return
            restored = min(35.0, 100.0 - self.player.health)
            self.player.health += restored
            self.player.inventory.remove(item_id)
            self._set_message(f"Health Potion used. +{int(restored)} Health.")
        elif item_id == "energy_potion":
            if self.player.energy >= 100:
                self._set_message("Energy is already full. Save the potion.")
                return
            restored = min(40.0, 100.0 - self.player.energy)
            self.player.energy += restored
            self.player.inventory.remove(item_id)
            self._set_message(f"Energy Potion used. +{int(restored)} Energy.")
        else:
            self._set_message("This item cannot be used right now.")

    # ------------------------------------------------------------------
    # Collision and simulation
    # ------------------------------------------------------------------
    def _player_hitbox(self, rect: pygame.Rect | None = None) -> pygame.Rect:
        body = rect if rect is not None else self.player.rect
        return pygame.Rect(body.x + 4, body.y + 5, body.w - 8, body.h - 8)

    def _is_solid_rect(self, hitbox: pygame.Rect) -> bool:
        left = (hitbox.left - MAP_X) // TILE
        right = (hitbox.right - 1 - MAP_X) // TILE
        top = (hitbox.top - MAP_Y) // TILE
        bottom = (hitbox.bottom - 1 - MAP_Y) // TILE
        for cy in range(int(top), int(bottom) + 1):
            for cx in range(int(left), int(right) + 1):
                if not (0 <= cx < MAP_WIDTH and 0 <= cy < MAP_HEIGHT):
                    return True
                if self.world_tiles[cy][cx] == "wall":
                    return True
                if (cx, cy) in PILLAR_CELLS:
                    # Pillars are solid decorative props, except where a key objective sits.
                    return True
        for chest in self.chests:
            if not chest.opened and hitbox.colliderect(chest.rect.inflate(3, 3)):
                return True
        for enemy in self.enemies:
            if enemy.alive and hitbox.colliderect(enemy.rect.inflate(3, 3)):
                return True
        return False

    def _move_player(self, dx: float, dy: float) -> None:
        self._move_axis(dx, "x")
        self._move_axis(dy, "y")

    def _move_axis(self, amount: float, axis: str) -> None:
        remaining = int(round(amount))
        while remaining:
            step = 1 if remaining > 0 else -1
            candidate = self.player.rect.copy()
            if axis == "x":
                candidate.x += step
            else:
                candidate.y += step
            if self._is_solid_rect(self._player_hitbox(candidate)):
                break
            self.player.rect = candidate
            remaining -= step

    def _nearest_enemy(self, max_distance: float = 9999.0) -> Enemy | None:
        candidates = [
            enemy for enemy in self.enemies
            if enemy.alive and math.dist(enemy.rect.center, self.player.rect.center) <= max_distance
        ]
        return min(candidates, key=lambda enemy: math.dist(enemy.rect.center, self.player.rect.center), default=None)

    def _face_toward(self, point: tuple[int, int]) -> None:
        dx = point[0] - self.player.rect.centerx
        dy = point[1] - self.player.rect.centery
        if abs(dx) > abs(dy):
            self.player.facing = "right" if dx > 0 else "left"
        elif abs(dy) > 0:
            self.player.facing = "down" if dy > 0 else "up"

    def _attack_rect(self, facing: str | None = None) -> pygame.Rect:
        r = self.player.rect
        facing = facing or self.player.attack_facing or self.player.facing
        if facing == "up":
            return pygame.Rect(r.centerx - 24, r.top - 43, 48, 47)
        if facing == "down":
            return pygame.Rect(r.centerx - 24, r.bottom - 4, 48, 47)
        if facing == "left":
            return pygame.Rect(r.left - 43, r.centery - 24, 47, 48)
        return pygame.Rect(r.right - 4, r.centery - 24, 47, 48)

    def _player_attack(self) -> bool:
        """Start a six-frame sword swing; damage is resolved on the impact frame."""
        if self.player.attack_cooldown > 0 or self.player.dodge_timer > 0 or self.player.attack_timer > 0:
            return False
        self.player.attack_cooldown = ATTACK_COOLDOWN
        self.player.attack_timer = ATTACK_DURATION
        self.player.attack_elapsed = 0.0
        self.player.attack_facing = self.player.facing
        self.player.attack_hit_done = False
        self.player.attack_impact_timer = 0.0
        self.player.attack_impact_pos = None
        self.player.attack_impact_damage = 0
        return True

    def _resolve_player_attack(self) -> None:
        """Apply one hit at the visible swing's impact frame."""
        self.player.attack_hit_done = True
        attack_area = self._attack_rect(self.player.attack_facing)
        hit_enemy = None
        for enemy in self.enemies:
            if not enemy.alive or enemy.hit_cooldown > 0:
                continue
            if attack_area.colliderect(enemy.rect):
                hit_enemy = enemy
                break

        if hit_enemy is None:
            self._set_message("Sword missed. Face the enemy and close the distance.", 0.9)
            return

        damage = int(round(self.player.weapon_damage))
        hit_enemy.health = max(0.0, hit_enemy.health - damage)
        hit_enemy.hit_cooldown = 0.44
        self._set_enemy_state(hit_enemy, "HURT")
        # A small collision-checked recoil makes a successful hit feel physical.
        knockback = {"up": (0, -10), "down": (0, 10), "left": (-10, 0), "right": (10, 0)}
        kx, ky = knockback[self.player.attack_facing]
        candidate = hit_enemy.rect.move(kx, ky)
        if self._enemy_can_occupy(hit_enemy, candidate):
            hit_enemy.rect = candidate
        self.player.attack_impact_timer = 0.24
        self.player.attack_impact_pos = hit_enemy.rect.center
        self.player.attack_impact_damage = damage
        self._spawn_combat_particles(hit_enemy.rect.center, self.player.attack_facing)
        self._set_message(f"{hit_enemy.kind.upper()} hit for {damage} damage!", 1.2)
        if hit_enemy.health <= 0:
            self._defeat_enemy(hit_enemy)

    def _defeat_enemy(self, enemy: Enemy) -> None:
        if not enemy.alive:
            return
        enemy.alive = False
        if enemy.is_boss:
            enemy.death_timer = 0.0
            self._set_enemy_state(enemy, "DEATH")
            self._spawn_quest_burst(enemy.rect.center, (248, 194, 91), "VAULT GUARDIAN DEFEATED!", 1.8)
            self.quest.defeat_boss()
            self.player.gold += 180
            self.ai_path = []
            self.ai_path_index = 0
            self.ai_target_kind = "none"
            self.ai_target_enemy_id = None
            self._set_message("VAULT GUARDIAN DEFEATED! The final gate is now open. +180 Gold", 4.5)
        else:
            self.player.gold += 15
            self._set_message(f"{enemy.kind.title()} defeated! +15 Gold", 2.0)
            # A small chance-free drop keeps the first version predictable.
            drop = "energy_potion" if enemy.kind == "slime" else "health_potion"
            if self.player.inventory.add(drop, 1):
                self._set_message(f"{enemy.kind.title()} defeated! +15 Gold and {ITEM_INFO[drop]['label']}.", 2.4)

    def _start_dodge(self) -> bool:
        if self.player.dodge_cooldown > 0 or self.player.energy < 12 or self.player.dodge_timer > 0:
            return False
        self.player.energy = max(0.0, self.player.energy - 12.0)
        self.player.dodge_timer = 0.20
        self.player.dodge_cooldown = 1.15
        self.player.invulnerability_timer = max(self.player.invulnerability_timer, 0.34)
        self._set_message("DODGE! Briefly invulnerable.", 0.9)
        return True

    def _enemy_can_occupy(self, enemy: Enemy, rect: pygame.Rect) -> bool:
        left = (rect.left - MAP_X) // TILE
        right = (rect.right - 1 - MAP_X) // TILE
        top = (rect.top - MAP_Y) // TILE
        bottom = (rect.bottom - 1 - MAP_Y) // TILE
        for cy in range(int(top), int(bottom) + 1):
            for cx in range(int(left), int(right) + 1):
                if not (0 <= cx < MAP_WIDTH and 0 <= cy < MAP_HEIGHT):
                    return False
                if self.world_tiles[cy][cx] == "wall" or (cx, cy) in PILLAR_CELLS:
                    return False
        for chest in self.chests:
            if not chest.opened and rect.colliderect(chest.rect.inflate(2, 2)):
                return False
        for other in self.enemies:
            if other is enemy or not other.alive:
                continue
            if rect.colliderect(other.rect.inflate(2, 2)):
                return False
        return True

    def _update_boss(self, enemy: Enemy, dt: float) -> None:
        distance = math.dist(enemy.rect.center, self.player.rect.center)
        same_room = self._player_room_id() == enemy.room_id
        enemy.hit_cooldown = max(0.0, enemy.hit_cooldown - dt)
        enemy.attack_cooldown = max(0.0, enemy.attack_cooldown - dt)
        enemy.animation_elapsed += dt

        dx = self.player.rect.centerx - enemy.rect.centerx
        dy = self.player.rect.centery - enemy.rect.centery
        if abs(dx) > abs(dy):
            enemy.facing = "right" if dx >= 0 else "left"
            enemy.direction = 1 if dx >= 0 else -1
        else:
            enemy.facing = "down" if dy >= 0 else "up"

        # A successful player hit owns the boss animation briefly; this makes
        # the hurt pose visible instead of being overwritten by chase/wind-up.
        if enemy.hit_cooldown > 0.0:
            self._set_enemy_state(enemy, "HURT")
            return

        if not same_room:
            self._set_enemy_state(enemy, "DORMANT")
            return
        if distance > enemy.detection_range:
            self._set_enemy_state(enemy, "PATROL")
            return

        if enemy.recover_timer > 0.0:
            enemy.recover_timer = max(0.0, enemy.recover_timer - dt)
            self._set_enemy_state(enemy, "RECOVER")
            return

        if enemy.windup_timer > 0.0:
            self._set_enemy_state(enemy, "WINDUP")
            enemy.windup_timer = max(0.0, enemy.windup_timer - dt)
            if enemy.windup_timer <= 0.0:
                distance = math.dist(enemy.rect.center, self.player.rect.center)
                if distance <= 98.0:
                    hit = self._apply_damage(enemy.attack_damage, "VAULT GUARDIAN SLAM")
                    if hit:
                        self._spawn_quest_burst(self.player.rect.center, (216, 75, 77), "GUARDIAN SLAM!", 0.8)
                enemy.attack_cooldown = 1.85
                enemy.recover_timer = BOSS_RECOVERY_DURATION
                self._set_enemy_state(enemy, "RECOVER")
            return

        if distance <= 88.0 and enemy.attack_cooldown <= 0.0:
            enemy.windup_timer = BOSS_WINDUP_DURATION
            self._set_enemy_state(enemy, "WINDUP")
            self._set_message("VAULT GUARDIAN is winding up a heavy slam! Dodge with SHIFT.", 1.3)
            return

        self._set_enemy_state(enemy, "CHASE")
        length = math.hypot(dx, dy)
        if length > 2:
            step_x = int(round((dx / length) * enemy.chase_speed * dt))
            step_y = int(round((dy / length) * enemy.chase_speed * dt))
            candidate = enemy.rect.move(step_x, 0)
            if self._enemy_can_occupy(enemy, candidate):
                enemy.rect = candidate
            candidate = enemy.rect.move(0, step_y)
            if self._enemy_can_occupy(enemy, candidate):
                enemy.rect = candidate

    def _apply_damage(self, amount: float, source: str) -> bool:
        if self.player.damage_cooldown > 0 or self.player.invulnerability_timer > 0 or self.player.health <= 0:
            return False
        self.player.health = max(0.0, self.player.health - amount)
        self.player.damage_cooldown = 0.85
        self._set_message(f"{source}: -{int(amount)} HEALTH", 1.8)
        if self.player.health <= 0:
            self.game_over_reason = f"Defeated by {source.lower()}"
            self.state = "game_over"
        return True

    def _update_traps(self, dt: float) -> None:
        player_hitbox = self._player_hitbox()
        for trap in self.traps:
            overlapping = player_hitbox.colliderect(trap.rect)
            if trap.armed and overlapping:
                if self._apply_damage(trap.damage, "SPIKE TRAP"):
                    trap.armed = False
                    trap.rearm_timer = trap.rearm_delay
            elif not trap.armed and not overlapping:
                trap.rearm_timer = max(0.0, trap.rearm_timer - dt)
                if trap.rearm_timer <= 0:
                    trap.armed = True

    def _update_enemies(self, dt: float) -> None:
        player_cell = self._player_cell()
        player_room = cell_room(self.room_ids, player_cell)
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            if enemy.is_boss:
                self._update_boss(enemy, dt)
                continue

            enemy.hit_cooldown = max(0.0, enemy.hit_cooldown - dt)
            if enemy.hit_cooldown > 0.16:
                enemy.state = "HURT"
                continue
            if player_room == enemy.room_id:
                distance = math.dist(enemy.rect.center, self.player.rect.center)
                same_lane = abs(enemy.rect.centery - self.player.rect.centery) <= 68
                if distance <= enemy.detection_range and same_lane:
                    enemy.state = "CHASE"
                    speed = enemy.chase_speed
                    delta = self.player.rect.centerx - enemy.rect.centerx
                    if abs(delta) > 4:
                        enemy.direction = 1 if delta > 0 else -1
                else:
                    enemy.state = "PATROL"
                    speed = enemy.patrol_speed
            else:
                enemy.state = "PATROL"
                speed = enemy.patrol_speed

            dx = int(round(enemy.direction * speed * dt))
            candidate = enemy.rect.move(dx, 0)
            if candidate.left < enemy.patrol_min_x:
                candidate.left = enemy.patrol_min_x
                enemy.direction = 1
            elif candidate.left > enemy.patrol_max_x:
                candidate.left = enemy.patrol_max_x
                enemy.direction = -1

            if not candidate.inflate(5, 5).colliderect(self._player_hitbox()):
                enemy.rect = candidate
            if enemy.rect.inflate(13, 12).colliderect(self._player_hitbox()):
                self._apply_damage(enemy.attack_damage, f"{enemy.kind.upper()} ATTACK")

    def _update(self, dt: float) -> None:
        self.player.damage_cooldown = max(0.0, self.player.damage_cooldown - dt)
        self.player.attack_cooldown = max(0.0, self.player.attack_cooldown - dt)
        if self.player.attack_timer > 0.0:
            self.player.attack_elapsed = min(ATTACK_DURATION, self.player.attack_elapsed + dt)
            self.player.attack_timer = max(0.0, ATTACK_DURATION - self.player.attack_elapsed)
            if should_apply_attack_hit(self.player.attack_elapsed, self.player.attack_hit_done):
                self._resolve_player_attack()
        else:
            self.player.attack_timer = 0.0
        self.player.attack_impact_timer = max(0.0, self.player.attack_impact_timer - dt)
        self._update_combat_particles(dt)
        self._update_quest_bursts(dt)
        for enemy in self.enemies:
            if enemy.is_boss and not enemy.alive and enemy.death_timer >= 0.0:
                enemy.death_timer += dt
        self.player.dodge_cooldown = max(0.0, self.player.dodge_cooldown - dt)
        self.player.dodge_timer = max(0.0, self.player.dodge_timer - dt)
        self.player.invulnerability_timer = max(0.0, self.player.invulnerability_timer - dt)
        keys = pygame.key.get_pressed()
        dx = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])
        manual_moving = dx != 0 or dy != 0

        if self.ai_enabled and manual_moving:
            self._stop_ai("Manual movement detected. Player control resumed.")

        if self.player.dodge_timer > 0:
            dodge_dirs = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
            ddx, ddy = dodge_dirs[self.player.facing]
            self.player.moving = True
            self._move_player(ddx * 330.0 * dt, ddy * 330.0 * dt)
        elif self.player.attack_timer > 0:
            # Commit briefly to the swing so its anticipation, impact and recovery read clearly.
            self.player.moving = False
        elif self.ai_enabled:
            self.player.moving = self._update_ai_navigation(dt)
        else:
            self.player.moving = manual_moving
            if manual_moving and self.player.energy > 0:
                length = math.hypot(dx, dy)
                dx, dy = dx / length, dy / length
                self._move_player(dx * PLAYER_SPEED * dt, dy * PLAYER_SPEED * dt)
                self.player.energy = max(0.0, self.player.energy - 2.8 * dt)
                if abs(dx) > abs(dy):
                    self.player.facing = "right" if dx > 0 else "left"
                else:
                    self.player.facing = "down" if dy > 0 else "up"
            elif keys[pygame.K_r]:
                self.player.energy = min(100.0, self.player.energy + 22.0 * dt)
            else:
                self.player.energy = min(100.0, self.player.energy + 1.2 * dt)

        self._update_traps(dt)
        if self.state == "playing":
            self._update_enemies(dt)
        if self.message_timer > 0:
            self.message_timer = max(0.0, self.message_timer - dt)

    # ------------------------------------------------------------------
    # Rendering: map tiles and props
    # ------------------------------------------------------------------
    def _draw(self) -> None:
        self.screen.fill(COLORS["background"])
        if self.state == "menu":
            self._draw_menu()
        else:
            self._draw_game()
            if self.map_open and self.state == "playing":
                self._draw_quest_map_overlay()
            if self.state == "game_over":
                self._draw_end_overlay(False)
            elif self.state == "victory":
                self._draw_end_overlay(True)
        self._present_frame()

    def _present_frame(self) -> None:
        """Scale the logical game canvas into the available display area."""
        target_w, target_h = self.window.get_size()
        viewport = fit_viewport((SCREEN_WIDTH, SCREEN_HEIGHT), (target_w, target_h))
        self.window.fill(COLORS["background"])
        frame = pygame.transform.scale(self.screen, (viewport.width, viewport.height))
        self.window.blit(frame, (viewport.x, viewport.y))
        pygame.display.flip()

    def _toggle_fullscreen(self) -> None:
        """Toggle fullscreen/windowed display without changing game coordinates."""
        if self.fullscreen:
            self.fullscreen = False
            self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
            self._set_message("Windowed display", 1.5)
        else:
            info = pygame.display.Info()
            desktop = (int(info.current_w or SCREEN_WIDTH), int(info.current_h or SCREEN_HEIGHT))
            self.windowed_size = self.window.get_size()
            self.fullscreen = True
            self.window = pygame.display.set_mode(desktop, pygame.FULLSCREEN)
            self._set_message("Fullscreen display", 1.5)

    def _draw_menu(self) -> None:
        self._draw_header_title("THE LOST VAULT", "SHATTERED SEAL  |  A DARK FANTASY EXPEDITION")
        preview = pygame.Rect(120, 205, 1160, 430)
        pygame.draw.rect(self.screen, COLORS["panel"], preview, border_radius=16)
        self._draw_map(scale=0.66, offset=(preview.x + (preview.width - int(MAP_WIDTH * TILE * 0.66)) // 2, preview.y + 16), draw_labels=False)
        story = self.small_font.render("THE VAULT IS SHATTERED. THREE SEALS HOLD ITS GUARDIAN BOUND.", True, COLORS["muted"])
        self.screen.blit(story, story.get_rect(center=(SCREEN_WIDTH // 2, 660)))
        prompt = self.font.render("PRESS ENTER TO BEGIN THE EXPEDITION", True, COLORS["cream"])
        self.screen.blit(prompt, prompt.get_rect(center=(SCREEN_WIDTH // 2, 690)))
        mission = self.small_font.render("3 ANCIENT SEALS  |  3 RUNES  |  VAULT GUARDIAN  |  5 OPTIONAL TREASURE CACHES", True, COLORS["gold"])
        self.screen.blit(mission, mission.get_rect(center=(SCREEN_WIDTH // 2, 720)))
        hint = self.small_font.render("WASD: MOVE   SPACE: ATTACK   SHIFT: DODGE   E: INTERACT   G: INTELLIGENT AGENT", True, COLORS["muted"])
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, 750)))

    def _draw_header_title(self, title_text: str, subtitle_text: str) -> None:
        title = self.title_font.render(title_text, True, COLORS["cream"])
        subtitle = self.font.render(subtitle_text, True, COLORS["gold"])
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 92)))
        self.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 145)))

    def _draw_game(self) -> None:
        self._draw_header()
        self._draw_map()
        self._draw_room_accents()
        self._draw_wayfinding_markers()
        self._draw_world_objects()
        if self.ai_enabled and self.ai_show_path:
            self._draw_ai_path()
        self._draw_enemies()
        self._draw_player()
        self._draw_combat_particles()
        self._draw_quest_bursts()
        if self.debug_collision:
            self._draw_collision_debug()
        if self.hazard_debug:
            self._draw_hazard_debug()
        self._draw_hud()
        self._draw_message()
        if self.fuzzy_override:
            self._draw_fuzzy_panel()

    def _build_header_plate(self) -> pygame.Surface:
        """Build a crisp, ornamental dark-fantasy plaque behind the game heading."""
        plate = pygame.Surface((SCREEN_WIDTH, HEADER_SURFACE_HEIGHT), pygame.SRCALPHA)
        outer = pygame.Rect(HEADER_FRAME)
        # Layered metal/stone frame with a restrained bronze highlight.
        pygame.draw.rect(plate, (7, 8, 13, 210), outer.move(0, 3), border_radius=11)
        pygame.draw.rect(plate, (21, 19, 27, 255), outer, border_radius=10)
        pygame.draw.rect(plate, (126, 91, 52, 255), outer, 2, border_radius=10)
        inner = outer.inflate(-6, -6)
        pygame.draw.rect(plate, (39, 31, 38, 255), inner, border_radius=7)
        pygame.draw.rect(plate, (76, 66, 72, 255), inner, 1, border_radius=7)
        # Subtle inset bands suggest aged stone and dark hammered metal.
        pygame.draw.line(plate, (167, 122, 67, 180), (42, 12), (SCREEN_WIDTH - 42, 12), 1)
        pygame.draw.line(plate, (12, 12, 18, 220), (42, 97), (SCREEN_WIDTH - 42, 97), 2)
        pygame.draw.line(plate, (81, 65, 57, 170), (42, 99), (SCREEN_WIDTH - 42, 99), 1)
        # Small engraved dashes, rivets, and corner brackets make the banner feel framed.
        for x in range(126, SCREEN_WIDTH - 110, 44):
            pygame.draw.line(plate, (81, 68, 66, 90), (x, 15), (x + 14, 15), 1)
            pygame.draw.circle(plate, (151, 111, 65, 180), (x, 97), 1)
        for cx, cy, sx, sy in ((36, 14, 1, 1), (SCREEN_WIDTH - 36, 14, -1, 1),
                               (36, 97, 1, -1), (SCREEN_WIDTH - 36, 97, -1, -1)):
            pygame.draw.line(plate, (188, 143, 78), (cx, cy), (cx + sx * 17, cy), 2)
            pygame.draw.line(plate, (188, 143, 78), (cx, cy), (cx, cy + sy * 13), 2)
            pygame.draw.circle(plate, (222, 181, 105), (cx + sx * 4, cy + sy * 4), 2)

        # Heraldic medallion: three small seal-gems around an ancient central rune.
        center = (70, 52)
        pygame.draw.circle(plate, (13, 13, 20), (center[0] + 1, center[1] + 2), 31)
        pygame.draw.circle(plate, (72, 49, 36), center, 30)
        pygame.draw.circle(plate, (180, 133, 70), center, 27, 2)
        pygame.draw.circle(plate, (91, 75, 69), center, 22, 1)
        pygame.draw.polygon(plate, (157, 111, 57), [(70, 32), (87, 52), (70, 72), (53, 52)])
        pygame.draw.polygon(plate, (37, 29, 35), [(70, 36), (83, 52), (70, 68), (57, 52)])
        pygame.draw.line(plate, (220, 184, 111), (70, 40), (70, 64), 2)
        pygame.draw.line(plate, (220, 184, 111), (62, 52), (78, 52), 1)
        for pos, color in (((70, 28), (232, 125, 66)), ((49, 62), (83, 185, 220)), ((91, 62), (142, 190, 99))):
            pygame.draw.circle(plate, (20, 18, 24), pos, 5)
            pygame.draw.polygon(plate, color, [(pos[0], pos[1]-4), (pos[0]+4, pos[1]), (pos[0], pos[1]+4), (pos[0]-4, pos[1])])

        # Right-side seal tracker plaque; active state is drawn dynamically.
        tracker = pygame.Rect(HEADER_SEAL_PANEL)
        pygame.draw.rect(plate, (19, 19, 27), tracker, border_radius=7)
        pygame.draw.rect(plate, (104, 81, 57), tracker, 1, border_radius=7)
        pygame.draw.line(plate, (155, 112, 62), (1080, 38), (1338, 38), 1)
        # A recessed objective ribbon separates mission text from location metadata.
        ribbon = pygame.Rect(112, 77, 936, 18)
        pygame.draw.rect(plate, (25, 24, 31), ribbon, border_radius=5)
        pygame.draw.rect(plate, (96, 76, 53), ribbon, 1, border_radius=5)
        pygame.draw.line(plate, (218, 166, 82), (116, 81), (116, 91), 2)
        pygame.draw.polygon(plate, (232, 187, 83), [(122, 82), (126, 86), (122, 90), (118, 86)])
        return plate

    def _draw_header(self) -> None:
        """Render the game title and objective as an ornate, readable fantasy plaque."""
        self.screen.blit(self.header_plate, (0, 0))
        zone = self._current_zone_name()
        room_id = self._player_room_id()
        room_name = ROOM_BY_ID[room_id].name if room_id in ROOM_BY_ID else "CONNECTING PASSAGE"
        accent = ZONE_ACCENTS.get(
            "crystal" if zone == "CRYSTAL CAVERN" else "sanctuary" if zone == "FORGOTTEN SANCTUARY" else "ancient",
            ZONE_ACCENTS["ancient"],
        )

        # Title with a small shadow and gold hairline accent.
        title_shadow = self.header_title_font.render("THE LOST VAULT", True, (8, 8, 12))
        title = self.header_title_font.render("THE LOST VAULT", True, COLORS["cream"])
        self.screen.blit(title_shadow, (HEADER_TITLE_POS[0] + 2, HEADER_TITLE_POS[1] + 2))
        self.screen.blit(title, HEADER_TITLE_POS)
        brand = self.header_label_font.render("SHATTERED SEAL   /   DARK FANTASY EXPEDITION", True, COLORS["gold"])
        self.screen.blit(brand, HEADER_BRAND_POS)
        pygame.draw.line(self.screen, accent, (117, 56), (1005, 56), 2)
        pygame.draw.line(self.screen, (95, 78, 65), (117, 58), (1005, 58), 1)

        location_text = f"LEVEL 01   /   {zone}   /   {room_name}"
        location = self.header_meta_font.render(location_text, True, COLORS["cream"])
        self.screen.blit(location, HEADER_LOCATION_POS)

        # Three live seal badges; each changes from muted iron to its own rune color.
        seal_specs = (
            ("relic_1", "EMBER", RUNE_COLORS["ember"]),
            ("relic_3", "TIDE", RUNE_COLORS["tide"]),
            ("relic_7", "VERDANT", RUNE_COLORS["verdant"]),
        )
        for index, (seal_id, label, color) in enumerate(seal_specs):
            bx = 1080 + index * 86
            active = seal_id in self.quest.collected_seals
            border = color if active else (91, 88, 91)
            fill = (48, 38, 34) if active else (32, 32, 41)
            badge = pygame.Rect(bx, 46, 80, 31)
            pygame.draw.rect(self.screen, fill, badge, border_radius=5)
            pygame.draw.rect(self.screen, border, badge, 1, border_radius=5)
            gx, gy = bx + 13, 61
            pygame.draw.polygon(self.screen, (12, 13, 19), [(gx, gy-8), (gx+7, gy), (gx, gy+8), (gx-7, gy)])
            gem_color = color if active else (104, 101, 103)
            pygame.draw.polygon(self.screen, gem_color, [(gx, gy-6), (gx+5, gy), (gx, gy+6), (gx-5, gy)])
            seal_text = self.header_seal_font.render(label, True, COLORS["cream"] if active else COLORS["muted"])
            self.screen.blit(seal_text, (bx + 24, gy - seal_text.get_height() // 2))

        tracker_label = self.header_label_font.render("ANCIENT SEALS  /  RECOVERED", True, COLORS["gold"])
        self.screen.blit(tracker_label, (1082, 23))

        # Objective ribbon with a clear category tag and a dynamically shortened value.
        objective = self._main_objective_text()
        label = self.header_label_font.render("NEXT OBJECTIVE", True, (196, 169, 121))
        self.screen.blit(label, HEADER_OBJECTIVE_LABEL_POS)
        objective_font = self.header_objective_font
        objective = fit_text(objective, lambda value: objective_font.size(value)[0], HEADER_OBJECTIVE_MAX_WIDTH)
        objective_surface = objective_font.render(objective, True, COLORS["cream"])
        self.screen.blit(objective_surface, HEADER_OBJECTIVE_VALUE_POS)
        # Tiny rune marks finish the lower edge without competing with the text.
        for i in range(5):
            x = 1000 + i * 10
            pygame.draw.line(self.screen, (124, 89, 55), (x, 82), (x + 4, 87), 1)
            pygame.draw.line(self.screen, (124, 89, 55), (x + 4, 87), (x + 8, 82), 1)

    def _current_zone_name(self) -> str:
        x, y = self._player_cell()
        if 0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT:
            zone = self.zones[y][x]
        else:
            zone = "ancient"
        return {"ancient": "ANCIENT HALL", "crystal": "CRYSTAL CAVERN", "sanctuary": "FORGOTTEN SANCTUARY"}.get(zone, "DUNGEON")

    def _draw_map(self, scale: float = 1.0, offset: tuple[int, int] | None = None, draw_labels: bool = True) -> None:
        if offset is None:
            ox, oy, tile = MAP_X, MAP_Y, TILE
        else:
            ox, oy = offset
            tile = int(TILE * scale)
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                rect = pygame.Rect(ox + x * tile, oy + y * tile, tile, tile)
                tile_kind = self.world_tiles[y][x]
                zone = self.zones[y][x]
                # Every logical cell receives a ground texture; walls are then
                # rendered as raised architectural sprites above the floor.
                self._draw_floor_tile(rect, zone, tile_kind, x, y, scale)
                if tile_kind == "wall":
                    self._draw_wall_tile(rect, zone, scale, x, y)
        # Room names are shown in the header; the map stays free of text overlays.
        if draw_labels and scale == 1.0:
            pygame.draw.rect(self.screen, (12, 13, 20), pygame.Rect(ox, oy, MAP_PIXEL_W, MAP_PIXEL_H), 2)

    def _draw_room_accents(self) -> None:
        """Give every chamber a visual identity without changing walkability."""
        accents = {
            "start": ((163, 119, 62, 22), (214, 171, 94)),
            "treasure": ((177, 126, 52, 22), (224, 180, 91)),
            "monster": ((111, 39, 48, 38), (171, 75, 74)),
            "healing": ((48, 145, 185, 34), (110, 205, 227)),
            "exit": ((164, 119, 61, 26), (226, 188, 103)),
        }
        for room in ROOMS:
            ox, oy, width, height = room.bounds
            inner = pygame.Rect(
                MAP_X + (ox + 1) * TILE,
                MAP_Y + (oy + 1) * TILE,
                (width - 2) * TILE,
                (height - 2) * TILE,
            )
            fill, edge = accents.get(room.kind, ((0, 0, 0, 0), (90, 90, 100)))
            overlay = pygame.Surface(inner.size, pygame.SRCALPHA)
            overlay.fill(fill)
            self.screen.blit(overlay, inner.topleft)
            # Fine corner strokes create a chamber frame without covering the
            # floor texture or making the room look like a UI rectangle.
            length = 18
            for sx, sy, dx, dy in (
                (inner.left + 3, inner.top + 3, 1, 1),
                (inner.right - 4, inner.top + 3, -1, 1),
                (inner.left + 3, inner.bottom - 4, 1, -1),
                (inner.right - 4, inner.bottom - 4, -1, -1),
            ):
                pygame.draw.line(self.screen, edge, (sx, sy), (sx + dx * length, sy), 1)
                pygame.draw.line(self.screen, edge, (sx, sy), (sx, sy + dy * length), 1)
            if room.kind == "healing":
                glow = pygame.Surface(inner.size, pygame.SRCALPHA)
                pygame.draw.ellipse(glow, (82, 188, 221, 26), glow.get_rect().inflate(-22, -18))
                self.screen.blit(glow, inner.topleft)

    def _draw_floor_tile(self, rect: pygame.Rect, zone: str, kind: str, x: int, y: int, scale: float) -> None:
        asset_key = self.visual.floor_key(x, y, zone, kind)
        image = self.visual.image(asset_key)
        if image is not None:
            target_size = (rect.w, rect.h)
            scaled = self.visual.scaled(asset_key, target_size)
            if scaled is not None:
                self.screen.blit(scaled, rect.topleft)
            # Very subtle zone tint keeps the three areas distinguishable while
            # preserving the palette and texture of the original art.
            tint = {"crystal": (30, 105, 185, 66), "sanctuary": (68, 126, 42, 52)}.get(zone)
            if tint and scale >= 0.5:
                overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
                overlay.fill(tint)
                self.screen.blit(overlay, rect.topleft)
            if kind == "corridor" and (x + y) % 4 == 0 and scale >= 0.9:
                pygame.draw.line(self.screen, (75, 55, 46), (rect.x + 5, rect.centery), (rect.right - 5, rect.centery), 1)
            return

        # Procedural fallback if an optional asset folder is missing.
        base = ZONE_COLORS[zone]
        if kind == "corridor":
            base = tuple(max(0, c - 5) for c in base)
        pygame.draw.rect(self.screen, base, rect)
        edge = tuple(min(255, c + 10) for c in base)
        pygame.draw.line(self.screen, edge, rect.topleft, rect.topright, max(1, int(scale)))
        pygame.draw.line(self.screen, tuple(max(0, c - 12) for c in base), rect.bottomleft, rect.bottomright, max(1, int(scale)))
        if (x * 13 + y * 7) % 7 == 0:
            fleck = tuple(min(255, c + 15) for c in base)
            pygame.draw.rect(self.screen, fleck, (rect.x + int(8 * scale), rect.y + int(10 * scale), max(1, int(3 * scale)), max(1, int(2 * scale))))

    def _draw_wall_tile(self, rect: pygame.Rect, zone: str, scale: float, x: int, y: int) -> None:
        """Draw wall pieces according to their orientation and corner topology.

        The previous renderer repeated one horizontal wall-face sprite on every
        wall cell. This version uses the pack's corner pieces and rotates the
        face on vertical boundaries so rooms read as enclosed architecture.
        """
        def walkable(nx: int, ny: int) -> bool:
            return (0 <= nx < MAP_WIDTH and 0 <= ny < MAP_HEIGHT
                    and self.world_tiles[ny][nx] != "wall")

        up, down = walkable(x, y - 1), walkable(x, y + 1)
        left, right = walkable(x - 1, y), walkable(x + 1, y)
        nw, ne = walkable(x - 1, y - 1), walkable(x + 1, y - 1)
        sw, se = walkable(x - 1, y + 1), walkable(x + 1, y + 1)

        # Corner assets are intentionally used only when a diagonal room floor
        # meets two wall runs; corridor junctions keep a straight wall segment.
        corner_key = None
        if se and not (up or left or right or down):
            corner_key = "wall_corner_1"
        elif sw and not (up or left or right or down):
            corner_key = "wall_corner_2"
        elif ne and not (up or left or right or down):
            corner_key = "wall_corner_7"
        elif nw and not (up or left or right or down):
            corner_key = "wall_corner_8"

        if corner_key:
            image = self.visual.image(corner_key)
            if image is not None:
                corner_size = (max(1, int(image.get_width() * scale)), max(1, int(image.get_height() * scale)))
                self.visual.blit_bottom(self.screen, image, rect.centerx, rect.bottom + int(2 * scale), corner_size)
            else:
                corner_key = None

        if not corner_key:
            asset_key = self.visual.wall_key(x, y)
            image = self.visual.image(asset_key)
            if image is not None:
                # Face the open side of the wall: south is the source orientation.
                if (left or right) and not (up or down):
                    angle = 90 if right else -90
                    image = pygame.transform.rotate(image, angle)
                elif up and not down:
                    image = pygame.transform.rotate(image, 180)
                width = max(1, int(image.get_width() * scale))
                height = max(1, int(image.get_height() * scale))
                if image.get_size() != (width, height):
                    image = pygame.transform.scale(image, (width, height))
                self.visual.blit_bottom(self.screen, image, rect.centerx, rect.bottom + int(2 * scale))
            else:
                top = (91, 86, 88) if zone == "ancient" else (77, 91, 108) if zone == "crystal" else (84, 91, 76)
                face = (43, 44, 55) if zone == "ancient" else (38, 48, 63) if zone == "crystal" else (42, 49, 42)
                pygame.draw.rect(self.screen, (21, 22, 31), rect)
                pygame.draw.rect(self.screen, face, (rect.x, rect.y + int(6 * scale), rect.w, max(1, rect.h - int(6 * scale))))
                pygame.draw.rect(self.screen, top, (rect.x, rect.y, rect.w, max(2, int(9 * scale))))
                pygame.draw.line(self.screen, (24, 25, 34), (rect.x, rect.bottom - 2), (rect.right, rect.bottom - 2), max(1, int(2 * scale)))

        # Slight regional toning helps each zone feel different without
        # replacing the original sandstone palette.
        if scale >= 0.9 and zone in ("crystal", "sanctuary"):
            tint = (52, 116, 180, 24) if zone == "crystal" else (82, 126, 58, 20)
            overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
            overlay.fill(tint)
            self.screen.blit(overlay, rect.topleft)

    def _draw_world_objects(self) -> None:
        # Rugs are placed beneath the important interactables so each chamber
        # has a clear focal point instead of looking like a repeated corridor.
        rug = self.visual.image("floor_rug")
        if rug is not None:
            # One broad rug per treasure chamber, rather than one repetitive
            # rug per chest. This makes the pair of relics read as a display.
            for rx, ry in TREASURE_ROOM_RUG_CENTERS:
                self.visual.blit_center(
                    self.screen, rug,
                    (MAP_X + rx * TILE + TILE // 2, MAP_Y + ry * TILE + TILE // 2 + 8),
                    (136, 82),
                )
            self.visual.blit_center(
                self.screen, rug,
                (MAP_X + HEALING_CELL[0] * TILE + TILE // 2,
                 MAP_Y + HEALING_CELL[1] * TILE + TILE // 2 + 8),
                (112, 72),
            )

        # A narrow ceremonial runner makes the entrance read as a gateway.
        runner_top = self.visual.image("floor_runner_top")
        runner_mid = self.visual.image("floor_runner_mid")
        runner_bottom = self.visual.image("floor_runner_bottom")
        runner_cells = ENTRANCE_RUNNER_CELLS
        runner_images = (runner_top, runner_mid, runner_bottom)
        for cell, image in zip(runner_cells, runner_images):
            if image is not None:
                self.visual.blit_center(
                    self.screen, image,
                    (MAP_X + cell[0] * TILE + TILE // 2,
                     MAP_Y + cell[1] * TILE + TILE // 2),
                    (30, 48),
                )

        # Arched thresholds mark the transitions between chambers and zones.
        arch = self.visual.image("wall_arch")
        if arch is not None:
            for cell in ARCH_CELLS:
                self.visual.blit_bottom(
                    self.screen, arch,
                    MAP_X + cell[0] * TILE + TILE // 2,
                    MAP_Y + cell[1] * TILE + TILE // 2 + 10,
                )

        # Wall-mounted furnishings use different visual vocabulary per zone.
        for cell, asset_key in WALL_DECORATIONS:
            image = self.visual.image(asset_key)
            if image is not None:
                cx = MAP_X + cell[0] * TILE + TILE // 2
                bottom = MAP_Y + cell[1] * TILE + TILE - 1
                self.visual.blit_bottom(self.screen, image, cx, bottom)

        # Crystal Cavern has larger mineral clusters near the outer walls and
        # one accent near the sanctuary approach.
        for cell in CRYSTAL_CLUSTER_CELLS:
            self._draw_crystal_cluster(cell)
        # The lower zone has moss, roots and old remains, but not on every tile.
        for cell in MOSS_ACCENT_CELLS:
            self._draw_moss_accent(cell)

        # Pillars and rubble remain visual-only overlays aligned to the same
        # logical cells used by the collision and A* layers.
        for cell in PILLAR_CELLS:
            self._draw_pillar(self._center_rect(cell, 24, 32))
        for cell in RUBBLE_CELLS:
            self._draw_rubble(self._cell_rect(cell, inset=3))

        # Small floor props create room-specific stories without changing the
        # navigation graph (for example, abandoned research notes in the cavern).
        for cell, asset_key in FLOOR_DECORATIONS:
            image = self.visual.image(asset_key)
            if image is not None:
                cx = MAP_X + cell[0] * TILE + TILE // 2
                bottom = MAP_Y + cell[1] * TILE + TILE - 3
                self.visual.blit_bottom(self.screen, image, cx, bottom)

        # Torches are fewer and placed at architectural landmarks rather than
        # on every repeated wall segment.
        for cell in VISUAL_TORCH_CELLS:
            tx = MAP_X + cell[0] * TILE + TILE // 2
            ty = MAP_Y + cell[1] * TILE + TILE // 2
            self._draw_torch(tx, ty)

        # Floor hazards, chests and pickups are drawn after the room set dressing.
        for trap in self.traps:
            self._draw_trap(trap)
        for chest in self.chests:
            self._draw_chest(chest.rect, chest.opened, chest.objective_type)
        self._draw_rune_shrines()
        for pickup in self.pickups:
            if not pickup.collected:
                self._draw_world_item(pickup.item_id, pickup.rect)

        # Healing altar is larger and receives a soft cyan focal glow.
        altar = self._center_rect(HEALING_CELL, 36, 34)
        self._draw_altar(altar)
        self._draw_exit_gate()

    def _draw_crystal_cluster(self, cell: tuple[int, int]) -> None:
        cx = MAP_X + cell[0] * TILE + TILE // 2
        cy = MAP_Y + cell[1] * TILE + TILE // 2
        glow = pygame.Surface((48, 48), pygame.SRCALPHA)
        pygame.draw.circle(glow, (56, 174, 230, 34), (24, 24), 22)
        self.screen.blit(glow, (cx - 24, cy - 24))
        crystals = [
            ([(cx - 9, cy + 8), (cx - 7, cy - 8), (cx - 2, cy - 16), (cx + 1, cy + 8)], (55, 132, 190)),
            ([(cx - 1, cy + 9), (cx + 2, cy - 11), (cx + 8, cy - 19), (cx + 10, cy + 9)], (89, 192, 222)),
            ([(cx + 7, cy + 8), (cx + 10, cy - 3), (cx + 15, cy - 10), (cx + 16, cy + 8)], (83, 143, 205)),
        ]
        for points, color in crystals:
            pygame.draw.polygon(self.screen, (23, 42, 67), points)
            inner = [(px, py + 1) for px, py in points]
            pygame.draw.polygon(self.screen, color, inner)
            pygame.draw.line(self.screen, (181, 231, 246), points[1], points[2], 1)

    def _draw_moss_accent(self, cell: tuple[int, int]) -> None:
        cx = MAP_X + cell[0] * TILE + TILE // 2
        cy = MAP_Y + cell[1] * TILE + TILE // 2
        color_dark = (48, 82, 44)
        color_light = (101, 142, 69)
        pygame.draw.line(self.screen, color_dark, (cx - 9, cy + 7), (cx - 3, cy - 6), 2)
        pygame.draw.line(self.screen, color_dark, (cx - 3, cy - 1), (cx + 7, cy - 9), 2)
        pygame.draw.line(self.screen, color_dark, (cx - 4, cy + 2), (cx + 8, cy + 7), 2)
        pygame.draw.ellipse(self.screen, color_light, (cx - 11, cy - 6, 7, 5))
        pygame.draw.ellipse(self.screen, color_light, (cx + 3, cy - 11, 7, 5))
        pygame.draw.ellipse(self.screen, color_light, (cx + 4, cy + 4, 7, 5))

    def _draw_rubble(self, rect: pygame.Rect) -> None:
        image = self.visual.image("furn_rubble")
        if image is not None:
            self.visual.blit_bottom(self.screen, image, rect.centerx, rect.bottom + 3)
            return
        cx, cy = rect.center
        pygame.draw.polygon(self.screen, (90, 87, 91), [(cx - 9, cy + 5), (cx - 5, cy - 5), (cx + 1, cy - 2), (cx + 7, cy + 6)])
        pygame.draw.polygon(self.screen, (125, 117, 113), [(cx - 4, cy + 5), (cx + 1, cy - 8), (cx + 8, cy - 2), (cx + 9, cy + 6)])

    def _draw_pillar(self, rect: pygame.Rect) -> None:
        image = self.visual.image("wall_pillar")
        if image is not None:
            self.visual.blit_bottom(self.screen, image, rect.centerx, rect.bottom + 5)
            return
        pygame.draw.ellipse(self.screen, (23, 24, 31), (rect.x - 3, rect.bottom - 4, rect.w + 7, 9))
        pygame.draw.rect(self.screen, (91, 87, 91), rect)
        pygame.draw.rect(self.screen, (142, 130, 122), (rect.x + 2, rect.y, rect.w - 4, 5))
        pygame.draw.rect(self.screen, (57, 58, 70), (rect.x + 4, rect.y + 6, rect.w - 8, rect.h - 10))
        pygame.draw.rect(self.screen, (37, 38, 49), rect, 2)

    def _draw_torch(self, x: int, y: int) -> None:
        flicker = int(2 * math.sin(self.torch_phase * 10) + math.sin(self.torch_phase * 17))
        glow_radius = 20 + flicker
        glow = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(glow, (245, 139, 56, 20), (glow_radius, glow_radius), glow_radius)
        pygame.draw.circle(glow, (255, 184, 91, 27), (glow_radius, glow_radius), max(5, glow_radius // 2))
        self.screen.blit(glow, (x - glow_radius, y - glow_radius))

        torch_frames = [self.visual.frame("lights", f"torch_{i}") for i in range(4)]
        torch_frames = [frame for frame in torch_frames if frame is not None]
        if torch_frames:
            frame = torch_frames[int(self.animation_time * 8) % len(torch_frames)]
            self.visual.blit_center(self.screen, frame, (x, y - 2), (36, 36))
            return
        pygame.draw.rect(self.screen, (105, 67, 42), (x - 3, y - 3, 6, 10))
        pygame.draw.polygon(self.screen, (243, 146 + flicker, 54), [(x, y - 11), (x - 5, y - 2), (x, y + 1), (x + 5, y - 2)])
        pygame.draw.polygon(self.screen, (255, 222, 133), [(x, y - 8), (x - 2, y - 2), (x + 2, y - 2)])

    def _draw_trap(self, trap: Trap) -> None:
        r = trap.rect
        pygame.draw.rect(self.screen, (35, 34, 43), r.inflate(7, 6), border_radius=3)
        pygame.draw.rect(self.screen, (105, 65, 66) if trap.armed else (69, 71, 81), r, border_radius=2)
        if trap.armed:
            for i in range(3):
                sx = r.x + 3 + i * 6
                pygame.draw.polygon(self.screen, (196, 199, 207), [(sx, r.bottom - 2), (sx + 3, r.y + 2), (sx + 6, r.bottom - 2)])
        else:
            pygame.draw.line(self.screen, (130, 135, 145), r.midleft, r.midright, 2)

    def _draw_chest(self, rect: pygame.Rect, opened: bool, objective_type: str = "cache") -> None:
        if objective_type == "seal" and not opened:
            glow = pygame.Surface((64, 54), pygame.SRCALPHA)
            pygame.draw.ellipse(glow, (232, 178, 79, 42), (3, 5, 58, 42))
            self.screen.blit(glow, (rect.centerx - 32, rect.centery - 25))
        asset_key = "furn_chest_open" if opened else "furn_chest"
        image = self.visual.image(asset_key)
        if image is not None:
            self.visual.blit_bottom(self.screen, image, rect.centerx, rect.bottom + 3, (42, 35))
            if objective_type == "seal" and not opened:
                pygame.draw.circle(self.screen, (248, 207, 107), (rect.centerx, rect.y + 6), 4)
            return
        pygame.draw.ellipse(self.screen, (25, 23, 28), (rect.x - 3, rect.bottom - 1, rect.w + 6, 7))
        if opened:
            pygame.draw.rect(self.screen, (101, 61, 36), (rect.x, rect.y + 7, rect.w, rect.h - 7))
            pygame.draw.polygon(self.screen, (150, 97, 48), [(rect.x + 2, rect.y + 7), (rect.x + 5, rect.y - 4), (rect.right - 3, rect.y - 4), (rect.right - 1, rect.y + 7)])
            pygame.draw.rect(self.screen, COLORS["gold"], (rect.x + 3, rect.y + 11, rect.w - 6, 3))
        else:
            pygame.draw.rect(self.screen, (112, 67, 38), rect)
            pygame.draw.rect(self.screen, (163, 108, 53), (rect.x, rect.y, rect.w, 7))
            pygame.draw.rect(self.screen, (224, 181, 78), (rect.centerx - 2, rect.y + 7, 4, 9))
        pygame.draw.rect(self.screen, (43, 34, 32), rect, 1)

    def _draw_world_item(self, item_id: str, rect: pygame.Rect) -> None:
        color = ITEM_INFO[item_id]["color"]
        pygame.draw.ellipse(self.screen, (25, 24, 31), (rect.x - 3, rect.bottom - 2, rect.w + 6, 7))
        if item_id == "health_potion":
            image = self.visual.frame("items", "potion_red")
            if image is not None:
                self.visual.blit_bottom(self.screen, image, rect.centerx, rect.bottom + 1, (28, 28))
                return
        if item_id in ("health_potion", "energy_potion"):
            pygame.draw.rect(self.screen, (196, 206, 217), (rect.x + 6, rect.y, 7, 5))
            pygame.draw.rect(self.screen, color, (rect.x + 3, rect.y + 5, 13, 17), border_radius=3)
            pygame.draw.rect(self.screen, (242, 239, 225), (rect.x + 5, rect.y + 8, 3, 6))
        else:
            pygame.draw.polygon(self.screen, color, [(rect.centerx, rect.y), (rect.right, rect.centery), (rect.centerx, rect.bottom), (rect.x, rect.centery)])

    def _draw_rune_shrines(self) -> None:
        for index, (rune_id, rune_name, cell) in enumerate(RUNE_SHRINES):
            center = (MAP_X + cell[0] * TILE + TILE // 2, MAP_Y + cell[1] * TILE + TILE // 2)
            active = index < self.quest.rune_progress or self.quest.puzzle_solved
            color = RUNE_COLORS[rune_id] if active else (100, 104, 119)
            pulse = int(3 * math.sin(self.torch_phase * 3.0 + index))
            glow = pygame.Surface((54, 54), pygame.SRCALPHA)
            alpha = 62 if active else 22
            pygame.draw.circle(glow, (*color, alpha), (27, 27), 20 + pulse)
            self.screen.blit(glow, (center[0] - 27, center[1] - 27))
            base = pygame.Rect(center[0] - 12, center[1] + 1, 24, 10)
            pygame.draw.ellipse(self.screen, (25, 24, 31), base.inflate(8, 4))
            pygame.draw.rect(self.screen, (76, 79, 92), base, border_radius=3)
            pygame.draw.rect(self.screen, color, base.inflate(-7, -5), border_radius=2)
            rune_points = [(center[0], center[1] - 14), (center[0] + 8, center[1] - 2), (center[0], center[1] + 7), (center[0] - 8, center[1] - 2)]
            pygame.draw.polygon(self.screen, color, rune_points)
            pygame.draw.polygon(self.screen, (235, 239, 230), rune_points, 1)
            label = self.tiny_font.render(rune_id.upper(), True, color)
            self.screen.blit(label, label.get_rect(center=(center[0], center[1] - 25)))

    def _draw_altar(self, rect: pygame.Rect) -> None:
        pulse = int(2 * math.sin(self.torch_phase * 3))
        glow = pygame.Surface((72, 72), pygame.SRCALPHA)
        pygame.draw.circle(glow, (88, 174, 214, 34), (36, 36), 31 + pulse)
        self.screen.blit(glow, (rect.centerx - 36, rect.centery - 36))
        table = self.visual.image("furn_table")
        book = self.visual.image("furn_book_candle")
        if table is not None:
            self.visual.blit_bottom(self.screen, table, rect.centerx, rect.bottom + 6, (68, 40))
        else:
            pygame.draw.ellipse(self.screen, (34, 43, 59), rect.inflate(9, 7))
            pygame.draw.rect(self.screen, (93, 111, 124), (rect.x + 3, rect.y + 11, rect.w - 6, rect.h - 11))
        if book is not None:
            self.visual.blit_bottom(self.screen, book, rect.centerx, rect.y + 20, (44, 38))
        pygame.draw.polygon(self.screen, (115, 204, 225), [(rect.centerx, rect.y - 4), (rect.centerx + 6, rect.y + 7), (rect.centerx, rect.y + 13), (rect.centerx - 6, rect.y + 7)])

    def _draw_exit_gate(self) -> None:
        rect = self._cell_rect(EXIT_CELL, inset=1)
        unlocked = self.quest.can_exit
        arch = self.visual.image("wall_arch")
        stairs = self.visual.image("wall_stairs")
        if arch is not None:
            self.visual.blit_bottom(self.screen, arch, rect.centerx, rect.bottom + 2, (54, 48))
        if stairs is not None:
            self.visual.blit_bottom(self.screen, stairs, rect.centerx, rect.bottom + 18, (46, 32))
        # A recessed gate, framed by the supplied stone arch assets.
        pygame.draw.ellipse(self.screen, (18, 17, 24), (rect.x - 3, rect.bottom - 8, rect.w + 6, 12))
        gate = pygame.Rect(rect.x + 7, rect.y + 4, rect.w - 14, rect.h - 5)
        pygame.draw.rect(self.screen, (28, 27, 35), gate, border_radius=7)
        pygame.draw.rect(self.screen, (190, 153, 88) if unlocked else (101, 83, 73), gate, 2, border_radius=7)
        if unlocked:
            pulse = int(12 * (0.5 + 0.5 * math.sin(self.torch_phase * 2.4)))
            glow = pygame.Surface((64, 64), pygame.SRCALPHA)
            pygame.draw.ellipse(glow, (246, 193, 82, 35 + pulse), (5, 4, 54, 56))
            self.screen.blit(glow, (rect.centerx - 32, rect.centery - 32))
            pygame.draw.ellipse(self.screen, (239, 194, 93), gate.inflate(-8, -7), 2)
        else:
            pygame.draw.line(self.screen, (172, 68, 65), (gate.left + 4, gate.top + 5), (gate.right - 4, gate.bottom - 5), 2)
            pygame.draw.line(self.screen, (172, 68, 65), (gate.right - 4, gate.top + 5), (gate.left + 4, gate.bottom - 5), 2)

    # ------------------------------------------------------------------
    # Rendering: characters, debug, HUD
    # ------------------------------------------------------------------
    def _draw_enemies(self) -> None:
        for enemy in self.enemies:
            boss_death_playing = (
                enemy.is_boss and not enemy.alive
                and 0.0 <= enemy.death_timer < BOSS_DEATH_DURATION
            )
            if not enemy.alive and not boss_death_playing:
                continue

            r = enemy.rect
            sprite_name = "slime" if enemy.kind in ("goblin", "slime") else "zombie"
            if enemy.is_boss:
                action = boss_animation_action(enemy.state, dead=boss_death_playing)
                direction = enemy.facing
                frames = self.visual.animation(sprite_name, action, direction)
                if not frames:
                    frames = self.visual.animation(sprite_name, "idle", direction)

                # The Guardian is deliberately larger than ordinary enemies and
                # receives its own pulsing aura, directional animation and boss bar.
                pulse = 0.5 + 0.5 * math.sin(self.animation_time * 3.2)
                aura_size = 116 + int(10 * pulse)
                aura = pygame.Surface((aura_size, aura_size), pygame.SRCALPHA)
                aura_color = (185, 46, 68, int(30 + 30 * pulse))
                pygame.draw.ellipse(aura, aura_color, (5, 5, aura_size - 10, aura_size - 10))
                self.screen.blit(aura, aura.get_rect(center=r.center))

                if frames:
                    if boss_death_playing:
                        frame_index = min(len(frames) - 1, int(enemy.death_timer / BOSS_DEATH_DURATION * len(frames)))
                    else:
                        frame_index = boss_frame_index(
                            action, enemy.animation_elapsed, len(frames),
                            windup_remaining=enemy.windup_timer if action == "attack" else None,
                        )
                    frame = frames[frame_index].copy()
                    if boss_death_playing:
                        frame.set_alpha(int(255 * max(0.0, 1.0 - enemy.death_timer / BOSS_DEATH_DURATION)))
                    self.visual.blit_bottom(self.screen, frame, r.centerx, r.bottom + 8, (96, 104))
                else:
                    pygame.draw.ellipse(self.screen, (85, 38, 50), r.inflate(42, 38))
                    pygame.draw.ellipse(self.screen, (180, 66, 78), r.inflate(22, 20))

                if enemy.alive:
                    bar = pygame.Rect(r.centerx - 54, r.top - 21, 108, 8)
                    pygame.draw.rect(self.screen, (24, 20, 29), bar, border_radius=4)
                    fill = bar.copy()
                    fill.width = int(bar.width * max(0.0, enemy.health) / max(1.0, enemy.max_health))
                    if fill.width:
                        pygame.draw.rect(self.screen, (198, 55, 76), fill, border_radius=4)
                    pygame.draw.rect(self.screen, (237, 180, 120), bar, 1, border_radius=4)
                    name = self.tiny_font.render("VAULT GUARDIAN", True, (255, 207, 137))
                    self.screen.blit(name, name.get_rect(center=(r.centerx, r.top - 34)))
                    if enemy.state == "WINDUP":
                        warning_radius = 34 + int(10 * pulse)
                        pygame.draw.circle(self.screen, (247, 84, 78), r.center, warning_radius, 2)
                        pygame.draw.circle(self.screen, (255, 183, 112), r.center, warning_radius - 8, 1)
                continue

            if enemy.hit_cooldown > 0.12:
                action = "hurt"
            else:
                action = "attack" if enemy.state == "CHASE" else "walk"
            direction = "right" if enemy.direction >= 0 else "left"
            frames = self.visual.animation(sprite_name, action, direction)
            if not frames:
                frames = self.visual.animation(sprite_name, "idle", direction)
            if frames:
                frame = frames[int(self.animation_time * (8 if enemy.state == "CHASE" else 6)) % len(frames)]
                self.visual.blit_bottom(self.screen, frame, r.centerx, r.bottom + 4, (46, 46))
            else:
                body, head, accent = (39, 92, 57), (83, 159, 86), (230, 204, 115)
                if enemy.kind not in ("goblin", "slime"):
                    body, head, accent = (75, 78, 95), (160, 164, 173), (231, 87, 82)
                pygame.draw.ellipse(self.screen, (24, 23, 30), (r.x - 3, r.bottom - 3, r.w + 6, 8))
                pygame.draw.rect(self.screen, body, (r.x + 3, r.y + 11, r.w - 6, r.h - 11))
                pygame.draw.rect(self.screen, head, (r.x + 4, r.y + 4, r.w - 8, 13))
                pygame.draw.circle(self.screen, accent, (r.x + 8, r.y + 11), 2)
                pygame.draw.circle(self.screen, accent, (r.right - 8, r.y + 11), 2)
            if enemy.state == "CHASE":
                pygame.draw.circle(self.screen, COLORS["red"], (r.centerx, r.y - 4), 3)

    def _draw_player(self) -> None:
        r = self.player.rect
        pygame.draw.ellipse(self.screen, (22, 20, 25), (r.centerx - 19, r.bottom - 6, 38, 12))

        if self.player.damage_cooldown > 0.45:
            action = "hurt"
        elif self.player.attack_timer > 0:
            action = "attack"
        else:
            action = "walk" if self.player.moving else "idle"

        direction = self.player.attack_facing if action == "attack" else self.player.facing
        frames = self.visual.animation("knight", action, direction)
        if not frames and action in ("hurt", "attack"):
            frames = self.visual.animation("knight", "idle", direction)

        draw_x = r.centerx
        draw_bottom = r.bottom + 5
        if action == "attack":
            # Small forward commitment makes the swing feel physical without changing hitboxes.
            lunge = max(0.0, min(1.0, (self.player.attack_elapsed - 0.20) / 0.12))
            lunge *= max(0.0, 1.0 - (self.player.attack_elapsed - 0.33) / 0.15)
            recoil = max(0.0, min(1.0, (self.player.attack_elapsed - 0.39) / 0.13))
            lunge -= 0.28 * recoil
            vectors = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
            vx, vy = vectors[direction]
            draw_x += int(vx * 4 * lunge)
            draw_bottom += int(vy * 4 * lunge)

        if frames:
            if action == "attack":
                frame_index = animation_frame_index(self.player.attack_elapsed, len(frames))
            else:
                speed = 9 if action == "walk" else 5
                frame_index = int(self.animation_time * speed) % len(frames)
            frame = frames[frame_index]
            self.visual.blit_bottom(self.screen, frame, draw_x, draw_bottom, (66, 70))
        else:
            pygame.draw.rect(self.screen, (89, 33, 42), (r.x + 1, r.y + 11, r.w - 2, r.h - 11))
            pygame.draw.polygon(self.screen, (155, 48, 56), [(r.x + 2, r.y + 12), (r.centerx, r.y + 6), (r.right - 2, r.y + 12), (r.right - 1, r.bottom - 2), (r.x + 1, r.bottom - 2)])
            pygame.draw.rect(self.screen, (207, 165, 119), (r.x + 6, r.y + 2, 10, 12))
            pygame.draw.rect(self.screen, (77, 43, 37), (r.x + 5, r.y, 12, 5))
            pygame.draw.rect(self.screen, (49, 47, 57), (r.x + 3, r.bottom - 6, 7, 6))
            pygame.draw.rect(self.screen, (49, 47, 57), (r.right - 10, r.bottom - 6, 7, 6))

        if self.player.attack_timer > 0:
            self._draw_sword_trail()
            phase_text = attack_phase(self.player.attack_elapsed)
            if phase_text in ("SWING", "IMPACT"):
                phase = self.tiny_font.render(phase_text, True, (255, 225, 155))
                self.screen.blit(phase, phase.get_rect(center=(r.centerx, r.top - 8)))
        if self.player.attack_impact_timer > 0 and self.player.attack_impact_pos:
            self._draw_attack_impact()
        if self.player.dodge_timer > 0:
            pygame.draw.ellipse(self.screen, (122, 203, 239), r.inflate(22, 14), 2)

    def _draw_sword_trail(self) -> None:
        progress = slash_progress(self.player.attack_elapsed)
        if progress <= 0.0:
            return
        facing = self.player.attack_facing
        angles = {"right": 0.0, "down": math.pi / 2, "left": math.pi, "up": -math.pi / 2}
        base = angles[facing]
        center_x, center_y = self.player.rect.center
        direction = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[facing]
        center_x += direction[0] * 13
        center_y += direction[1] * 13
        start_angle = base - 1.18 + 0.18 * (1.0 - progress)
        end_angle = base + 0.22 + 0.96 * progress
        point_count = max(4, int(20 * progress))
        points = []
        for i in range(point_count + 1):
            t = i / max(1, point_count)
            angle = start_angle + (end_angle - start_angle) * t
            radius = 42 + 5 * math.sin(t * math.pi)
            points.append((int(center_x + math.cos(angle) * radius), int(center_y + math.sin(angle) * radius)))
        if len(points) >= 2:
            # Warm outer trail plus a bright inner edge gives the sword a readable pixel-art impact.
            pygame.draw.lines(self.screen, (82, 48, 28), False, points, 10)
            pygame.draw.lines(self.screen, (222, 151, 66), False, points, 7)
            pygame.draw.lines(self.screen, (255, 231, 166), False, points, 3)
            tip = points[-1]
            pygame.draw.circle(self.screen, (255, 245, 207), tip, 4)
            for offset in (-5, 5):
                pygame.draw.line(self.screen, (255, 214, 133), (tip[0] + offset, tip[1] - 4), (tip[0] + offset * 2, tip[1] + 4), 2)

    def _draw_attack_impact(self) -> None:
        cx, cy = self.player.attack_impact_pos
        progress = max(0.0, min(1.0, self.player.attack_impact_timer / 0.20))
        radius = int(13 + (1.0 - progress) * 13)
        color = (255, 222, 137)
        pygame.draw.circle(self.screen, color, (cx, cy), radius, 2)
        pygame.draw.circle(self.screen, (255, 246, 211), (cx, cy), max(3, radius // 2), 1)
        for angle in range(0, 360, 30):
            radians = math.radians(angle)
            inner = radius + (2 if angle % 60 else 5)
            outer = radius + (8 if angle % 60 else 13)
            x1 = cx + int(math.cos(radians) * inner)
            y1 = cy + int(math.sin(radians) * inner)
            x2 = cx + int(math.cos(radians) * outer)
            y2 = cy + int(math.sin(radians) * outer)
            pygame.draw.line(self.screen, color, (x1, y1), (x2, y2), 2)
        damage_label = self.small_font.render(f"-{self.player.attack_impact_damage}", True, (255, 238, 190))
        self.screen.blit(damage_label, damage_label.get_rect(center=(cx, cy - radius - 10)))

    def _spawn_combat_particles(self, position: tuple[int, int], facing: str) -> None:
        """Spawn a small deterministic burst on a confirmed sword impact."""
        cx, cy = position
        forward = {"up": -math.pi / 2, "down": math.pi / 2, "left": math.pi, "right": 0.0}[facing]
        spread = (-0.95, -0.62, -0.30, 0.0, 0.30, 0.62, 0.95)
        palette = ((255, 240, 190), (255, 205, 111), (236, 151, 65))
        for index, offset in enumerate(spread):
            angle = forward + offset
            speed = 78.0 + (index % 3) * 24.0
            self.combat_particles.append({
                "x": float(cx), "y": float(cy),
                "vx": math.cos(angle) * speed,
                "vy": math.sin(angle) * speed,
                "life": 0.22 + (index % 2) * 0.05,
                "max_life": 0.27,
                "color": palette[index % len(palette)],
            })

    def _update_combat_particles(self, dt: float) -> None:
        alive: list[dict[str, float | tuple[int, int, int]]] = []
        for particle in self.combat_particles:
            particle["x"] = float(particle["x"]) + float(particle["vx"]) * dt
            particle["y"] = float(particle["y"]) + float(particle["vy"]) * dt
            particle["vx"] = float(particle["vx"]) * max(0.0, 1.0 - 4.5 * dt)
            particle["vy"] = float(particle["vy"]) * max(0.0, 1.0 - 4.5 * dt)
            particle["life"] = float(particle["life"]) - dt
            if float(particle["life"]) > 0.0:
                alive.append(particle)
        self.combat_particles = alive

    def _draw_combat_particles(self) -> None:
        for particle in self.combat_particles:
            life = float(particle["life"])
            max_life = max(0.001, float(particle["max_life"]))
            scale = max(0.0, min(1.0, life / max_life))
            radius = max(1, int(3 * scale))
            x, y = int(float(particle["x"])), int(float(particle["y"]))
            color = particle["color"]
            points = [(x, y - radius), (x + radius, y), (x, y + radius), (x - radius, y)]
            pygame.draw.polygon(self.screen, color, points)

    def _draw_quest_bursts(self) -> None:
        """Draw expanding rune/treasure rings and floating quest callouts."""
        for burst in self.quest_bursts:
            progress = burst.progress
            alpha = burst_alpha(progress)
            cx, cy = burst.position
            radius = burst_ring_radius(progress)
            size = radius * 2 + 20
            effect = pygame.Surface((size, size), pygame.SRCALPHA)
            center = (size // 2, size // 2)
            pygame.draw.circle(effect, (*burst.color, alpha), center, radius, 3)
            inner_radius = max(3, int(radius * 0.56))
            pygame.draw.circle(effect, (255, 244, 202, int(alpha * 0.72)), center, inner_radius, 1)
            for index in range(12):
                angle = math.tau * index / 12.0 + progress * 0.55
                inner = radius * 0.68
                outer = radius * (0.82 + 0.10 * math.sin(progress * 7 + index))
                start = (int(center[0] + math.cos(angle) * inner), int(center[1] + math.sin(angle) * inner))
                end = (int(center[0] + math.cos(angle) * outer), int(center[1] + math.sin(angle) * outer))
                pygame.draw.line(effect, (*burst.color, alpha), start, end, 2)
            self.screen.blit(effect, effect.get_rect(center=(cx, cy)))

            label = self.small_font.render(burst.label, True, (255, 237, 190))
            label.set_alpha(alpha)
            lift = int(28 * progress)
            label_rect = label.get_rect(center=(cx, cy - radius // 2 - lift - 16))
            backing = pygame.Surface((label_rect.width + 16, label_rect.height + 8), pygame.SRCALPHA)
            pygame.draw.rect(backing, (18, 17, 24, int(alpha * 0.72)), backing.get_rect(), border_radius=5)
            self.screen.blit(backing, (label_rect.x - 8, label_rect.y - 4))
            self.screen.blit(label, label_rect)

    def _draw_ai_path(self) -> None:
        if not self.ai_path:
            return
        points = [
            (MAP_X + x * TILE + TILE // 2, MAP_Y + y * TILE + TILE // 2)
            for x, y in self.ai_path[max(0, self.ai_path_index - 1):]
        ]
        if len(points) >= 2:
            pygame.draw.lines(self.screen, (70, 213, 226), False, points, 4)
        for index, point in enumerate(points):
            color = (244, 207, 111) if index == len(points) - 1 else (75, 205, 220)
            pygame.draw.circle(self.screen, color, point, 5 if index == len(points) - 1 else 3)

    def _draw_collision_debug(self) -> None:
        # Show blocked grid cells, solid props, and player hitbox.
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                if self.world_tiles[y][x] == "wall" or (x, y) in PILLAR_CELLS:
                    pygame.draw.rect(self.screen, (214, 71, 71), self._cell_rect((x, y), 1), 1)
        for chest in self.chests:
            if not chest.opened:
                pygame.draw.rect(self.screen, (214, 71, 71), chest.rect, 2)
        pygame.draw.rect(self.screen, (73, 230, 132), self._player_hitbox(), 2)

    def _draw_hazard_debug(self) -> None:
        for trap in self.traps:
            pygame.draw.rect(self.screen, (240, 76, 68) if trap.armed else (130, 135, 145), trap.rect, 2)
        for enemy in self.enemies:
            detect = pygame.Rect(0, 0, int(enemy.detection_range * 2), int(enemy.detection_range * 2))
            detect.center = enemy.rect.center
            pygame.draw.ellipse(self.screen, (220, 78, 75), detect, 1)
            pygame.draw.rect(self.screen, (245, 183, 69), enemy.rect, 2)

    def _main_objective_text(self) -> str:
        return objective_text(
            self.quest.seal_count,
            self.quest.rune_progress,
            self.quest.puzzle_solved,
            self.quest.boss_defeated,
        )

    def _draw_wayfinding_markers(self) -> None:
        """Draw small gold direction chevrons only at the main-route junctions."""
        for cell, direction, _label in WAYFINDING_MARKERS:
            cx = MAP_X + cell[0] * TILE + TILE // 2
            cy = MAP_Y + cell[1] * TILE + TILE // 2
            color = (238, 190, 93)
            # Small brass floor medallions make the intended route readable
            # without drawing a permanent A* line across the entire dungeon.
            pygame.draw.circle(self.screen, (28, 25, 28), (cx + 1, cy + 2), 10)
            pygame.draw.circle(self.screen, (112, 82, 43), (cx, cy), 9)
            pygame.draw.circle(self.screen, (205, 157, 74), (cx, cy), 8, 1)
            if direction == "east":
                pts = [(cx - 4, cy - 6), (cx + 5, cy), (cx - 4, cy + 6)]
            elif direction == "west":
                pts = [(cx + 4, cy - 6), (cx - 5, cy), (cx + 4, cy + 6)]
            elif direction == "south":
                pts = [(cx - 6, cy - 4), (cx, cy + 5), (cx + 6, cy - 4)]
            else:
                pts = [(cx - 6, cy + 4), (cx, cy - 5), (cx + 6, cy + 4)]
            pygame.draw.polygon(self.screen, (58, 39, 22), [(x + 1, y + 1) for x, y in pts])
            pygame.draw.lines(self.screen, color, False, pts, 3)

    def _draw_quest_map_overlay(self) -> None:
        """Show a compact, readable expedition map with the main route and objectives."""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 10, 17, 226))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(64, 54, SCREEN_WIDTH - 128, SCREEN_HEIGHT - 108)
        pygame.draw.rect(self.screen, (27, 31, 45), panel, border_radius=16)
        pygame.draw.rect(self.screen, (104, 113, 135), panel, 2, border_radius=16)
        title = self.title_font.render("EXPEDITION MAP", True, COLORS["cream"])
        subtitle = self.small_font.render("FOLLOW THE GOLD ROUTE THROUGH THE THREE DUNGEON ZONES", True, COLORS["gold"])
        self.screen.blit(title, (panel.x + 34, panel.y + 18))
        self.screen.blit(subtitle, (panel.x + 36, panel.y + 74))

        cell = 25
        gx, gy = panel.x + 38, panel.y + 130
        for yy in range(MAP_HEIGHT):
            for xx in range(MAP_WIDTH):
                kind = self.world_tiles[yy][xx]
                zone = self.zones[yy][xx]
                if kind == "wall":
                    color = (38, 42, 54)
                elif kind == "corridor":
                    color = (122, 92, 52)
                else:
                    color = {"ancient": (105, 75, 61), "crystal": (54, 86, 112), "sanctuary": (67, 91, 62)}.get(zone, (75, 78, 89))
                tile_rect = pygame.Rect(gx + xx * cell, gy + yy * cell, cell - 1, cell - 1)
                pygame.draw.rect(self.screen, color, tile_rect)

        # Trace the single serpentine main route so its direction is immediately clear.
        route_points = [(gx + x * cell + cell // 2, gy + y * cell + cell // 2) for x, y in MAIN_ROUTE_CELLS]
        if len(route_points) > 1:
            pygame.draw.lines(self.screen, (232, 184, 89), False, route_points, 4)
            for index in range(2, len(route_points) - 1, 5):
                px, py = route_points[index]
                pygame.draw.circle(self.screen, (255, 228, 151), (px, py), 3)

        # Chamber labels.
        for room in ROOMS:
            rx, ry = room.center
            label = ROOM_SHORT_NAMES.get(room.room_id, room.name)
            surface = self.tiny_font.render(label, True, (245, 230, 195))
            self.screen.blit(surface, surface.get_rect(center=(gx + rx * cell + cell // 2, gy + ry * cell + cell // 2)))

        # Objective markers and current player location.
        def marker(pos: tuple[int, int], color: tuple[int, int, int], label: str, radius: int = 7) -> None:
            px, py = gx + pos[0] * cell + cell // 2, gy + pos[1] * cell + cell // 2
            pygame.draw.circle(self.screen, (16, 19, 26), (px, py), radius + 2)
            pygame.draw.circle(self.screen, color, (px, py), radius)
            text = self.tiny_font.render(label, True, COLORS["cream"])
            self.screen.blit(text, (px + 9, py - text.get_height() // 2))

        marker(START_CELL, (78, 205, 134), "START")
        for chest_id, name, pos in TREASURES:
            if chest_id in SEAL_TREASURE_IDS:
                label = {"relic_1": "S1", "relic_3": "S2", "relic_7": "S3"}[chest_id]
                color = (238, 185, 75)
            else:
                label = chest_id.upper().replace("RELIC_", "C")
                color = (99, 181, 230)
            chest = next((item for item in self.chests if item.chest_id == chest_id), None)
            if chest is None or not chest.opened:
                marker(pos, color, label, 6)
        rune_colors = {"ember": (236, 118, 66), "tide": (76, 187, 222), "verdant": (130, 191, 95)}
        for index, (rune_id, _name, pos) in enumerate(RUNE_SHRINES, start=1):
            if not self.quest.puzzle_solved:
                marker(pos, rune_colors[rune_id], f"R{index}", 6)
        if self.boss_spawned and not self.quest.boss_defeated:
            marker(BOSS_CELL, (205, 67, 84), "BOSS", 8)
        marker(HEALING_CELL, (84, 192, 218), "HEAL", 6)
        marker(EXIT_APPROACH_CELL, (225, 213, 171), "EXIT", 6)
        marker(self._player_cell(), (248, 248, 244), "YOU", 7)

        # Right-side legend and mission order.
        lx = gx + MAP_WIDTH * cell + 42
        ly = gy + 4
        self._hud_card(pygame.Rect(lx, ly, 390, 208), "MAP LEGEND")
        legend = (
            ((78, 205, 134), "START / YOU"),
            ((238, 185, 75), "S1–S3  ANCIENT SEALS"),
            ((99, 181, 230), "C1–C5  OPTIONAL CACHES"),
            ((236, 118, 66), "R1  EMBER RUNE"),
            ((76, 187, 222), "R2  TIDE RUNE / SANCTUARY"),
            ((130, 191, 95), "R3  VERDANT RUNE"),
            ((205, 67, 84), "VAULT GUARDIAN"),
        )
        for index, (color, label) in enumerate(legend):
            yy = ly + 39 + index * 23
            pygame.draw.circle(self.screen, color, (lx + 20, yy + 6), 6)
            self.screen.blit(self.tiny_font.render(label, True, COLORS["cream"]), (lx + 36, yy))

        quest_y = ly + 224
        quest_rect = pygame.Rect(lx, quest_y, 390, 235)
        self._hud_card(quest_rect, "MAIN QUEST ROUTE")
        route_lines = (
            "1. START → ANCIENT HALL",
            "2. TREASURY → GUARDIAN OUTPOST",
            "3. FOLLOW THE TURN DOWN TO CRYSTAL CAVERN",
            "4. CROSS SANCTUARY → CRYSTAL VAULT",
            "5. TURN DOWN TO FORGOTTEN SANCTUARY",
            "6. COLLECT VERDANT SEAL → FINAL GATE",
            "7. ACTIVATE RUNES: EMBER → TIDE → VERDANT",
            "8. DEFEAT GUARDIAN → EXIT",
        )
        for index, line in enumerate(route_lines):
            self.screen.blit(self.tiny_font.render(line, True, COLORS["cream"]), (lx + 14, quest_y + 34 + index * 21))
        hint = self.small_font.render("PRESS M TO CLOSE MAP", True, COLORS["gold"])
        self.screen.blit(hint, (lx + 14, quest_y + 205))

    def _draw_hud(self) -> None:
        """Render the right-side HUD as an ornate ancient expedition panel."""
        panel = pygame.Rect(PANEL_X, PANEL_Y, PANEL_W, PANEL_H)
        self._draw_hud_outer_frame(panel)
        x = panel.x + 18
        width = panel.width - 36

        # Header plaque: crest, title, subtitle, and a compact status indicator.
        plaque = pygame.Rect(panel.x + 9, panel.y + 7, panel.width - 18, 37)
        self._draw_hud_plaque(plaque)
        self._draw_hud_crest((plaque.x + 19, plaque.centery))
        title_text = "EXPEDITION STATUS" if self.hud_tab == "expedition" else "AI INTELLIGENCE"
        title = self.font.render(title_text, True, (246, 231, 197))
        self.screen.blit(title, (plaque.x + 43, plaque.y + 4))
        subtitle = self.tiny_font.render("FIELD JOURNAL  /  THE FORGOTTEN DEPTHS", True, (173, 151, 119))
        self.screen.blit(subtitle, (plaque.x + 44, plaque.y + 23))
        live_color = COLORS["green"] if self.ai_enabled else (177, 151, 112)
        pygame.draw.circle(self.screen, live_color, (plaque.right - 112, plaque.centery), 4)
        tab_hint = self.tiny_font.render("TAB VIEW  ·  F11", True, (190, 177, 151))
        self.screen.blit(tab_hint, (plaque.right - tab_hint.get_width() - 10, plaque.y + 13))

        tab_y = panel.y + 43
        self._hud_tab_button(pygame.Rect(x, tab_y, 232, 30), "EXPEDITION", self.hud_tab == "expedition")
        self._hud_tab_button(pygame.Rect(x + 238, tab_y, width - 238, 30), "AI TELEMETRY", self.hud_tab == "ai")

        if self.hud_tab == "expedition":
            self._draw_hud_expedition(x, panel.y + 84, width)
        else:
            self._draw_hud_ai(x, panel.y + 84, width)

    def _draw_hud_outer_frame(self, rect: pygame.Rect) -> None:
        """Layered cut-corner stone and bronze frame around the whole HUD."""
        def cut_points(r: pygame.Rect, cut: int) -> list[tuple[int, int]]:
            return [(r.x + cut, r.y), (r.right - cut, r.y), (r.right, r.y + cut),
                    (r.right, r.bottom - cut), (r.right - cut, r.bottom),
                    (r.x + cut, r.bottom), (r.x, r.bottom - cut), (r.x, r.y + cut)]

        pygame.draw.polygon(self.screen, HUD_PALETTE["frame_shadow"], cut_points(rect.move(0, 4), 14))
        pygame.draw.polygon(self.screen, HUD_PALETTE["frame_base"], cut_points(rect, 14))
        pygame.draw.polygon(self.screen, HUD_PALETTE["frame_bronze"], cut_points(rect, 14), 3)
        inner = rect.inflate(-7, -7)
        pygame.draw.polygon(self.screen, HUD_PALETTE["frame_inner"], cut_points(inner, 11), 1)
        surface = inner.inflate(-5, -5)
        pygame.draw.polygon(self.screen, HUD_PALETTE["panel_surface"], cut_points(surface, 9))
        # Engraved side rails and rivets give the panel a crafted, not flat, edge.
        for rail_x in (rect.x + 7, rect.right - 8):
            pygame.draw.line(self.screen, (91, 69, 53), (rail_x, rect.y + 25), (rail_x, rect.bottom - 26), 1)
            for yy in range(rect.y + 78, rect.bottom - 34, 74):
                pygame.draw.polygon(self.screen, (157, 116, 65),
                                    [(rail_x, yy - 4), (rail_x + 3, yy), (rail_x, yy + 4), (rail_x - 3, yy)])
        # Small corner brackets and warm metal pins.
        for cx, cy, sx, sy in ((rect.x + 13, rect.y + 14, 1, 1),
                               (rect.right - 13, rect.y + 14, -1, 1),
                               (rect.x + 13, rect.bottom - 14, 1, -1),
                               (rect.right - 13, rect.bottom - 14, -1, -1)):
            pygame.draw.line(self.screen, (205, 157, 83), (cx, cy), (cx + sx * 12, cy), 2)
            pygame.draw.line(self.screen, (205, 157, 83), (cx, cy), (cx, cy + sy * 10), 2)
            pygame.draw.circle(self.screen, (230, 190, 116), (cx, cy), 2)

    def _draw_hud_plaque(self, rect: pygame.Rect) -> None:
        pygame.draw.rect(self.screen, (17, 18, 27), rect.move(0, 2), border_radius=7)
        pygame.draw.rect(self.screen, (47, 38, 39), rect, border_radius=7)
        pygame.draw.rect(self.screen, (145, 105, 61), rect, 1, border_radius=7)
        inset = rect.inflate(-4, -4)
        pygame.draw.rect(self.screen, (37, 34, 42), inset, 1, border_radius=5)
        pygame.draw.line(self.screen, (191, 145, 78), (rect.x + 40, rect.bottom - 3), (rect.right - 12, rect.bottom - 3), 1)
        for px in (rect.x + 7, rect.right - 7):
            pygame.draw.circle(self.screen, (202, 160, 91), (px, rect.centery), 2)

    def _draw_hud_crest(self, center: tuple[int, int]) -> None:
        """Small three-seal crest, drawn as geometry so it is font-independent."""
        cx, cy = center
        pygame.draw.circle(self.screen, (12, 13, 20), (cx + 1, cy + 2), 13)
        pygame.draw.circle(self.screen, (92, 65, 43), center, 12)
        pygame.draw.circle(self.screen, (202, 157, 82), center, 11, 1)
        pygame.draw.polygon(self.screen, (47, 35, 34),
                            [(cx, cy - 8), (cx + 8, cy), (cx, cy + 8), (cx - 8, cy)])
        for pos, color in (((cx, cy - 5), RUNE_COLORS["ember"]),
                           ((cx - 5, cy + 3), RUNE_COLORS["tide"]),
                           ((cx + 5, cy + 3), RUNE_COLORS["verdant"])):
            pygame.draw.polygon(self.screen, color,
                                [(pos[0], pos[1] - 2), (pos[0] + 2, pos[1]),
                                 (pos[0], pos[1] + 2), (pos[0] - 2, pos[1])])

    def _draw_hud_corner_detail(self, rect: pygame.Rect, color: tuple[int, int, int]) -> None:
        """Tiny engraved corner brackets used on cards and inventory slots."""
        length = 7
        corners = ((rect.x + 4, rect.y + 4, 1, 1),
                   (rect.right - 4, rect.y + 4, -1, 1),
                   (rect.x + 4, rect.bottom - 4, 1, -1),
                   (rect.right - 4, rect.bottom - 4, -1, -1))
        for cx, cy, sx, sy in corners:
            pygame.draw.line(self.screen, color, (cx, cy), (cx + sx * length, cy), 1)
            pygame.draw.line(self.screen, color, (cx, cy), (cx, cy + sy * length), 1)

    def _hud_card(self, rect: pygame.Rect, title: str | None = None, accent: tuple[int, int, int] | None = None) -> None:
        """Draw a recessed stone card with a bronze title rail and corner engraving."""
        pygame.draw.rect(self.screen, (10, 11, 17), rect.move(0, 2), border_radius=9)
        pygame.draw.rect(self.screen, (32, 34, 45), rect, border_radius=9)
        border_color = (116, 86, 57) if accent is None else accent
        pygame.draw.rect(self.screen, border_color, rect, 1, border_radius=9)
        inner = rect.inflate(-4, -4)
        pygame.draw.rect(self.screen, HUD_PALETTE["card_surface"], inner, border_radius=7)
        pygame.draw.rect(self.screen, (65, 69, 82), inner, 1, border_radius=7)
        # Header strip is intentionally restrained so content remains readable.
        header = pygame.Rect(rect.x + 7, rect.y + 6, rect.width - 14, 22)
        pygame.draw.rect(self.screen, HUD_PALETTE["card_header"], header, border_radius=5)
        pygame.draw.line(self.screen, (111, 83, 54), (header.x + 8, header.bottom - 1),
                         (header.right - 8, header.bottom - 1), 1)
        if accent:
            pygame.draw.rect(self.screen, accent, pygame.Rect(rect.x + 1, rect.y + 11, 3, rect.height - 22), border_radius=2)
            pygame.draw.circle(self.screen, accent, (header.x + 8, header.centery), 3)
        else:
            pygame.draw.circle(self.screen, (195, 151, 82), (header.x + 8, header.centery), 2)
        if title:
            self._label(title, rect.x + 19, rect.y + 9, COLORS["gold"])
        self._draw_hud_corner_detail(rect, (135, 105, 69))
        pygame.draw.circle(self.screen, (173, 128, 71), (rect.right - 9, rect.y + 12), 1)

    def _hud_tab_button(self, rect: pygame.Rect, label: str, active: bool) -> None:
        fill = (68, 53, 39) if active else (25, 30, 43)
        border = (225, 180, 91) if active else (79, 79, 91)
        pygame.draw.rect(self.screen, (11, 12, 19), rect.move(0, 2), border_radius=6)
        pygame.draw.rect(self.screen, fill, rect, border_radius=6)
        pygame.draw.rect(self.screen, border, rect, 2 if active else 1, border_radius=6)
        inner = rect.inflate(-5, -5)
        pygame.draw.rect(self.screen, (91, 68, 43) if active else (43, 47, 61), inner, 1, border_radius=4)
        if active:
            pygame.draw.line(self.screen, (250, 216, 148), (rect.x + 12, rect.y + 3), (rect.right - 12, rect.y + 3), 1)
        # Small pictogram at the left edge of the tab.
        icon_center = (rect.x + 16, rect.centery)
        if label == "EXPEDITION":
            pygame.draw.polygon(self.screen, (231, 184, 94) if active else (126, 132, 147),
                                [(icon_center[0], icon_center[1] - 6), (icon_center[0] + 5, icon_center[1]),
                                 (icon_center[0], icon_center[1] + 6), (icon_center[0] - 5, icon_center[1])])
        else:
            pygame.draw.circle(self.screen, (181, 143, 210) if active else (126, 132, 147), icon_center, 5, 1)
            pygame.draw.line(self.screen, (181, 143, 210) if active else (126, 132, 147),
                             (icon_center[0] - 3, icon_center[1]), (icon_center[0] + 3, icon_center[1]), 1)
        text = self.small_font.render(label, True, COLORS["cream"] if active else COLORS["muted"])
        text_rect = text.get_rect(center=(rect.centerx + 7, rect.centery))
        self.screen.blit(text, text_rect)

    def _draw_seal_icon(self, center: tuple[int, int], color: tuple[int, int, int], active: bool) -> None:
        """Draw an ornate seal medallion, avoiding font-dependent rune glyphs."""
        cx, cy = center
        outer = (cx, cy - 9), (cx + 8, cy), (cx, cy + 9), (cx - 8, cy)
        pygame.draw.circle(self.screen, (13, 14, 20), center, 12)
        pygame.draw.circle(self.screen, (99, 75, 51), center, 11, 1)
        pygame.draw.circle(self.screen, (202, 156, 83) if active else (88, 91, 104), center, 9, 1)
        if active:
            glow = pygame.Surface((30, 30), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*color, 50), (15, 15), 13)
            self.screen.blit(glow, (cx - 15, cy - 15))
            pygame.draw.polygon(self.screen, color, outer)
            pygame.draw.polygon(self.screen, (255, 242, 204), outer, 1)
            pygame.draw.line(self.screen, (255, 248, 221), (cx, cy - 5), (cx, cy + 5), 1)
            pygame.draw.line(self.screen, (255, 248, 221), (cx - 4, cy), (cx + 4, cy), 1)
        else:
            pygame.draw.polygon(self.screen, (104, 101, 99), outer, 1)
            pygame.draw.circle(self.screen, color, center, 2, 1)

    def _draw_minimap(self, rect: pygame.Rect) -> None:
        self._hud_card(rect, "MINIMAP  ·  N TOGGLE")
        if not self.minimap_visible:
            hidden = self.tiny_font.render("HIDDEN", True, COLORS["muted"])
            self.screen.blit(hidden, hidden.get_rect(center=(rect.centerx, rect.y + 65)))
            return

        # A smaller inset map leaves a clear title rail and a compact legend.
        cell_size = MINIMAP_CELL_SIZE
        origin, (map_width, map_height) = minimap_geometry(rect.x, rect.y, rect.width, MAP_WIDTH, MAP_HEIGHT)
        for row in range(MAP_HEIGHT):
            for col in range(MAP_WIDTH):
                tile_kind = self.world_tiles[row][col]
                zone = self.zones[row][col]
                color = minimap_tile_color(tile_kind, zone)
                cell_x, cell_y = minimap_cell_origin(origin, cell_size, col, row)
                pygame.draw.rect(self.screen, color, (cell_x, cell_y, cell_size, cell_size))

        # Unopened objectives remain visible; opened ones fade out of the map.
        for chest in self.chests:
            if chest.opened:
                continue
            color = minimap_marker_color("seal" if chest.objective_type == "seal" else "cache")
            px, py = minimap_cell_origin(origin, cell_size, *chest.cell)
            pygame.draw.rect(self.screen, color, (px, py, cell_size, cell_size))

        for rune_id, _name, cell in RUNE_SHRINES:
            if self.quest.puzzle_solved:
                continue
            px, py = minimap_cell_origin(origin, cell_size, *cell)
            pygame.draw.rect(self.screen, RUNE_COLORS[rune_id], (px, py, cell_size, cell_size))

        for cell, marker in ((HEALING_CELL, "healing"), (EXIT_CELL, "exit")):
            px, py = minimap_cell_origin(origin, cell_size, *cell)
            pygame.draw.rect(self.screen, minimap_marker_color(marker), (px, py, cell_size, cell_size))
        if self.boss_spawned and not self.quest.boss_defeated:
            px, py = minimap_cell_origin(origin, cell_size, *BOSS_CELL)
            pygame.draw.rect(self.screen, minimap_marker_color("boss"), (px, py, cell_size, cell_size))

        player_cell = self._player_cell()
        px, py = minimap_cell_origin(origin, cell_size, *player_cell)
        pygame.draw.rect(self.screen, (17, 18, 25), (px - 1, py - 1, cell_size + 2, cell_size + 2))
        pygame.draw.rect(self.screen, minimap_marker_color("player"), (px, py, cell_size, cell_size))
        pygame.draw.rect(self.screen, (115, 126, 151), (origin[0] - 2, origin[1] - 2, map_width + 4, map_height + 4), 1)
        legend_y = rect.bottom - 13
        legend_items = (("YOU", minimap_marker_color("player")),
                        ("SEAL", minimap_marker_color("seal")),
                        ("EXIT", minimap_marker_color("exit")))
        legend_x = rect.x + 9
        for label_text, marker in legend_items:
            pygame.draw.rect(self.screen, marker, (legend_x, legend_y + 2, 4, 4))
            text = self.hud_micro_font.render(label_text, True, (190, 184, 171))
            self.screen.blit(text, (legend_x + 6, legend_y))
            legend_x += 49

    def _draw_hud_expedition(self, x: int, top: int, width: int) -> None:
        # Character status card.
        status = pygame.Rect(x, top, width, 112)
        self._hud_card(status, "CHARACTER STATUS")
        self._bar_compact("HEALTH", self.player.health, COLORS["red"], x + 13, top + 32, width - 26)
        self._bar_compact("ENERGY", self.player.energy, COLORS["blue"], x + 13, top + 72, width - 26)

        # Quest progress card: seals, optional caches, rune trial, boss state.
        qy = top + 121
        quest = pygame.Rect(x, qy, width, 139)
        self._hud_card(quest, "MAIN QUEST  ·  SHATTERED SEALS")
        chip_y = qy + 34
        chip_w = (width - 38) // 3
        seal_names = ("EMBER", "TIDE", "VERDANT")
        seal_ids = ("relic_1", "relic_3", "relic_7")
        for index, (seal_name, seal_id) in enumerate(zip(seal_names, seal_ids)):
            chip = pygame.Rect(x + 13 + index * (chip_w + 6), chip_y, chip_w, 28)
            active = seal_id in self.quest.collected_seals
            pygame.draw.rect(self.screen, (13, 14, 20), chip.move(0, 2), border_radius=6)
            pygame.draw.rect(self.screen, (73, 54, 39) if active else (24, 29, 42), chip, border_radius=6)
            pygame.draw.rect(self.screen, COLORS["gold"] if active else (83, 78, 78), chip, 1, border_radius=6)
            pygame.draw.rect(self.screen, (119, 88, 55) if active else (52, 57, 71), chip.inflate(-4, -4), 1, border_radius=4)
            seal_color = (RUNE_COLORS["ember"], RUNE_COLORS["tide"], RUNE_COLORS["verdant"])[index]
            self._draw_seal_icon((chip.x + 15, chip.centery), seal_color, active)
            label = self.tiny_font.render(seal_name, True, COLORS["gold"] if active else COLORS["muted"])
            label_rect = label.get_rect(center=(chip.centerx + 7, chip.centery))
            self.screen.blit(label, label_rect)
        cache_text = self.small_font.render(f"OPTIONAL CACHES  {self.quest.cache_count}/5", True, COLORS["cream"])
        gold_text = self.small_font.render(f"GOLD  {self.player.gold}", True, COLORS["gold"])
        self.screen.blit(cache_text, (x + 13, qy + 69))
        self.screen.blit(gold_text, (x + width - gold_text.get_width() - 13, qy + 69))
        rune_text = f"RUNE TRIAL  {self.quest.rune_progress}/3"
        rune_state = "SOLVED" if self.quest.puzzle_solved else f"NEXT: {(self.quest.next_rune or 'NONE').upper()}"
        self.screen.blit(self.small_font.render(rune_text, True, COLORS["muted"]), (x + 13, qy + 99))
        rune_color = COLORS["green"] if self.quest.puzzle_solved else COLORS["gold"]
        rune_label = self.small_font.render(rune_state, True, rune_color)
        self.screen.blit(rune_label, (x + width - rune_label.get_width() - 13, qy + 99))
        boss_status = "GUARDIAN DEFEATED" if self.quest.boss_defeated else "GUARDIAN AWAKENED" if self.quest.boss_spawned else "GUARDIAN SEALED"
        boss_color = COLORS["green"] if self.quest.boss_defeated else COLORS["red"] if self.quest.boss_spawned else COLORS["muted"]
        boss_label = self.tiny_font.render(boss_status, True, boss_color)
        self.screen.blit(boss_label, (x + 13, qy + 121))

        # Inventory card with less cramped slots and clear item labels.
        iy = qy + 148
        inv = pygame.Rect(x, iy, width, 133)
        self._hud_card(inv, "INVENTORY  ·  1–6 SELECT  /  Q USE")
        slot_w, slot_h, gap = (width - 38) // 3, 38, 6
        for index, item_id in enumerate(ITEM_ORDER):
            col, row = index % 3, index // 3
            slot = pygame.Rect(x + 13 + col * (slot_w + gap), iy + 34 + row * 44, slot_w, slot_h)
            count = self.player.inventory.count(item_id)
            selected = index == self.player.selected_slot
            pygame.draw.rect(self.screen, (11, 12, 18), slot.move(0, 2), border_radius=6)
            pygame.draw.rect(self.screen, (52, 45, 43) if selected else ((42, 43, 54) if count else (25, 29, 42)), slot, border_radius=6)
            pygame.draw.rect(self.screen, COLORS["gold"] if selected else ((113, 83, 55) if count else (69, 75, 91)), slot, 2 if selected else 1, border_radius=6)
            inner_slot = slot.inflate(-5, -5)
            pygame.draw.rect(self.screen, (71, 57, 45) if selected else (47, 51, 65), inner_slot, 1, border_radius=4)
            self._draw_hud_corner_detail(slot, (207, 166, 91) if selected else (99, 88, 75))
            if selected:
                pygame.draw.polygon(self.screen, (245, 207, 128),
                                    [(slot.centerx, slot.y + 2), (slot.centerx + 4, slot.y + 6),
                                     (slot.centerx, slot.y + 10), (slot.centerx - 4, slot.y + 6)])
            if count:
                self._draw_inventory_icon(item_id, slot.x + 8, slot.y + 8)
                label = self.tiny_font.render(f"{ITEM_INFO[item_id]['label']} x{count}", True, COLORS["cream"])
                self.screen.blit(label, (slot.x + 32, slot.y + 12))
            else:
                empty = self.tiny_font.render(f"{index + 1}  EMPTY", True, (112, 119, 135))
                self.screen.blit(empty, empty.get_rect(center=slot.center))

        # Encounter card shows only the local room and threat, not the full telemetry dump.
        ey = iy + 142
        encounter = pygame.Rect(x, ey, width, 78)
        self._hud_card(encounter, "CURRENT AREA")
        room_id = self._player_room_id()
        room_name = ROOM_BY_ID[room_id].name if room_id in ROOM_BY_ID else "CONNECTING PASSAGE"
        zone = self._current_zone_name()
        # Location medallion and two-line room identity.
        pygame.draw.circle(self.screen, (76, 57, 42), (x + 22, ey + 47), 11)
        pygame.draw.circle(self.screen, (188, 143, 77), (x + 22, ey + 47), 10, 1)
        pygame.draw.polygon(self.screen, (224, 183, 105),
                            [(x + 22, ey + 41), (x + 27, ey + 47), (x + 22, ey + 53), (x + 17, ey + 47)])
        room_surface = self.small_font.render(f"{zone}  /  {room_name}", True, COLORS["cream"])
        self.screen.blit(room_surface, (x + 42, ey + 31))
        active_enemies = [e for e in self.enemies if e.room_id == room_id and e.alive]
        threat_text = "NO ACTIVE THREAT" if not active_enemies else "THREAT: " + ", ".join(e.kind.upper() for e in active_enemies[:2])
        threat_color = COLORS["red"] if active_enemies else COLORS["green"]
        threat_surface = self.tiny_font.render(threat_text[:55], True, threat_color)
        threat_pill = pygame.Rect(x + 42, ey + 52, min(width - 55, threat_surface.get_width() + 18), 17)
        pygame.draw.rect(self.screen, (22, 27, 36), threat_pill, border_radius=5)
        pygame.draw.rect(self.screen, threat_color, threat_pill, 1, border_radius=5)
        self.screen.blit(threat_surface, (threat_pill.x + 8, threat_pill.y + 2))

        # Compact controls plus minimap share the footer row. The minimap
        # stays inside the HUD and never obscures the playable dungeon.
        cy = ey + 87
        controls_width = 300
        controls = pygame.Rect(x, cy, controls_width, 105)
        minimap = pygame.Rect(x + controls_width + 8, cy, width - controls_width - 8, 105)
        self._hud_card(controls, "CONTROLS")
        lines = (
            ("WASD", "MOVE", "SPACE", "ATTACK"),
            ("SHIFT", "DODGE", "E", "INTERACT"),
            ("1-6", "ITEM", "Q", "USE"),
            ("G/X", "AI", "N/M", "MAP"),
        )
        for row, line in enumerate(lines):
            yy = cy + 32 + row * 18
            self._key_hint(line[0], line[1], x + 13, yy)
            self._key_hint(line[2], line[3], x + 154, yy)
        self._draw_minimap(minimap)

    def _draw_hud_ai(self, x: int, top: int, width: int) -> None:
        agent_card = pygame.Rect(x, top, width, 78)
        self._hud_card(agent_card, "INTELLIGENT AGENT", COLORS["green"] if self.ai_enabled else None)
        state_text = "ACTIVE" if self.ai_enabled else "MANUAL CONTROL"
        state_color = COLORS["green"] if self.ai_enabled else COLORS["muted"]
        self.screen.blit(self.font.render(state_text, True, state_color), (x + 13, top + 34))
        action = self.small_font.render(self.ai_action_status, True, COLORS["cream"])
        self.screen.blit(action, (x + width - action.get_width() - 13, top + 39))

        target_y = top + 87
        target = pygame.Rect(x, target_y, width, 94)
        self._hud_card(target, "A* NAVIGATION")
        self.screen.blit(self.small_font.render(f"TARGET  {self.ai_target_name or 'NONE'}", True, COLORS["cream"]), (x + 13, target_y + 33))
        self.screen.blit(self.small_font.render(f"PATH COST  {self.ai_path_cost:.1f}     NODES  {self.ai_expanded_nodes}", True, COLORS["muted"]), (x + 13, target_y + 59))
        self.screen.blit(self.tiny_font.render(f"PLANNING TIME  {self.ai_elapsed_ms:.3f} ms", True, COLORS["muted"]), (x + 13, target_y + 78))

        fuzzy_y = target_y + 103
        fuzzy = pygame.Rect(x, fuzzy_y, width, 104)
        self._hud_card(fuzzy, "FUZZY DECISION", COLORS["red"] if self.ai_fuzzy_label == "HIGH" else COLORS["gold"])
        self.screen.blit(self.small_font.render(f"RECOVERY PRIORITY  {self.ai_fuzzy_priority:.0f}/100", True, COLORS["cream"]), (x + 13, fuzzy_y + 34))
        bar = pygame.Rect(x + 13, fuzzy_y + 60, width - 26, 12)
        pygame.draw.rect(self.screen, (15, 17, 25), bar, border_radius=5)
        fill = bar.copy(); fill.width = int(bar.width * max(0.0, min(100.0, self.ai_fuzzy_priority)) / 100.0)
        color = COLORS["red"] if self.ai_fuzzy_label == "HIGH" else COLORS["gold"] if self.ai_fuzzy_label == "MEDIUM" else COLORS["green"]
        if fill.width: pygame.draw.rect(self.screen, color, fill, border_radius=5)
        self.screen.blit(self.tiny_font.render(f"LEVEL  {self.ai_fuzzy_label}      DANGER  {self.ai_danger_level:.0f}/100", True, COLORS["muted"]), (x + 13, fuzzy_y + 81))

        ga_y = fuzzy_y + 113
        ga = pygame.Rect(x, ga_y, width, 135)
        self._hud_card(ga, "GENETIC ALGORITHM", COLORS["purple"])
        self.screen.blit(self.small_font.render(f"TOUR COST  {self.ai_tour_cost:.1f}", True, COLORS["cream"]), (x + 13, ga_y + 34))
        self.screen.blit(self.tiny_font.render(f"EVALUATIONS  {self.ai_ga_evaluations}     GENERATION  {self.ai_ga_generations}", True, COLORS["muted"]), (x + 13, ga_y + 59))
        route = "  >  ".join(self.ai_tour_ids[:5]) or "WAITING FOR PLAN"
        if len(self.ai_tour_ids) > 5:
            route += "  >  ..."
        self.screen.blit(self.tiny_font.render(route[:58], True, COLORS["muted"]), (x + 13, ga_y + 83))
        self.screen.blit(self.tiny_font.render(f"PLAN COUNT  {self.ai_plan_count}     RECOVERY  {'PENDING' if self.ai_recovery_pending else 'CLEAR'}", True, COLORS["gold"]), (x + 13, ga_y + 107))

        info_y = ga_y + 144
        info = pygame.Rect(x, info_y, width, 94)
        self._hud_card(info, "DEBUG SHORTCUTS")
        shortcuts = ("F5  Show/hide A* path", "F3  Collision overlay", "F4  Hazard overlay", "TAB  Return to expedition")
        for index, line in enumerate(shortcuts):
            self.screen.blit(self.tiny_font.render(line, True, COLORS["muted"]), (x + 13, info_y + 31 + index * 15))

    def _bar_compact(self, label: str, value: float, color: tuple[int, int, int], x: int, y: int, width: int) -> None:
        """Draw a status meter with a small emblem, metal rim, and engraved ticks."""
        icon_center = (x + 8, y + 7)
        if label == "HEALTH":
            pygame.draw.polygon(self.screen, (111, 42, 48),
                                [(icon_center[0], icon_center[1] - 7), (icon_center[0] + 6, icon_center[1] - 3),
                                 (icon_center[0] + 5, icon_center[1] + 4), (icon_center[0], icon_center[1] + 8),
                                 (icon_center[0] - 5, icon_center[1] + 4), (icon_center[0] - 6, icon_center[1] - 3)])
            pygame.draw.line(self.screen, (241, 154, 132), (icon_center[0], icon_center[1] - 4),
                             (icon_center[0], icon_center[1] + 4), 1)
        else:
            pygame.draw.polygon(self.screen, (76, 132, 177),
                                [(icon_center[0] + 2, icon_center[1] - 8), (icon_center[0] - 5, icon_center[1] + 1),
                                 (icon_center[0] - 1, icon_center[1] + 1), (icon_center[0] - 3, icon_center[1] + 7),
                                 (icon_center[0] + 6, icon_center[1] - 3), (icon_center[0] + 2, icon_center[1] - 3)])
            pygame.draw.polygon(self.screen, (174, 220, 250),
                                [(icon_center[0] + 2, icon_center[1] - 5), (icon_center[0] - 2, icon_center[1] + 1),
                                 (icon_center[0] + 1, icon_center[1] + 1)], 1)
        self._label(label, x + 22, y, COLORS["cream"])
        amount = self.small_font.render(f"{int(value):3d}/100", True, (200, 194, 181))
        self.screen.blit(amount, (x + width - amount.get_width(), y - 1))

        bar = pygame.Rect(x + 20, y + 20, width - 20, 10)
        pygame.draw.rect(self.screen, (10, 12, 19), bar.inflate(4, 4), border_radius=5)
        pygame.draw.rect(self.screen, (128, 95, 60), bar.inflate(2, 2), 1, border_radius=5)
        pygame.draw.rect(self.screen, (15, 19, 28), bar, border_radius=4)
        fill = bar.copy()
        fill.width = int(bar.width * max(0.0, min(100.0, value)) / 100.0)
        if fill.width:
            pygame.draw.rect(self.screen, color, fill, border_radius=4)
            highlight = pygame.Rect(fill.x + 2, fill.y + 1, max(0, fill.width - 4), 2)
            if highlight.width:
                pygame.draw.rect(self.screen, tuple(min(255, c + 55) for c in color), highlight, border_radius=2)
        # Fine divisions make the meter feel like a crafted instrument.
        for segment in range(1, 10):
            tx = bar.x + round(bar.width * segment / 10)
            pygame.draw.line(self.screen, (35, 39, 48), (tx, bar.y + 1), (tx, bar.bottom - 1), 1)

    def _key_hint(self, key: str, label: str, x: int, y: int) -> None:
        key_width = keycap_width(key)
        key_rect = pygame.Rect(x, y - 2, key_width, 16)
        pygame.draw.rect(self.screen, (12, 14, 21), key_rect.move(0, 2), border_radius=4)
        pygame.draw.rect(self.screen, (57, 48, 43), key_rect, border_radius=4)
        pygame.draw.rect(self.screen, (142, 106, 66), key_rect, 1, border_radius=4)
        pygame.draw.line(self.screen, (190, 145, 78), (key_rect.x + 4, key_rect.y + 2),
                         (key_rect.right - 4, key_rect.y + 2), 1)
        key_surface = self.tiny_font.render(key, True, (241, 202, 127))
        self.screen.blit(key_surface, key_surface.get_rect(center=key_rect.center))
        label_surface = self.tiny_font.render(label, True, (183, 184, 190))
        self.screen.blit(label_surface, (key_rect.right + 6, y))

    def _draw_inventory_icon(self, item_id: str, x: int, y: int) -> None:
        color = ITEM_INFO[item_id]["color"]
        if item_id == "health_potion":
            icon = self.visual.frame("items", "potion_red")
            if icon is not None:
                self.visual.blit_center(self.screen, icon, (x + 10, y + 12), (25, 25))
                return
        elif item_id == "ancient_key":
            icon = self.visual.frame("items", "key_iron")
            if icon is not None:
                self.visual.blit_center(self.screen, icon, (x + 10, y + 12), (25, 25))
                return
        if item_id == "relic_shard":
            pygame.draw.polygon(self.screen, color, [(x + 9, y), (x + 17, y + 10), (x + 9, y + 23), (x + 1, y + 10)])
            pygame.draw.line(self.screen, (255, 235, 160), (x + 9, y + 3), (x + 9, y + 19), 2)
        elif item_id in ("health_potion", "energy_potion"):
            pygame.draw.rect(self.screen, (193, 202, 215), (x + 6, y, 7, 6))
            pygame.draw.rect(self.screen, color, (x + 3, y + 6, 13, 17), border_radius=3)
            pygame.draw.rect(self.screen, (241, 239, 225), (x + 6, y + 9, 3, 6))
        elif item_id == "ancient_key":
            pygame.draw.circle(self.screen, color, (x + 7, y + 8), 5, 2)
            pygame.draw.line(self.screen, color, (x + 11, y + 12), (x + 19, y + 21), 3)
        else:
            pygame.draw.circle(self.screen, color, (x + 10, y + 11), 8)

    def _bar(self, label: str, value: float, color: tuple[int, int, int], x: int, y: int) -> None:
        self._label(label, x, y, COLORS["cream"])
        amount = self.small_font.render(f"{int(value):3d} / 100", True, COLORS["muted"])
        self.screen.blit(amount, (x + 390, y))
        bar = pygame.Rect(x, y + 24, PANEL_W - 40, 12)
        pygame.draw.rect(self.screen, (15, 17, 25), bar, border_radius=5)
        fill = bar.copy()
        fill.width = int(bar.width * max(0.0, min(100.0, value)) / 100.0)
        if fill.width:
            pygame.draw.rect(self.screen, color, fill, border_radius=5)

    def _label(self, text: str, x: int, y: int, color: tuple[int, int, int]) -> None:
        self.screen.blit(self.small_font.render(text, True, color), (x, y))

    def _draw_message(self) -> None:
        pygame.draw.rect(self.screen, COLORS["panel"], MESSAGE_RECT, border_radius=8)
        pygame.draw.rect(self.screen, (72, 78, 95), MESSAGE_RECT, 1, border_radius=8)
        text = self.message if self.message_timer > 0 else "Follow the gold route. Press M for the quest map. Recover seals, solve runes, defeat the Guardian."
        label = self.small_font.render(text, True, COLORS["cream"])
        self.screen.blit(label, label.get_rect(center=MESSAGE_RECT.center))

    def _draw_end_overlay(self, victory: bool) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 9, 15, 210))
        self.screen.blit(overlay, (0, 0))
        title_text = "SHATTERED SEAL RESTORED" if victory else "EXPEDITION FAILED"
        title_color = COLORS["gold"] if victory else COLORS["red"]
        title = self.title_font.render(title_text, True, title_color)
        detail_text = f"Ancient Seals: {self.quest.seal_count}/3   Caches: {self.quest.cache_count}/5   Gold: {self.player.gold}" if victory else self.game_over_reason
        detail = self.font.render(detail_text, True, COLORS["cream"])
        prompt = self.font.render("ENTER: NEW EXPEDITION     ESC: MAIN MENU", True, COLORS["gold"])
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 330)))
        self.screen.blit(detail, detail.get_rect(center=(SCREEN_WIDTH // 2, 395)))
        self.screen.blit(prompt, prompt.get_rect(center=(SCREEN_WIDTH // 2, 455)))


if __name__ == "__main__":
    errors = validate_world()
    if errors:
        print("Dungeon validation failed:")
        for error in errors:
            print(" -", error)
        raise SystemExit(1)
    LostVaultGame().run()

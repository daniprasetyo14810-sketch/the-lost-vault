"""Visual asset loader for The Lost Vault: Shattered Seal v3.3.1.

Loads permissively licensed game art supplied with this project. The logical
navigation grid and AI code remain independent from all visual assets.
"""
from __future__ import annotations

import json
from pathlib import Path
import pygame


class VisualAssets:
    def __init__(self, project_root: Path | str) -> None:
        self.root = Path(project_root) / "assets"
        self._images: dict[str, pygame.Surface] = {}
        self._scaled: dict[tuple[str, int, int], pygame.Surface] = {}
        self._frames: dict[str, dict[str, pygame.Surface]] = {}
        self._sheets: dict[str, pygame.Surface] = {}
        self.warnings: list[str] = []

        self._load_sheet(
            "knight",
            "characters/knight/knight.png",
            "characters/knight/knight.json",
        )
        self._load_sheet(
            "slime",
            "enemies/slime/slime.png",
            "enemies/slime/slime.json",
        )
        self._load_sheet(
            "zombie",
            "enemies/zombie/zombie.png",
            "enemies/zombie/zombie.json",
        )
        self._load_sheet(
            "lights",
            "objects/lights/lights.png",
            "objects/lights/lights.json",
        )
        self._load_sheet(
            "items",
            "objects/items/items.png",
            "objects/items/items.json",
        )

        env = "environment/dungeon_tiles_furnishings"
        self._load_image("floor_plain", f"{env}/tiling_textures/tile_floor_plain.png")
        self._load_image("floor_chipped", f"{env}/tiling_textures/tile_floor_chipped.png")
        self._load_image("floor_crack", f"{env}/tiling_textures/tile_floor_crack.png")
        self._load_image("floor_cracked", f"{env}/tiling_textures/tile_floor_cracked.png")
        self._load_image("floor_rubble", f"{env}/tiling_textures/tile_floor_rubble.png")
        self._load_image("floor_worn", f"{env}/tiling_textures/tile_floor_worn.png")

        for name in ("a", "b", "c"):
            self._load_image(f"wall_face_{name}", f"{env}/walls/wall_face_{name}.png")
        for name in range(1, 9):
            self._load_image(f"wall_corner_{name}", f"{env}/walls/wall_corner_{name}.png")
        self._load_image("wall_arch", f"{env}/walls/wall_arch.png")
        self._load_image("wall_pillar", f"{env}/walls/wall_pillar.png")
        self._load_image("wall_cap_h", f"{env}/walls/wall_cap_h.png")
        self._load_image("wall_cap_v", f"{env}/walls/wall_cap_v.png")
        self._load_image("wall_ledge", f"{env}/walls/wall_ledge.png")
        self._load_image("wall_ledge_l", f"{env}/walls/wall_ledge_l.png")
        self._load_image("wall_ledge_r", f"{env}/walls/wall_ledge_r.png")
        self._load_image("wall_end_l", f"{env}/walls/wall_end_l.png")
        self._load_image("wall_end_r", f"{env}/walls/wall_end_r.png")
        self._load_image("wall_half_pillar", f"{env}/walls/wall_half_pillar.png")
        self._load_image("wall_stairs", f"{env}/walls/wall_stairs.png")
        self._load_image("wall_stairs_l", f"{env}/walls/wall_stairs_l.png")
        self._load_image("wall_stairs_r", f"{env}/walls/wall_stairs_r.png")
        furniture_names = (
            "banner", "barrel", "barrel_broken", "barrels", "bones",
            "book_candle", "books", "bookshelf", "chains", "chest",
            "chest_open", "cobweb", "crate", "crates", "pot_amphora",
            "pot_big", "pot_broken", "pot_small", "rubble", "scrolls",
            "stool", "table", "weapon_rack",
        )
        for name in furniture_names:
            self._load_image(f"furn_{name}", f"{env}/furniture/furn_{name}.png")

        self._load_image("floor_rug", f"{env}/floor/floor_rug.png")
        self._load_image("floor_runner_top", f"{env}/floor/floor_runner_top.png")
        self._load_image("floor_runner_mid", f"{env}/floor/floor_runner_mid.png")
        self._load_image("floor_runner_bottom", f"{env}/floor/floor_runner_bottom.png")

    @property
    def available(self) -> bool:
        return bool(self._images or self._frames)

    def _load_image(self, key: str, relative_path: str) -> None:
        path = self.root / relative_path
        if not path.is_file():
            self.warnings.append(f"Missing image: {relative_path}")
            return
        try:
            self._images[key] = pygame.image.load(str(path)).convert_alpha()
        except pygame.error as exc:
            self.warnings.append(f"Could not load {relative_path}: {exc}")

    def _load_sheet(self, key: str, image_path: str, json_path: str) -> None:
        image_file = self.root / image_path
        json_file = self.root / json_path
        if not image_file.is_file() or not json_file.is_file():
            self.warnings.append(f"Missing sprite sheet or metadata: {key}")
            return
        try:
            sheet = pygame.image.load(str(image_file)).convert_alpha()
            metadata = json.loads(json_file.read_text(encoding="utf-8"))
            extracted: dict[str, pygame.Surface] = {}
            for frame_name, frame_data in metadata.get("frames", {}).items():
                box = frame_data.get("frame", {})
                x, y = int(box.get("x", 0)), int(box.get("y", 0))
                w, h = int(box.get("w", 0)), int(box.get("h", 0))
                if w <= 0 or h <= 0:
                    continue
                if x < 0 or y < 0 or x + w > sheet.get_width() or y + h > sheet.get_height():
                    continue
                extracted[frame_name] = sheet.subsurface(pygame.Rect(x, y, w, h)).copy()
            self._sheets[key] = sheet
            self._frames[key] = extracted
        except (OSError, ValueError, KeyError, pygame.error) as exc:
            self.warnings.append(f"Could not load sheet {key}: {exc}")

    def image(self, key: str) -> pygame.Surface | None:
        return self._images.get(key)

    def frame(self, sheet: str, name: str) -> pygame.Surface | None:
        return self._frames.get(sheet, {}).get(name)

    def animation(self, entity: str, action: str, direction: str) -> list[pygame.Surface]:
        prefix = f"{entity}_{action}_{direction}_"
        frames = self._frames.get(entity, {})
        matches: list[tuple[int, pygame.Surface]] = []
        for name, image in frames.items():
            if name.startswith(prefix):
                suffix = name[len(prefix):]
                if suffix.isdigit():
                    matches.append((int(suffix), image))
        matches.sort(key=lambda item: item[0])
        if matches:
            return [image for _, image in matches]
        if direction != "down":
            return self.animation(entity, action, "down")
        return []

    def floor_key(self, x: int, y: int, zone: str, tile_kind: str) -> str:
        """Choose deterministic floor wear variation without random flicker."""
        value = (x * 17 + y * 29 + (7 if tile_kind == "corridor" else 0)) % 31
        if zone == "crystal":
            choices = (("floor_plain", 15), ("floor_crack", 7), ("floor_cracked", 4), ("floor_chipped", 3), ("floor_worn", 2))
        elif zone == "sanctuary":
            choices = (("floor_worn", 10), ("floor_plain", 9), ("floor_chipped", 5), ("floor_cracked", 4), ("floor_rubble", 3))
        else:
            choices = (("floor_plain", 16), ("floor_worn", 7), ("floor_chipped", 4), ("floor_crack", 2), ("floor_rubble", 2))
        cursor = 0
        for name, weight in choices:
            cursor += weight
            if value < cursor:
                return name
        return "floor_plain"

    def wall_key(self, x: int, y: int) -> str:
        return f"wall_face_{('a', 'b', 'c')[(x * 3 + y * 5) % 3]}"

    def scaled(self, key: str, size: tuple[int, int]) -> pygame.Surface | None:
        image = self.image(key)
        if image is None:
            return None
        w, h = max(1, int(size[0])), max(1, int(size[1]))
        cache_key = (key, w, h)
        if cache_key not in self._scaled:
            self._scaled[cache_key] = pygame.transform.scale(image, (w, h))
        return self._scaled[cache_key]

    @staticmethod
    def blit_center(
        target: pygame.Surface,
        image: pygame.Surface,
        center: tuple[int, int],
        size: tuple[int, int] | None = None,
    ) -> pygame.Rect:
        if size is not None and image.get_size() != size:
            image = pygame.transform.scale(image, size)
        rect = image.get_rect(center=(int(center[0]), int(center[1])))
        target.blit(image, rect)
        return rect

    @staticmethod
    def blit_bottom(
        target: pygame.Surface,
        image: pygame.Surface,
        center_x: int,
        bottom_y: int,
        size: tuple[int, int] | None = None,
    ) -> pygame.Rect:
        if size is not None and image.get_size() != size:
            image = pygame.transform.scale(image, size)
        rect = image.get_rect(midbottom=(int(center_x), int(bottom_y)))
        target.blit(image, rect)
        return rect

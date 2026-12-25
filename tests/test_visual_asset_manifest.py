"""Static integrity checks for user-provided visual assets (no Pygame required)."""
from __future__ import annotations

import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as stream:
        header = stream.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    return struct.unpack(">II", header[16:24])


class VisualAssetManifestTests(unittest.TestCase):
    def test_required_environment_assets_exist(self):
        root = ASSETS / "environment/dungeon_tiles_furnishings"
        required = [
            root / "LICENSE.txt",
            root / "tiling_textures/tile_floor_plain.png",
            root / "tiling_textures/tile_floor_cracked.png",
            root / "walls/wall_face_a.png",
            root / "walls/wall_pillar.png",
            root / "walls/wall_arch.png",
            root / "furniture/furn_chest.png",
            root / "furniture/furn_chest_open.png",
        ]
        for path in required:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"Missing visual asset: {path}")

    def test_required_sprite_sheets_and_licenses_exist(self):
        required = [
            ASSETS / "characters/knight/knight.png",
            ASSETS / "characters/knight/knight.json",
            ASSETS / "characters/knight/LICENSE.txt",
            ASSETS / "enemies/slime/slime.png",
            ASSETS / "enemies/slime/slime.json",
            ASSETS / "enemies/slime/LICENSE.txt",
            ASSETS / "enemies/zombie/zombie.png",
            ASSETS / "enemies/zombie/zombie.json",
            ASSETS / "enemies/zombie/LICENSE.txt",
            ASSETS / "objects/lights/lights.png",
            ASSETS / "objects/lights/lights.json",
            ASSETS / "objects/items/items.png",
            ASSETS / "objects/items/items.json",
            ASSETS / "objects/LICENSE.txt",
        ]
        for path in required:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"Missing sprite asset or license: {path}")

    def test_sprite_sheet_frames_fit_inside_pngs(self):
        pairs = [
            ("characters/knight/knight.png", "characters/knight/knight.json"),
            ("enemies/slime/slime.png", "enemies/slime/slime.json"),
            ("enemies/zombie/zombie.png", "enemies/zombie/zombie.json"),
            ("objects/lights/lights.png", "objects/lights/lights.json"),
            ("objects/items/items.png", "objects/items/items.json"),
        ]
        for image_rel, json_rel in pairs:
            image_path = ASSETS / image_rel
            metadata_path = ASSETS / json_rel
            width, height = png_size(image_path)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            for frame_name, data in metadata["frames"].items():
                box = data["frame"]
                x, y, w, h = box["x"], box["y"], box["w"], box["h"]
                self.assertGreater(w, 0, frame_name)
                self.assertGreater(h, 0, frame_name)
                self.assertGreaterEqual(x, 0, frame_name)
                self.assertGreaterEqual(y, 0, frame_name)
                self.assertLessEqual(x + w, width, f"{image_rel}: {frame_name}")
                self.assertLessEqual(y + h, height, f"{image_rel}: {frame_name}")

    def test_required_player_and_enemy_animations_exist(self):
        specifications = [
            ("characters/knight/knight.json", "knight", ("idle", "walk", "attack", "hurt", "death")),
            ("enemies/slime/slime.json", "slime", ("idle", "walk", "attack", "hurt", "death")),
            ("enemies/zombie/zombie.json", "zombie", ("idle", "walk", "attack", "hurt", "death")),
        ]
        for json_rel, entity, actions in specifications:
            metadata = json.loads((ASSETS / json_rel).read_text(encoding="utf-8"))
            frame_names = set(metadata["frames"])
            for action in actions:
                for direction in ("down", "up", "left", "right"):
                    prefix = f"{entity}_{action}_{direction}_"
                    self.assertTrue(any(name.startswith(prefix) for name in frame_names), prefix)


if __name__ == "__main__":
    unittest.main()

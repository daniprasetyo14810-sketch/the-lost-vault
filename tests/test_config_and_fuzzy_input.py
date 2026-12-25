import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(code, config=None):
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    env.pop("LOSTVAULT_CONFIG", None)
    if config:
        env["LOSTVAULT_CONFIG"] = str(config)
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                          capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]


class ConfigAndFuzzyInputTests(unittest.TestCase):
    def _variant(self, **changes):
        data = json.loads((ROOT / "config" / "dungeon_config.json").read_text(encoding="utf-8"))
        data.update(changes)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "map.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_obstacle_from_config_is_solid(self):
        code = "from systems.world import PILLAR_CELLS, validate_world; print((12, 3) in PILLAR_CELLS, validate_world())"
        self.assertEqual(run(code, self._variant(obstacles=[[12, 3]])), "True []")

    def test_blocked_passage_is_rejected(self):
        code = "from systems.world import validate_world; print(bool(validate_world()))"
        self.assertEqual(run(code, self._variant(obstacles=[[8, 4]])), "True")

    def test_simulated_low_health_sends_agent_to_sanctuary(self):
        code = """
import pygame
from game.app import LostVaultGame
g = LostVaultGame(); g._reset_run(); g._start_ai()
before = g.ai_target_kind
g._change_fuzzy_inputs(pygame.K_F6)
for _ in range(16): g._change_fuzzy_inputs(pygame.K_k)
print(before, g.ai_target_kind, g.player.health)
"""
        self.assertEqual(run(code), "treasure healing 100.0")


if __name__ == "__main__":
    unittest.main()

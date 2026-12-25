"""Launcher for The Lost Vault: Shattered Seal."""
from game.app import LostVaultGame
from systems.world import validate_world


def main() -> int:
    errors = validate_world()
    if errors:
        print("Dungeon validation failed:")
        for error in errors:
            print(" -", error)
        return 1
    LostVaultGame().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

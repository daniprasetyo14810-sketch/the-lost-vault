"""Mainkan game asli dan catat metrik otomatis.
Dari folder proyek:  py evaluasi\\play_logged.py
Ringkasan + grafik:  py evaluasi\\play_logged.py --ringkas
"""
import os, sys, csv, statistics as S
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
OUT = os.path.join(HERE, "results", "manual_ai_comparison.csv")

def summary():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    rows = [r for r in csv.DictReader(open(OUT, encoding="utf-8")) if r["fuzzy_override"] == "0"]
    keys = ["completed","time_s","movement_cost","damage","health","energy","caches","potions_used"]
    modes = sorted({r["mode"] for r in rows})
    means = {m: {k: S.mean(float(r[k]) for r in rows if r["mode"] == m) for k in keys} for m in modes}
    for m in modes: print(m, sum(r["mode"] == m for r in rows), "percobaan", means[m])
    fig, axes = plt.subplots(2, 4, figsize=(12, 6))
    for ax, k in zip(axes.flat, keys):
        ax.bar(modes, [means[m][k] for m in modes]); ax.set_title(k); ax.tick_params(labelsize=7)
    plt.tight_layout(); plt.savefig(os.path.join(HERE, "results", "g6_manual_vs_ai.png"), dpi=160)

def play():
    import pygame
    from game.app import LostVaultGame, Inventory
    from systems.world import cell_base_cost
    def base_cost(g, c):
        return cell_base_cost(c, g.room_ids[c[1]][c[0]])
    os.chdir(os.path.dirname(HERE))
    st = {}
    def fresh():
        st.update(t=0.0, cost=0.0, damage=0.0, potions=0, ai=False, keys=False, override=False, prev=None, logged=False)
    def log(g, reason):
        if st.get("logged", True) or st["t"] <= 0: return
        mode = ("AI_ASSISTED" if st["keys"] else "AI") if st["ai"] else "MANUAL"
        q = g.quest
        row = dict(mode=mode, completed=int(reason == "victory"), end_reason=reason, time_s=round(st["t"], 2),
                   movement_cost=st["cost"], damage=st["damage"], health=round(g.player.health, 2),
                   energy=round(g.player.energy, 2), seals=q.seal_count, caches=q.cache_count,
                   runes=q.rune_progress, boss_defeated=int(q.boss_defeated), potions_used=st["potions"], fuzzy_override=int(st["override"]))
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        new = not os.path.exists(OUT)
        with open(OUT, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, list(row))
            if new: w.writeheader()
            w.writerow(row)
        st["logged"] = True
        print("TERCATAT:", row)

    fresh()
    reset0, update0, damage0 = LostVaultGame._reset_run, LostVaultGame._update, LostVaultGame._apply_damage
    remove0, get0 = Inventory.remove, pygame.event.get
    draw0 = LostVaultGame._draw
    play_keys = {pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT,
                 pygame.K_RIGHT, pygame.K_SPACE, pygame.K_e, pygame.K_q, pygame.K_x,
                 pygame.K_LSHIFT, pygame.K_RSHIFT}
    def reset(g):
        if hasattr(g, "quest"): log(g, "aborted")
        reset0(g); fresh()
    def update(g, dt):
        st["ai"] |= g.ai_enabled
        st["override"] |= g.fuzzy_override
        update0(g, dt)
        st["t"] += dt
        cell = g._player_cell()
        if st["prev"] is not None and cell != st["prev"]: st["cost"] += base_cost(g, cell)
        st["prev"] = cell
    def draw(g):
        # Kemenangan manual terjadi saat tombol E diproses, di luar _update,
        # jadi status akhir diperiksa di sini (dipanggil setiap frame).
        if g.state in ("victory", "game_over"): log(g, g.state)
        draw0(g)
    def damage(g, amount, source):
        before = g.player.health
        hit = damage0(g, amount, source)
        if hit: st["damage"] += before - g.player.health
        return hit
    def remove(inv, item, quantity=1):
        ok = remove0(inv, item, quantity)
        if ok and "potion" in item: st["potions"] += 1
        return ok
    def events(*a, **k):
        ev = get0(*a, **k)
        if st["ai"] and any(e.type == pygame.KEYDOWN and e.key in play_keys for e in ev): st["keys"] = True
        return ev
    LostVaultGame._reset_run, LostVaultGame._update, LostVaultGame._apply_damage = reset, update, damage
    Inventory.remove, pygame.event.get = remove, events
    LostVaultGame._draw = draw
    g = LostVaultGame()
    try:
        g.run()
    finally:
        log(g, "aborted")

if __name__ == "__main__":
    summary() if "--ringkas" in sys.argv else play()

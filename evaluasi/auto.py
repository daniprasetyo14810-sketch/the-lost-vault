import os,sys,csv,glob,math,time
os.environ["SDL_VIDEODRIVER"]="dummy"; os.environ["SDL_AUDIODRIVER"]="dummy"
G=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,G); os.chdir(os.path.join(G,'evaluasi'))
from game.app import LostVaultGame
from systems.world import cell_base_cost
def base_cost(g,c): return cell_base_cost(c,g.room_ids[c[1]][c[0]])
def run(fps,limit=600,trace=False):
    g=LostVaultGame(); g._reset_run(); dt=1/fps
    st=dict(damage=0.0,hits=[],potions=0,rests=0,heal=0,cost=0.0,dist=0,events=[],replans=0)
    ad=g._apply_damage
    def dmg(a,s):
        h=g.player.health; r=ad(a,s)
        if r: st['damage']+=h-g.player.health; st['hits'].append(s)
        return r
    g._apply_damage=dmg
    rm=g.player.inventory.remove
    def rem(i,q=1):
        r=rm(i,q)
        if 'potion' in i: st['potions']+=1
        return r
    g.player.inventory.remove=rem
    hs=g._activate_sanctuary
    def san():
        b=g.healing_used; r=hs()
        if not b and g.healing_used: st['heal']+=1
        return r
    g._activate_sanctuary=san
    g._start_ai()
    t=0.0; prev=g._player_cell(); rest=False; last=None
    while g.state=="playing" and g.ai_enabled and t<limit:
        g._update(dt); t+=dt
        c=g._player_cell()
        if c!=prev:
            st['cost']+=base_cost(g,c); st['dist']+=1; prev=c
        if g.ai_resting and not rest: st['rests']+=1
        rest=g.ai_resting
        key=(g.ai_target_kind,g.ai_target_name)
        if trace and key!=last:
            st['events'].append((round(t,2),key,c,round(g.player.health),round(g.player.energy),g.quest.total_chests,g.quest.rune_progress)); last=key
    q=g.quest
    res=dict(fps=fps,success=g.state=="victory",state=g.state,ai_status=g.ai_action_status,game_time_s=round(t,2),
      health=round(g.player.health,2),energy=round(g.player.energy,2),seals=q.seal_count,caches=q.cache_count,runes=q.rune_progress,
      boss_defeated=q.boss_defeated,damage=st['damage'],hits=len(st['hits']),potions_used=st['potions'],sanctuary=st['heal'],rests=st['rests'],
      steps=st['dist'],movement_cost=round(st['cost'],2),manual_interventions=0,
      failure_reason="" if g.state=="victory" else (g.game_over_reason or ("timeout" if t>=limit else g.ai_action_status)))
    return res,st,g
if __name__=="__main__":
    for fps in (60,55,50,45,30):
        r,st,g=run(fps,trace=fps==60); print(r)
        if fps==60:
            for e in st['events']: print(e)
            print(st['hits'], g._player_cell(), g.message)

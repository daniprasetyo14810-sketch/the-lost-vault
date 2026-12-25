from auto import *
rows=[]
for i,fps in enumerate((60,55,50,45,30),1):
    g_=None
    import game.app as A
    n=dict(d=0,s=0,w=0)
    o=A.LostVaultGame._start_dodge; u=A.LostVaultGame._update_boss
    def dz(s):
        r=o(s); n['d']+=r; return r
    def ub(s,e,dt):
        b=e.windup_timer; u(s,e,dt)
        if b>0 and e.windup_timer<=0: n['w']+=1
    A.LostVaultGame._start_dodge=dz;A.LostVaultGame._update_boss=ub
    r,_,_=run(fps);A.LostVaultGame._start_dodge=o;A.LostVaultGame._update_boss=u
    r2,_,_=run(fps)
    rows.append(dict(trial=i,**r,dodges=n['d'],boss_slams_resolved=n['w'],repeat_identical=r2==r))
with open('results/autonomous_gameplay.csv','w',newline='') as f:
    w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
for r in rows: print(r['fps'],r['dodges'],r['boss_slams_resolved'],r['repeat_identical'])
# robustness: fps sweep
s=[run(f)[0] for f in range(25,61)]
print('sweep',sum(x['success'] for x in s),len(s),[ (x['fps'],x['failure_reason']) for x in s if not x['success']],min(x['health'] for x in s),sum(x['potions_used'] for x in s))
with open('results/autonomous_fps_sweep.csv','w',newline='') as f:
    w=csv.DictWriter(f,list(s[0]));w.writeheader();w.writerows(s)

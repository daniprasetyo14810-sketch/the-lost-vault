import os,csv,sys,heapq,statistics as S,itertools,time,platform
from collections import deque
from random import Random
G=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,G); os.chdir(os.path.join(G,'evaluasi')); os.makedirs('results',exist_ok=True)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from ai.pathfinding import astar_search,astar_to_any_goal
from ai.fuzzy_logic import FuzzyController,membership_curve,RULES
from ai.genetic_algorithm import *
import ai.genetic_algorithm as ga
from ai.agent import build_tour_problem
from systems.world import *
R='results/'
def w(n,rows):
    with open(R+n,'w',newline='') as f:
        d=csv.DictWriter(f,list(rows[0]));d.writeheader();d.writerows(rows)
tiles,rooms,_=build_world()
chests={i:c for i,_,c in TREASURES}
def model(pr=None):
    rf=1.0 if pr is None else 1+pr/100*.65
    b=set(PILLAR_CELLS)|set(chests.values())|{c for *_,c in ENEMY_SPAWNS};cost={}
    for y in range(MAP_HEIGHT):
        for x in range(MAP_WIDTH):
            c=(x,y)
            if tiles[y][x]=='wall': b.add(c);continue
            cost[c]=cell_base_cost(c,rooms[y][x])*(rf if c not in RUBBLE_CELLS and (c in TRAP_CELLS or rooms[y][x] in('monster_1','monster_2')) else 1)
    return b,cost
blocked,costs=model()
def adj(c,b=blocked):
    x,y=c;return [n for n in((x+1,y),(x-1,y),(x,y+1),(x,y-1)) if n not in b and 0<=n[0]<25 and 0<=n[1]<20]
def nbr(c,b): return adj(c,b)
def bfs(s,goals,b):
    q=deque([s]);par={s:None};n=0
    while q:
        c=q.popleft();n+=1
        if c in goals:
            p=[]
            while c: p.append(c);c=par[c]
            return p[::-1],n
        for m in nbr(c,b):
            if m not in par: par[m]=c;q.append(m)
def dij(s,goals,b,cost):
    h=[(0,s)];best={s:0}
    while h:
        d,c=heapq.heappop(h)
        if c in goals: return d
        if d>best[c]: continue
        for m in nbr(c,b):
            v=d+cost[m]
            if v<best.get(m,1e9): best[m]=v;heapq.heappush(h,(v,m))
# ---- A*
sc=[("Start - Ember Seal",START_CELL,adj(chests['relic_1'])),("Start - King's Hoard",START_CELL,adj(chests['relic_2'])),
("Start - Healing",START_CELL,[HEALING_CELL]),("Ember Seal - Royal Cache",adj(chests['relic_1'])[0],adj(chests['relic_5'])),
("Forgotten Cache - Exit",adj(chests['relic_8'])[0],[EXIT_APPROACH_CELL]),("Start - Verdant Seal",START_CELL,adj(chests['relic_7']))]
rows=[];raw=[]
for i,(n,s,g) in enumerate(sc,1):
    rs=[astar_to_any_goal(tiles,s,g,blocked_cells=blocked,cell_costs=costs) for _ in range(10)]
    bt=[]
    for k in range(10):
        t=time.perf_counter();p,bn=bfs(s,set(g),blocked);bt.append((time.perf_counter()-t)*1000)
        raw.append(dict(no=i,scenario=n,run=k+1,astar_ms=rs[k].elapsed_ms,bfs_ms=bt[-1]))
    r=rs[0]
    rows.append(dict(no=i,scenario=n,start=str(s),goal=str(r.goal),steps=len(r.path)-1,cost=r.cost,expanded=r.expanded_nodes,
      time_ms=round(S.mean(x.elapsed_ms for x in rs),4),time_std_ms=round(S.stdev(x.elapsed_ms for x in rs),4),dijkstra_cost=dij(s,set(g),blocked,costs),
      bfs_steps=len(p)-1,bfs_cost=sum(costs[c] for c in p[1:]),bfs_expanded=bn,bfs_time_ms=round(S.mean(bt),4)))
w('astar_experiment.csv',rows);w('astar_raw_runs.csv',raw)
for r in rows: print(r)
print({k:round(S.mean(r[k] for r in rows),4) for k in('steps','cost','expanded','time_ms','bfs_steps','bfs_cost','bfs_expanded','bfs_time_ms')})
# exhaustive optimality over all cell pairs
free=[(x,y) for y in range(20) for x in range(25) if (x,y) not in blocked]
bad=bw=tot=0;worst=(0,)
for s in free:
    for g in free:
        if s==g: continue
        a=astar_search(tiles,s,g,blocked_cells=blocked,cell_costs=costs);d=dij(s,{g},blocked,costs)
        if d is None: continue
        tot+=1;bad+=abs(a.cost-d)>1e-9
        p,_=bfs(s,{g},blocked);c=sum(costs[x] for x in p[1:])
        if c>d: bw+=1; worst=max(worst,(c-d,s,g,c,d,len(p)-1,len(a.path)-1))
print('pairs',tot,'astar!=dijkstra',bad,'bfs worse',bw,worst)
w('astar_optimality_check.csv',[dict(pairs=tot,astar_suboptimal=bad,bfs_more_costly=bw,max_diff=worst[0],start=str(worst[1]),goal=str(worst[2]),bfs_cost=worst[3],astar_cost=worst[4])])
x=range(len(rows));lab=[r['no'] for r in rows]
for fn,a,b,yl in [('g1_astar_time.png','time_ms','bfs_time_ms','Waktu rata-rata (ms)'),('g2_astar_cost.png','cost','bfs_cost','Total biaya jalur')]:
    plt.figure(figsize=(7,4));plt.bar([i-.2 for i in x],[r[a] for r in rows],.4,label='A*');plt.bar([i+.2 for i in x],[r[b] for r in rows],.4,label='BFS')
    plt.xticks(list(x),lab);plt.xlabel('Nomor skenario');plt.ylabel(yl);plt.legend();plt.tight_layout();plt.savefig(R+fn,dpi=160);plt.close()
# ---- Fuzzy
fc=FuzzyController()
cases=[(0,50,50),(100,50,50),(50,0,50),(50,100,50),(100,100,0),(100,100,100),(100,100,70),(50,50,50),(20,20,80),(0,0,100),(45,100,0),(55,100,0),(35,80,20),(25,25,25),(75,75,60),(80,80,80)]
rows=[]
for i,(h,e,d) in enumerate(cases,1):
    r=fc.evaluate(h,e,d);p=r.recovery_priority
    rows.append(dict(no=i,health=h,energy=e,danger=d,priority=p,label=r.label,fired_rules=r.fired_rules,sanctuary_planned=p>=66,risk_factor=round(1+p/100*.65,3)))
w('fuzzy_experiment.csv',rows)
for r in rows: print(tuple(r.values()))
# rule check
chk=[]
for h,e,d,c in RULES:
    mid={'low':10,'medium':50,'high':90};dm={'low':5,'medium':50,'high':90}
    r=fc.evaluate(mid[h],mid[e],dm[d])
    chk.append(dict(health=h,energy=e,danger=d,consequent=c,fired=r.fired_rules,priority=r.recovery_priority,label=r.label,match=r.label.lower()==c and r.fired_rules==1))
w('fuzzy_rule_check.csv',chk);print('rules ok',sum(x['match'] for x in chk),len(chk))
allp=[(fc.evaluate(h,e,d).recovery_priority,h,e,d) for h in range(0,101,5) for e in range(0,101,5) for d in range(0,101,5)]
print('range',min(allp),max(allp))
spread={}
for p,h,e,d in allp: spread.setdefault((h,e),[]).append(p)
v=[max(a)-min(a) for a in spread.values()]; print('danger effect: HE pairs',len(v),'changed',sum(x>.001 for x in v),'>5:',sum(x>5 for x in v),max(v))
fig,ax=plt.subplots(2,2,figsize=(9,6))
for a,var in zip(ax.flat,['health','energy','danger','recovery_priority']):
    for l in('low','medium','high'): a.plot(range(101),[membership_curve(var,l,i) for i in range(101)],label=l)
    a.set_title(var);a.legend(fontsize=7)
plt.tight_layout();plt.savefig(R+'g3_fuzzy_membership.png',dpi=160);plt.close()
# behaviour: route change
cmp=[]
for n,(h,e,d) in [('normal',(100,100,8)),('critical',(20,20,15))]:
    p=fc.evaluate(h,e,d).recovery_priority;b,c=model(p)
    pr=build_tour_problem(tiles,START_CELL,[(i,cc) for i,_,cc in TREASURES],EXIT_APPROACH_CELL,HEALING_CELL,blocked_cells=b,cell_costs=c)
    g=genetic_optimize_route(pr.target_node_indices,pr.distance_matrix,exit_index=pr.exit_index,recovery_index=pr.healing_index,include_recovery=p>=66,seed=11)
    cmp.append(dict(condition=n,health=h,energy=e,danger=d,priority=p,sanctuary=p>=66,cost=round(g.best_cost,3),route=('HEALING > ' if p>=66 else '')+' > '.join(pr.node_names[i] for i in g.route)))
w('fuzzy_behavior.csv',cmp);print(cmp)
# ---- GA
pr=build_tour_problem(tiles,START_CELL,[(i,cc) for i,_,cc in TREASURES],EXIT_APPROACH_CELL,HEALING_CELL,blocked_cells=blocked,cell_costs=costs)
M=pr.distance_matrix;T=pr.target_node_indices;X=pr.exit_index
br,bc,bn,bms=brute_force_optimize_route(T,M,exit_index=X)
rem=list(T);cur=0;nn=[]
while rem:
    n=min(rem,key=lambda k:M[cur][k]);nn.append(n);rem.remove(n);cur=n
allc=sorted(route_cost(p,M,exit_index=X) for p in itertools.permutations(T))
print('brute',bc,bn,bms,'NN',route_cost(nn,M,exit_index=X),'n optimal',allc.count(bc),'median',allc[len(allc)//2],'max',allc[-1])
CF={'K1 (dasar)':GAConfig(30,70,.9,.16,3,4),'K2 (populasi 60)':GAConfig(60,70,.9,.16,3,4),'K3 (generasi 140)':GAConfig(30,140,.9,.16,3,4),'K4 (mutasi 0,30)':GAConfig(30,70,.9,.30,3,4)}
src=open(os.path.join(G,'ai','genetic_algorithm.py'),encoding='utf-8').read()
a=src.index('    population.append(tuple(nearest_route))');nos=src[:a]+src[a:].replace('    population.append(tuple(nearest_route))\n','',1)
import types;mod=types.ModuleType('nos');sys.modules['nos']=mod;exec(compile(nos,'nos','exec'),mod.__dict__)
def study(fn,out,conv,tag):
    rows=[];cv=[]
    for n,c in CF.items():
        cf=c if fn is genetic_optimize_route else mod.GAConfig(**c.__dict__)
        for s in(11,22,33,44,55):
            r=fn(T,M,exit_index=X,config=cf,seed=s)
            rows.append(dict(config=n,population=c.population_size,generations=c.generations,crossover=c.crossover_rate,mutation=c.mutation_rate,seed=s,
              best_fitness=min(r.best_history+(r.best_cost,)),initial_best=r.best_history[0],final_fitness=r.best_cost,first_optimal_gen=next((i+1 for i,v in enumerate(r.best_history) if v==bc),''),time_ms=round(r.elapsed_ms,3),gap_percent=round((r.best_cost-bc)/bc*100,3)))
            cv+=[dict(config=n,seed=s,generation=i+1,best=v,mean=round(r.mean_history[i],4)) for i,v in enumerate(r.best_history)]
    w(out,rows);w(conv,cv);summ=[]
    for n in CF:
        q=[r for r in rows if r['config']==n];f=[r['final_fitness'] for r in q]
        summ.append(dict(config=n,best=min(f),mean=S.mean(f),std=round(S.stdev(f),3),mean_time_ms=round(S.mean(r['time_ms'] for r in q),2),mean_initial=S.mean(r['initial_best'] for r in q),
           optimal_hits=sum(v==bc for v in f),mean_first_optimal_gen=round(S.mean([r['first_optimal_gen'] for r in q if r['first_optimal_gen']!=''] or [0]),1)))
    w(tag,summ);print(out);[print(x) for x in summ]
    return cv,rows,summ
c1,r1,s1=study(genetic_optimize_route,'ga_experiment.csv','ga_convergence.csv','ga_summary.csv')
c2,r2,s2=study(mod.genetic_optimize_route,'ga_ablation_no_nn.csv','ga_ablation_convergence.csv','ga_ablation_summary.csv')
fig,ax=plt.subplots(1,2,figsize=(11,4),sharey=True)
for a,cv,t in((ax[0],c1,'Kode asli (dengan seed nearest-neighbour)'),(ax[1],c2,'Ablasi: tanpa seed nearest-neighbour')):
    for n in CF:
        g={}
        for r in cv:
            if r['config']==n:g.setdefault(r['generation'],[]).append(r['best'])
        a.plot(list(g),[S.mean(v) for v in g.values()],label=n)
    a.axhline(bc,ls='--',c='k',label='Optimal');a.set_title(t,fontsize=10);a.set_xlabel('Generasi')
ax[0].set_ylabel('Rata-rata biaya terbaik (kecil = baik)');ax[1].legend(fontsize=8);plt.tight_layout();plt.savefig(R+'g4_ga_convergence.png',dpi=160);plt.close()
# executable cost (approach cell consistent)
D={}
def d(a,b):
    if (a,b) not in D: D[a,b]=dij(a,{b},blocked,costs)
    return D[a,b]
ap=[adj(chests[pr.node_names[i]]) for i in T]
def real(order):
    st={START_CELL:0}
    for i in order:
        st={g:min(v+d(s,g) for s,v in st.items()) for g in ap[i-1]}
    return min(v+d(s,EXIT_APPROACH_CELL) for s,v in st.items())
t=time.perf_counter();rb=min((real(p),p) for p in itertools.permutations(T));print('real opt',rb,time.perf_counter()-t)
g=genetic_optimize_route(T,M,exit_index=X,config=CF['K1 (dasar)'],seed=11)
rows=[dict(method='Brute force (matriks GA)',matrix_cost=bc,consistent_cost=real(br),gap_percent=0.0,time_ms=round(bms,2),evaluated=bn,route=' > '.join(pr.node_names[i] for i in br))]
for c in r1: rows.append(dict(method=f"GA {c['config']} seed {c['seed']}",matrix_cost=c['final_fitness'],consistent_cost='',gap_percent=c['gap_percent'],time_ms=c['time_ms'],evaluated=c['population']*(c['generations']+1),route=''))
rows[1]['consistent_cost']=real(g.route)
rows.append(dict(method='Brute force (biaya konsisten sel pendekatan)',matrix_cost='',consistent_cost=rb[0],gap_percent='',time_ms='',evaluated=40320,route=' > '.join(pr.node_names[i] for i in rb[1])))
w('brute_force_comparison.csv',rows);print(rows[0],rows[1])
plt.figure(figsize=(7,4));plt.bar(['Brute force']+[x['config'] for x in s1],[bc]+[x['mean'] for x in s1]);plt.ylabel('Biaya rute (rata-rata 5 seed)');plt.xticks(fontsize=8)
for i,v in enumerate([bc]+[x['mean'] for x in s1]):plt.text(i,v,f'{v:g}',ha='center',va='bottom')
plt.tight_layout();plt.savefig(R+'g5_ga_vs_bruteforce.png',dpi=160);plt.close()
print(platform.platform(),platform.python_version())

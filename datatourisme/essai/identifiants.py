# DT-34, DT-37 : comparaison EXHAUSTIVE des identifiants sources des cartes finales. Code 2 si un identifiant est perdu, ou présent sur plusieurs cartes, sans justification écrite.
# Justification : JUSTIFIES[(zone, rayon, rubrique, identifiant)] = motif. Un défaut déjà présent avec l'API n'est PAS excusé : il doit être inscrit.
import json,os,math,re,unicodedata
B={x['uuid']:x for z in json.load(open('/tmp/live/dt/f7/zones.json')).values() for x in z}; A={}
for z in ('saint-valery','treport','annecy','lille','chamonix','paris'):
    for w in json.load(open(f'/tmp/live/dt/frais/{z}.json'))['fiches']: A[w['uuid']]=w
L=lambda z,r,n:json.load(open(f'/tmp/ch/o-{z}-{r}-{n}.json'))
km=lambda a,b,c,d:12742000*math.asin(math.sqrt(math.sin(math.radians(c-a)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(d-b)/2)**2))
ko=[]
from collections import Counter
J=json.load(open(os.environ['JUSTIFIES'])) if os.environ.get('JUSTIFIES') else {}
for z,r in (('stvalery',10),('stvalery',20),('chamonix',10),('chamonix',20),('paris',10)):
    X,Y=L(z,r,'api1'),L(z,r,'base')
    for cat in X['rub']:
        cx=[q for s in X['rub'][cat]['sections'] for q in s[1]]; cy=[q for s in Y['rub'][cat]['sections'] for q in s[1]]
        ix=[i for q in cx for i in q['ids']]; iy=[i for q in cy for i in q['ids']]
        px=sorted(set(ix)-set(iy)); py=sorted(set(iy)-set(ix))
        dbl=sorted(i for i,n in Counter(iy).items() if n>1)
        for i in px: ko+=[] if f'{z} {r} {cat} perdu {i}' in J else [f'{z} {r} {cat} perdu {i}']
        for i in dbl: ko+=[] if f'{z} {r} {cat} double {i}' in J else [f'{z} {r} {cat} double {i}']
        gx={frozenset(q['ids']):q for q in cx}; gy={frozenset(q['ids']):q for q in cy}
        print(z,r,cat,'identifiants',len(set(ix)),len(set(iy)),'perdus',px,'en plus',py,'même identifiant sur deux cartes',len(ix)-len(set(ix)),len(iy)-len(set(iy)),'groupes différents',len(set(gx)-set(gy)),'/',len(set(gy)-set(gx)))
        if cat=='all' or (z=='paris' and cat=='culture'):
            for g in set(gy)-set(gx):
                av=[q for h,q in gx.items() if h&g]
                print('  ',"RÉUNI" if len(av)>1 else "SÉPARÉ",'|',gy[g]['nom'],sorted(g))
                for q in av: print('       avant :',q['nom'],'|',q['tel'],'|',q['web'],'|',q['adr'],'|',q['cat'],[round(q['la'],5),round(q['lo'],5)])
                if len(av)==2: print('       distance',round(km(av[0]['la'],av[0]['lo'],av[1]['la'],av[1]['lo'])),'m')
                for i in g:
                    if i.startswith('dt:') and i[3:] in B: print('       DATAtourisme',i[3:11],'API',A[i[3:]]['tel'],A[i[3:]]['web'],'-> base',B[i[3:]]['tel'],B[i[3:]]['web'])
print('INEXPLIQUÉS',len(ko)); [print('  ',x) for x in ko]
import sys; sys.exit(2 if ko else 0)

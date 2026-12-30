"""由 GDAL 的 OSM lines 圖層產製臺北路網。離線建置用，不在 Render 執行。"""
import gzip
import json
import re
import math
from pathlib import Path
import tempfile
import numpy as np
import geopandas as gpd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from shapely import wkt
import networkx as nx

cache = Path(tempfile.gettempdir())
out = Path("public")
out.mkdir(exist_ok=True)
source = cache / "planb-tw.osm.pbf"
pq = cache / "pb-streets.parquet"
if not pq.exists():
    gpd.read_file(source, layer="lines", bbox=(121.409,24.947,121.685,25.218),
                  where="highway IS NOT NULL OR railway IS NOT NULL").to_parquet(pq)
data = gpd.read_parquet(pq)
def dist(a,b):
    return math.hypot((a[0]-b[0])*110800,(a[1]-b[1])*100900)

def coords(geom):
    return [(round(y,7),round(x,7)) for x,y in geom.coords]

def roads():
    # 位元依序代表步行、自行車、小客車與一般機車。
    nodes, edges = {}, []
    streets = set('primary secondary tertiary residential living_street service unclassified road pedestrian'.split())
    blocked = {'private','no','customers','delivery','agricultural'}
    for r in data[data.highway.notna()].itertuples():
        tags = dict(re.findall(r'"([^"]+)"=>"([^"]*)"',str(r.other_tags)))
        h = r.highway
        if tags.get('area')=='yes' or tags.get('service') in ['parking_aisle','driveway'] or tags.get('access') in blocked:
            continue
        main = h.removesuffix('_link')
        fast = main in ['trunk','motorway'] or tags.get('motorroad')=='yes'
        if main not in streets and not fast and h not in ['footway','cycleway','steps','path','track','busway']:
            continue
        motor = (main in streets-{'pedestrian'} or fast) and tags.get('vehicle') not in blocked and tags.get('motor_vehicle') not in blocked
        foot = tags.get('foot') not in blocked and not fast and (h not in ['cycleway','busway'] or tags.get('foot') in ['yes','designated'])
        bike = not fast and tags.get('vehicle') not in blocked and tags.get('bicycle') not in blocked|{'dismount'} and (h not in ['footway','steps','pedestrian','busway'] or tags.get('bicycle') in ['yes','designated'])
        car = motor and tags.get('motorcar') not in blocked
        scooter = motor and not fast and tags.get('motorcycle') not in blocked and tags.get('moped') not in blocked
        mask = int(foot)+2*int(bike)+4*int(car)+8*int(scooter)
        if not mask:
            continue
        way = tags.get('oneway','yes' if tags.get('junction')=='roundabout' or main=='motorway' else 'no')
        reverse = mask & (3 if tags.get('oneway:bicycle')=='no' else 1)
        a,b = (reverse,mask) if way=='-1' else (mask,reverse) if way in ['yes','1','true'] else (mask,mask)
        prev = None
        for p in coords(r.geometry):
            if not (24.93<p[0]<25.23 and 121.38<p[1]<121.71):
                prev = None
                continue
            i = nodes.setdefault(p,len(nodes))
            if prev is not None and i!=prev:
                if a:edges.append((prev,i,a))
                if b:edges.append((i,prev,b))
            prev = i
    v = np.array(list(nodes))
    e = np.array(edges,dtype=np.uint32)
    for bit in (1,2,4,8):
        take = np.where(e[:,2]&bit)[0]
        i,j = e[take,:2].T
        graph = csr_matrix((np.ones(len(i)),(i,j)),shape=(len(v),len(v)))
        _,labels=connected_components(graph,connection='strong')
        keep = labels==np.bincount(labels).argmax()
        e[take[~(keep[i]&keep[j])],2] &= 15-bit
        print('mode',bit,int(keep.sum()))
    e=e[e[:,2]>0]
    e=e[e[:,0].argsort(kind='stable')]
    # CSR 鄰接表，經緯度取千萬分之一度。最低四位元為運具遮罩。
    starts=np.r_[0,np.cumsum(np.bincount(e[:,0],minlength=len(v)))]
    with gzip.open(out/'taipei-road.bin.gz','wb',compresslevel=6) as f:
        for arr in ([len(v)],np.rint(v*1e7),starts,e[:,1]*16+e[:,2]):
            f.write(np.array(arr,dtype='<u4').tobytes())
    print('nodes',len(v),'edges',len(e))

def rail():
    metro=json.loads(Path('metro.json').read_text(encoding='utf8'))
    lines=Path('city.vue').read_text(encoding='utf8').split('metroLines(){return [')[1].split(']]')[0]
    rails={}
    for line,seq in re.findall("'([^']+)','([^']+)'",lines):
        graph=nx.Graph()
        wanted=line.replace('支','')
        for r in data[data.railway=='subway'].itertuples():
            if wanted not in str(r.name) and not (wanted=='淡水信義' and '信義線東延' in str(r.name)):
                continue
            pts=coords(r.geometry.segmentize(.00012))
            for a,b in zip(pts,pts[1:]):
                graph.add_edge(a,b,weight=dist(a,b))
        names=seq.split()
        for a,b in zip(names,names[1:]):
            choices=[]
            for component in nx.connected_components(graph):
                def anchors(name):
                    result=[]
                    for n in sorted(component,key=lambda v:dist(v,metro[name])):
                        if dist(n,metro[name])>200:break
                        if all(dist(n,k)>6 for k in result):result.append(n)
                        if len(result)==10:break
                    return result
                ends=anchors(b)
                for start in anchors(a) if ends else []:
                    lengths,paths=nx.single_source_dijkstra(graph,start,cutoff=dist(metro[a],metro[b])*1.9)
                    for end in ends:
                        if start==end or end not in lengths:continue
                        error=dist(start,metro[a])+dist(end,metro[b])
                        choices.append((error+lengths[end]*.1,paths[end]))
            if choices:
                rails[a+'|'+b]=min(choices)[1]
            else:print('missing',a,b)
    with gzip.open(out/'taipei-rail.json.gz','wt',encoding='utf8') as f:json.dump(rails,f,ensure_ascii=False)
    print('rail',len(rails))

def buses():
    raw=json.loads((cache/'pb-busgeometry.json').read_text(encoding='utf-8-sig'))
    stops=json.load(gzip.open('network.json.gz'))['stops']
    paths={}
    for r in raw:
        key=str(r['RouteID'])+':'+str(r['GoBack'])
        if key not in stops or not r.get('wkt'):continue
        geom=wkt.loads(r['wkt'])
        if geom.geom_type!='LineString':continue
        path=coords(geom.simplify(.000012))
        if len(path)<2:continue
        if key not in paths or len(path)>len(paths[key]):paths[key]=path
    with gzip.open(out/'taipei-bus.json.gz','wt',encoding='utf8') as f:json.dump(paths,f,separators=(',',':'))
    print('bus',len(paths),len(stops))

if __name__=='__main__':
    roads()
    rail()
    buses()

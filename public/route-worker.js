// 臺北市路網，© OpenStreetMap contributors，ODbL 1.0。資料來自 build_routes.py。
const cache=new Map()
let xy, offsets, edges, cost, parent, heads, next, modes
const rowWidth=600
const gx=x=>Math.floor((x-121.36)*1000)
const gy=y=>Math.floor((y-24.91)*1000)
const dist=(a,b)=>Math.hypot((a[0]-b[0])*110800,(a[1]-b[1])*100900)
const at=i=>[xy[2*i]/1e7,xy[2*i+1]/1e7]
async function init(){
 const r=await fetch('taipei-road.bin.gz')
 if(!r.ok)throw Error('道路資料讀取失敗')
 const data=await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
 const n=new Uint32Array(data,0,1)[0]
 xy=new Uint32Array(data,4,n*2)
 offsets=new Uint32Array(data,4+8*n,n+1)
 edges=new Uint32Array(data,8+12*n)
 cost=new Float64Array(n)
 parent=new Int32Array(n)
 heads=new Int32Array(rowWidth*400).fill(-1)
 next=new Int32Array(n)
 modes=new Uint8Array(n)
 for(let i=0;i<n;i++){
  for(let e=offsets[i];e<offsets[i+1];e++)modes[i]|=edges[e]&15
  const [y,x]=at(i),k=gy(y)*rowWidth+gx(x)
  next[i]=heads[k];heads[k]=i
 }
}
// 在周圍的道路線段上投影，避免把較長街廓的起點硬移到路口。
function snap(p,mode){
 let best=null,min=mode===1?180:240
 const cy=gy(p[0]),cx=gx(p[1])
 for(let y=cy-4;y<=cy+4;y++)for(let x=cx-4;x<=cx+4;x++){
  if(y<0||x<0||x>=rowWidth||y>=400)continue
  for(let i=heads[y*rowWidth+x];i>=0;i=next[i]){
   if(!(modes[i]&mode))continue
   const a=at(i)
   for(let k=offsets[i];k<offsets[i+1];k++){
    if(!(edges[k]&mode))continue
    const j=edges[k]>>>4,b=at(j),dy=(b[0]-a[0])*110800,dx=(b[1]-a[1])*100900
    const t=Math.max(0,Math.min(1,((p[0]-a[0])*110800*dy+(p[1]-a[1])*100900*dx)/(dy*dy+dx*dx)))
    const q=[a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])],gap=dist(p,q)
    if(gap<min){best={i,j,q,gap,t};min=gap}
   }
  }
 }
 if(best){
  best.two=false
  for(let k=offsets[best.j];k<offsets[best.j+1];k++)
   if((edges[k]>>>4)===best.i&&(edges[k]&mode))best.two=true
 }
 return best
}
// 二元堆依估計總距離排列，A* 只走當前運具可用的方向。
function path(start,end,mode){
 const key=JSON.stringify([start,end,mode])
 if(cache.has(key))return cache.get(key)
 const a=snap(start,mode),b=snap(end,mode)
 if(!a||!b)return null
 const heap=[]
 function put(i,d,prev){
  if(d>=cost[i])return
  cost[i]=d;parent[i]=prev
  const entry=[d+dist(at(i),b.q),i,d]
  let j=heap.length
  while(j>0){
   let k=(j-1)>>1
   if(heap[k][0]<=entry[0])break
   heap[j]=heap[k];j=k
  }
  heap[j]=entry
 }
 function pop(){
  const first=heap[0],tail=heap.pop()
  if(heap.length){
   let j=0
   while(2*j+1<heap.length){
    let k=2*j+1
    if(k+1<heap.length&&heap[k+1][0]<heap[k][0])k++
    if(heap[k][0]>=tail[0])break
    heap[j]=heap[k];j=k
   }
   heap[j]=tail
  }
  return first
 }
 let len=Infinity,finish=-1
 if((a.i===b.i&&a.j===b.j&&(a.two||a.t<=b.t))||(a.i===b.j&&a.j===b.i&&a.two))len=dist(a.q,b.q)
 cost.fill(Infinity)
 put(a.j,dist(a.q,at(a.j)),-1)
 if(a.two||a.t===0)put(a.i,dist(a.q,at(a.i)),-1)
 while(heap.length){
  const [estimate,i,d]=pop()
  if(estimate>=len)break
  if(cost[i]!==d)continue
  if(i===b.i||((b.two||b.t===1)&&i===b.j)){len=estimate;finish=i;break}
  const p=at(i)
  for(let k=offsets[i];k<offsets[i+1];k++){
   if(!(edges[k]&mode))continue
   const j=edges[k]>>>4
   put(j,d+dist(p,at(j)),i)
  }
 }
 if(!Number.isFinite(len))return null
 const points=[b.q]
 for(let j=finish;j>=0;j=parent[j])points.push(at(j))
 points.push(a.q)
 const value={mode,points:points.reverse(),length:len,gap:a.gap+b.gap}
 if(cache.size>=80)cache.delete(cache.keys().next().value)
 cache.set(key,value)
 return value
}
let ready
self.onmessage=async({data})=>{
 const {id,legs}=data
 try{
  await (ready??=init())
  const paths=legs.map(([a,b,m])=>path(a,b,m))
  self.postMessage({id,paths})
 }catch(e){self.postMessage({id,error:String(e)})}
}

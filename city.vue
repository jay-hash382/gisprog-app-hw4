<template>
<div class="city" :class="{night:dark}">
<header>
 <b class="brand"><svg width="27" height="27" viewBox="0 0 32 32"><path d="M5 25V12Q5 6 11 6H25M10 25L24 11" stroke="#cc8f19" stroke-width="3" fill="none"/><g fill="currentColor"><circle cx="5" cy="25" r="4"/><circle cx="25" cy="6" r="4"/><circle cx="24" cy="11" r="3"/></g></svg>轉乘 Plan B</b>
 <nav><button v-for="(item,i) in icons" :key="i" :aria-label="item[0]" :title="item[0]" :class="{active:tab===i}" @click="go(i)"><svg viewBox="0 0 24 24"><path :d="item[1]"/></svg></button></nav>
 <span class="spacer"></span><button class="mode" :class="{gold:demo}" @click="toggle" :disabled="offline">{{demo?'快照展示':'切換快照'}}</button>
 <button @click="dark=!dark" title="切換外觀" aria-label="切換外觀">{{dark?'☀':'☾'}}</button><time>{{clock}}</time>
</header>
<div ref="map" class="citymap"></div>
<section ref="panel" class="left" :class="{fold:collapsed,simple:tab===1}">
 <button class="foldbtn" title="收合或展開" @click="collapsed=!collapsed">{{collapsed?'＋':'−'}}</button>
 <div class="eyebrow"><em>TPE · 0{{tab+1}}</em>　{{titles[tab][1]}}</div>
 <h1>{{titles[tab][0]}}</h1>
 <template v-if="!collapsed">
 <div class="status" :class="{warn:demo||info.fallback||info.error||tab===4}">{{tab===4?'歷史快照 · 2026/11/23':(demo||info.fallback?'非即時 · 快照 ':info.error?'更新異常 ':'TDX · ')+(info.time||'載入中')}}</div>
 <small v-if="info.error">{{info.error}}</small>
 <div v-if="tab===1 || tab===3">
  <div class="inputs"><button @click="pick='a'" :class="{gold:pick==='a'}">起</button><input v-model="from" aria-label="起點" @focus="$event.target.select();pick='a';search='a'" @input="search='a'" @keyup.enter="chooseFirst" placeholder="捷運、出口、站名"/><button title="交換" @click="swap">⇅</button></div>
  <div class="inputs"><button @click="pick='b'" :class="{gold:pick==='b'}">終</button><input v-model="to" aria-label="目的地" @focus="$event.target.select();pick='b';search='b'" @input="search='b'" @keyup.enter="chooseFirst" placeholder="選擇目的地"/><button title="收藏行程" @click="save">☆</button></div>
  <div class="found" v-if="search"><button @click="address">以地址或地標搜尋 OSM ↗</button><button v-for="(v,i) in matches" :key="i" @click="choose(v)">{{v[0]}}</button><button @click="search='';from=a[0];to=b[0]">關閉搜尋</button></div>
  <template v-if="tab===1">
  <small>點地圖選{{pick==='a'?'起點':'目的地'}} · 點方案看路線示意</small>
  <p v-if="from!==a[0]||to!==b[0]">請選取搜尋結果以更新行程。</p>
  <template v-else-if="rows.length">
   <div class="alertB" v-if="closest&&closest.d<=radius&&closest.r[4]===0">最近的 {{closest.r[1]}} 沒車，已跳過</div>
   <div class="climate">{{rainTest?'模擬下雨':mm==null?'未計降雨':'起點降雨 '+mm+' mm'}} · {{terrain<0?'缺坡度資料':'站旁最大坡度 '+terrain.toFixed(1)+'°'}}{{terrain>=5?' 偏陡':''}}</div>
   <div class="pref"><button v-for="k in ['一般','最快','少走路','避雨','省錢']" :key="k" :class="{gold:k===pref}" @click="pref=k">{{k}}</button></div>
   <small v-if="offset">延後 {{offset}} 分出發 · 僅調整趕車時間，其他條件固定</small>
   <details v-if="pref==='省錢'" open><summary>自行輸入單趟費用（元）</summary>
   <label class="fee" v-for="(k,i) in ['單車','公車','步行','汽車','機車','捷運']" :key="i">{{k}} <input type="number" min="0" placeholder="未填" v-model.number="cost[i]" :disabled="i===2"/></label>
   <small>含停車、油錢或票價，未填排後；非官方票價。</small></details>
   <button v-for="(p,i) in plans" :key="p.id" class="trip" :class="{current:p.id===chosen.id}" :disabled="!p.pts" @click="choice=p.id;draw()">
   <b>{{p.title}} <em v-if="!i">推薦</em></b><strong>{{p.pts?'約 '+p.time+' 分':'—'}}</strong>
   <small v-if="p.past" style="color:var(--gold)">{{p.past}}</small>
   <small>{{p.note}}<span v-if="pref==='省錢'"> · {{Number.isFinite(p.price)?p.price+' 元':'費用未知'}}</span><span v-if="p.reason"> · {{p.reason}}</span></small>
   <small v-if="p.id===chosen.id">{{p.detail}}</small></button>
   <details><summary>現在走，還是晚點出發？</summary>
   <div class="pref"><button v-for="m in [0,10,20]" :key="m" :class="{gold:offset===m}" @click="offset=m">{{m?'＋'+m+' 分':'現在'}}</button></div>
   <small>行程 {{plans[0].time}} 分 · 從現在算約 {{offset+plans[0].time}} 分。只推算能否趕上已知公車；無下一班資料時暫估等 8 分。車位與天氣固定，非預測。</small></details>
   <details><summary>為什麼推薦{{plans[0].title}}？</summary>
   <p>{{pref==='省錢'?'雨天和自備車限制優先，其餘按自填費用由低到高排列。':pref==='一般'?'先避開餘量低、車位未知和站旁陡坡，再比較完整時間。':pref==='最快'?'依估計總時間排列，仍避開雨天騎乘。':'先避開餘量和坡度風險，再選步行時間短的方案。'}}{{wet||pref==='避雨'?' 機車與單車暫不推薦。':''}}</p>
   <p v-for="p in plans.slice(1)" :key="p.id">{{p.title}} · {{p.reason||(!p.pts?p.note:'步行 '+p.walk+' 分，合計 '+p.time+' 分')}}</p>
   </details>
   <small>{{busStamp}} · 粗估，非導航<br>市府停車 · {{lots[2]}}</small>
  </template>
  <details><summary>調整偏好與估算方式</summary>
  <label><input type="checkbox" v-model="rainTest"/> 模擬下雨</label>　
  <label><input type="checkbox" v-model="car"/> 有汽車</label>　
  <label><input type="checkbox" v-model="scooter"/> 有機車</label>
  <p>接駁半徑 {{radius}} m。步行與單車直線 × 1.25，時速 4.5、13.8 km。公車站間折線 × 1.15，時速 15 km，缺資料或趕不上暫估等 8 分鐘。捷運限臺北市內路網，每站間 2 分、每線候車 4 分、轉線步行 3 分、進出站合計 2 分。未核對末班或服務異常。</p>
  <p>假設自備車在起點。汽機車距離用直線 × 1.35，時速 21、23.4 km，停車 5、3 分。格數只加總有回報的場站，未含所有路邊格。未計塞車、單行道、費率及車種禁行。</p>
  <p>低於 3 輛或格視為餘量低，站旁地形達 5° 提醒。即時模式用 Open-Meteo 起點降水估計。快照日期不同，只供試算。</p>
  </details></template>
  <details :open="tab===3"><summary>範圍與詳細路線</summary>
  <div class="tools"><button v-for="n in [300,500,800]" :key="n" :class="{gold:radius===n}" @click="radius=n">{{n}} m</button><button @click="safe=!safe" :class="{gold:safe}">優先餘裕</button></div>
  <p v-if="tab===1">起點可借 {{options.rent.length}} 站 · 終點可還 {{options.ret.length}} 站</p>
  <button class="action" @click="fit();collapsed=!wide">查看兩端範圍 ↗</button>
  <button class="action" v-if="tab===1&&options.pair" :disabled="busy" @click="road(false)">查步行＋騎車路網 ↗</button>
  <button class="action" :disabled="busy" @click="road(true)">查全程步行 ↗</button>
  <label>希望抵達　<input type="time" v-model="deadline"/></label><p>{{departure}}</p>
  <small>{{routeNote}}</small></details>
 </div>
 <template v-else-if="tab===4">
   <p>11 月 23 日 · 13 份觀測</p><div class="big">{{frame[0]}}</div>
   <input type="range" min="0" max="12" v-model.number="idx"/>
   <button class="action" @click="playing=!playing">{{playing?'暫停':'播放快照'}}　{{idx+1}} / 13</button>
   <small>橘色空車、青色有車、灰色無有效觀測。沿用內附位置，無法顯示缺座標站。</small>
   <button class="action" @click="go('history')">行政區逐時比較 →</button>
 </template>
 <template v-else-if="tab===5">
   <p>收藏儲存在這台裝置的瀏覽器。選定起終點後按 ☆ 即可加入。</p>
   <button class="action" @click="go(1)">規劃新行程 →</button>
 </template>
 <template v-else>
   <p>臺北市 · YouBike 2.0</p>
   <div v-if="tab===2" class="tools"><select v-model="district" @change="filterMap"><option>全市</option><option v-for="d in districts" :key="d">{{d}}</option></select><select v-model="filter" @change="filterMap"><option>所有站</option><option>有車</option><option>有位</option><option>空車</option><option>滿站</option></select></div>
   <div class="inputs"><input placeholder="搜尋捷運站、出口或借車站" v-model="keyword" @input="search='k'" @focus="search='k'" @keyup.enter="chooseFirst"/></div>
   <div class="found" v-if="search"><button @click="address">以地址或地標搜尋 OSM ↗</button><button v-for="(v,i) in matches" :key="i" @click="choose(v)">{{v[0]}}</button><button @click="search=''">關閉搜尋</button></div>
   <div class="metrics"><div><small>可借車輛</small><div class="big">{{stats.bikes.toLocaleString()}}</div></div><div><small>可還空位</small><div class="big">{{stats.slots.toLocaleString()}}</div></div></div>
   <div class="meter"><i :style="{width:stats.rate+'%'}"></i></div>
   <div class="spread"><span>空車 {{stats.empty}}</span><span>{{visible.length}} 站</span><span>滿站 {{stats.full}}</span></div>
   <button class="action" @click="go(1)">規劃轉乘　→</button>
   <button v-if="tab===2" class="action" @click="go('bike')">行政區與站點清單 →</button>
 </template>
 <div class="tools"><button @click="locate">◎ 定位</button><button @click="layers=!layers">圖層</button><button @click="help=!help">使用限制</button></div>
 <div v-if="layers" class="tools"><label v-for="(name,k) in layerNames" :key="k"><input type="checkbox" v-model="show[k]"/> {{name}}</label></div>
 <p v-if="notice">{{notice}}</p>
 </template>
</section>
<aside v-if="tab!==1" :class="{open:open}">
 <button class="handle" @click="open=!open">{{open?'收合 ↓':'查看 '+titles[tab][0]+' 詳情 ↑'}}</button>
 <template v-if="open||wide">
 <article v-if="selected"><h4>{{selected[0]}}<button @click="selected=null">×</button></h4>
 <p>{{selected[3]}}</p><div class="tools"><button @click="setPoint(selected,'a')">設為起點</button><button @click="setPoint(selected,'b')">設為終點</button></div></article>
 <template v-if="tab===0||tab===2">
 <article v-for="(g,j) in lists" :key="j"><h4>{{g[0]}}<span>{{g[1].length}} 站</span></h4>
 <button v-for="r in g[1].slice(0,5)" :key="r[0]" class="line" @click="station(r)">{{r[1]}}<b>{{r[4]}} / {{r[5]}}</b></button></article>
 <article><h4>站點觀測 <span>可借 / 可還</span></h4><p>選擇地圖光點查看車況與周邊地形。</p><button class="action" @click="weather">查地圖中心天氣 ↗</button><p>{{sky}}</p></article>
 </template>
 <template v-if="tab===1||tab===3">
 <article v-if="tab===1"><h4>01　YouBike <span>{{safe?'餘裕優先':'少走路'}}</span></h4>
 <template v-if="options.pair">
 <div v-for="(r,i) in options.pair" :key="i" class="leg">
 <small>{{i?'還車':'借車'}} · 距地標 {{Math.round(r.d)}} m</small>
 <button class="line" @click="station(r.row)">{{r.row[1]}}<b>{{i?r.row[5]+' 格':r.row[4]+' 輛'}}</b></button>
 <small v-if="r.exit">鄰近 {{r.exit[0]}}</small>
 <small v-if="r.qty<=2">　餘量低</small>
 </div><p>{{bikeEstimate}} · 虛線為示意</p>
 <button class="action" @click="track=!track;previous=pairKey;change=''">{{track?'結束監看':'監看這組備案'}}</button><p>{{change}}</p>
 </template><p v-else>目前找不到不同站的借還組合，試試放大範圍或下方公車。</p>
 <div v-for="v in alternatives" :key="v.row[0]"><button class="line" @click="station(v.row)">備選 · {{v.row[1]}}<b>{{v.qty}} 輛</b></button></div>
 </article>
 <article><h4>直達公車 <span>{{buses.length}} 組</span></h4>
 <small>{{busStamp}}</small><p v-if="tab===3&&fleet.length">公車 GPS · {{fleet[1]?'市府':'快照'}} {{fleet[0]}}<br>藍點為車輛回報，黃點為兩端附近站牌。</p>
 <p v-if="!buses.length">目前範圍未找到同方向直達站序。</p>
 <button v-for="r in buses.slice(0,5)" :key="r.key" class="bus" @click="busPath(r)"><strong>{{r.name}}</strong>　{{r.eta}}<br>{{r.start[2]}} → {{r.end[2]}}<br><small>兩端直線 {{Math.round(r.walk)}} m · 點選看站序</small></button>
 </article>
 <article><button class="action" @click="weather">查看中心點天氣 ↗</button><p>{{sky}}</p><h4>步行與轉乘</h4><p>兩地直線 {{(dist(a,b)/1000).toFixed(2)}} km</p><a :href="link" target="_blank" rel="noopener">Google 地圖查交通與費用 ↗</a></article>
 </template>
 <article v-if="tab===4"><h4>空車站點 <span>{{frame[0]}}</span></h4><div class="big">{{Object.values(frame[1]).filter(Boolean).length}}</div><p>全部有效站 {{Object.keys(frame[1]).length}} 站</p><p>空車站數變化</p>
 <div class="bars"><button v-for="(f,i) in frames" :key="i" :title="f[0]" :class="{gold:idx===i}" @click="idx=i" :style="{height:Math.min(100,Object.values(f[1]).filter(Boolean).length/3)+'%'}"></button></div></article>
 <article v-if="tab===5"><h4>我的通勤 <span>{{saved.length}}</span></h4><p v-if="!saved.length">尚無收藏行程</p>
 <div class="spread" v-for="(v,i) in saved" :key="i"><button class="line" @click="restore(v)">{{v[0][0]}} → {{v[1][0]}}</button><button @click="remove(i)">刪除</button></div></article>
 </template>
</aside>
<div class="legend" v-if="tab!==4&&tab!==1"><span>可借</span><i></i> 0　1–2　3–9　10+　灰：停用／未知</div>
<div v-if="help" class="explain"><button @click="help=false">關閉 ×</button><h2>資料與使用限制</h2>
<p>TDX 臺北市 YouBike｜{{info.first}} ～ {{info.time}}（UTC+8）。即時模式每 10 分鐘最多更新一次，快照非即時。合計只計營運中有效數值。車輛與空位無法預留。</p>
<p>捷運代表點來自 2026/10/23 課堂 TDX 資料。臺北市資料大平臺提供出口、站序與到站預估。公車依同路線同方向的先後站序搜尋，可能有區間車與停駛，未保證趕得上。示意線不代表道路。</p>
<p>起終點以直線距離篩選。餘裕模式優先兩端都至少有 3 輛或格的方案。地形來自 HW9 20 m DEM，不是道路坡度。歷史回放用 11/23 車況及內附座標，沒有推估快照間的狀態。</p>
<p>地址搜尋僅在按下後傳給 OpenStreetMap Nominatim。定位僅經同意取得。查路線會送出端點座標到 routing.openstreetmap.de，即時比較會傳起點約略座標，手動查天氣會送地圖中心到 Open-Meteo。底圖需要網路。資料依政府資料開放授權條款第 1 版，路網 © OpenStreetMap contributors。</p></div>
</div>
</template>
<script>
module.exports={
 data(){return {
 cost:[null,null,0,null,null,null],offset:0,pref:"一般",car:true,scooter:true,lots:[[],{},"讀取中"],choice:-1,mm:null,rainTest:false,tab:1,demo:true,dark:false,wide:true,open:false,help:false,collapsed:false,clock:'',notice:'',layers:false,selected:null,
 icons:[['城市總覽','M2 5l6-3 8 3 6-3v17l-6 3-8-3-6 3zM8 2v17M16 5v17'],['智慧轉乘','M6 20a3 3 0 1 1 0-6 3 3 0 1 1 0 6M18 10a3 3 0 1 1 0-6 3 3 0 1 1 0 6M9 17h8a2.5 2.5 0 0 0 0-5H7a2.5 2.5 0 0 1 0-5h8'],['自行車','M5 20a4 4 0 1 1 0-8 4 4 0 1 1 0 8M19 20a4 4 0 1 1 0-8 4 4 0 1 1 0 8M5 16l4-8h7l-5 8H5m6 0L8 5H5m14 11L15 4h3'],['大眾運輸','M5 4Q12 1 19 4v13H5zM5 11h14M8 14h1m6 0h1M9 17l-4 5m10-5 4 5M8 20h8'],['歷史回放','M3 4v6h6M3 10a9 9 0 1 1 1 7M12 7v6l4 2'],['收藏','M6 3h12v18l-6-5-6 5z']],
 titles:[['臺北市','TAIPEI  /  MOBILITY'],['轉乘 Plan B','TRANSFER'],['YouBike 2.0','BIKE SHARE'],['公車 × 捷運','TRANSIT'],['城市回放','REPLAY'],['我的通勤','SAVED TRIPS']],
 fleet:[],district:'全市',filter:'所有站',info:{},rows:[],net:{metro:[],exits:[],stops:{},height:{}},bus:[],frames:[],idx:0,playing:false,keyword:'',search:'',pick:'a',safe:false,radius:500,
 a:['科技大樓',25.02612,121.543462],b:['大安森林公園',25.0334,121.535],from:'科技大樓',to:'大安森林公園',saved:[],sky:'',routeNote:'',track:false,previous:'',change:'',
 show:{bike:true,metro:true,exit:false,bus:false},layerNames:{bike:'單車',metro:'捷運',exit:'出口',bus:'公車'}
 }},
 computed:{
 rail(){
 const lines=[
 ['文湖','動物園 木柵 萬芳社區 萬芳醫院 辛亥 麟光 六張犁 科技大樓 大安 忠孝復興 南京復興 中山國中 松山機場 大直 劍南路 西湖 港墘 文德 內湖 大湖公園 葫洲 東湖 南港軟體園區 南港展覽館'],
 ['板南','龍山寺 西門 台北車站 善導寺 忠孝新生 忠孝復興 忠孝敦化 國父紀念館 市政府 永春 後山埤 昆陽 南港 南港展覽館'],
 ['淡水信義','廣慈/奉天宮 象山 台北101/世貿 信義安和 大安 大安森林公園 東門 中正紀念堂 台大醫院 台北車站 中山 雙連 民權西路 圓山 劍潭 士林 芝山 明德 石牌 唭哩岸 奇岩 北投 復興崗 忠義 關渡'],
 ['新北投支','新北投 北投'],
 ['松山新店','景美 萬隆 公館 台電大樓 古亭 中正紀念堂 小南門 西門 北門 中山 松江南京 南京復興 台北小巨蛋 南京三民 松山'],
 ['中和新蘆','古亭 東門 忠孝新生 松江南京 行天宮 中山國小 民權西路 大橋頭']]
 const names=new Map(this.net.metro.map(p=>[p[0],p])),graph=new Map()
 for(let [line,list] of lines){
 let prev
 for(let n of list.split(' ')){
 if(!graph.has(n))graph.set(n,[])
 if(prev&&names.has(prev)&&names.has(n)){
 graph.get(prev).push([n,line]);graph.get(n).push([prev,line])}
 prev=n}}
 const q=[],best=new Map(),routes=[]
 for(const [n,p] of names){
 let d=this.dist(this.a,p)
 if(d<=this.radius)q.push({n,t:Math.ceil(d/60)+4,path:[p],lines:[],d})}
 while(q.length){
 q.sort((a,b)=>b.t-a.t)
 let v=q.pop(),key=v.n+v.line
 if(best.has(key))continue
 best.set(key,v.t)
 let end=this.dist(this.b,names.get(v.n))
 if(v.path.length>1&&end<=this.radius){
 let time=v.t+Math.ceil(end/60)+2
 routes.push({id:5,title:'捷運',time,walk:Math.ceil(v.d/60)+Math.ceil(end/60)+2+3*(v.lines.length-1),
 note:v.lines.join(' → ')+' · 每線估等 4 分',
 detail:v.path[0][0]+' → '+v.n+' · 兩端直線 '+Math.round(v.d)+' / '+Math.round(end)+' m · '+(v.path.length-1)+' 站',
 pts:[this.a,...v.path,this.b]})}
 for(let [n,line] of graph.get(v.n)||[]){
 let p=names.get(n)
 if(v.path.includes(p))continue
 q.push({n,line,d:v.d,t:v.t+2+(v.line&&v.line!==line?7:0),path:[...v.path,p],lines:v.line===line?v.lines:[...v.lines,line]})}}
 return routes.sort((a,b)=>a.time-b.time)[0]||{id:5,title:'捷運',note:'兩端範圍內無市內接駁組合'}},
 motors(){
 return ['汽車','機車'].map((title,i)=>{
 let near=[this.a,this.b].map(p=>this.lots[0].filter(r=>r[4+i]>0).map(r=>{
 let n=Number(this.lots[1][r[3]]?.[i]??-1)
 return {r,d:this.dist(p,r),n:n>=0&&n<=r[4+i]?n:null}
 }).filter(v=>v.d<=this.radius).sort((x,y)=>x.d-y.d))
 const sum=vs=>vs.some(v=>v.n!=null)?vs.reduce((t,v)=>t+(v.n||0),0)+' 格':'未知'
 let end=near[1],lot=end.find(v=>v.n>0)||end.find(v=>v.n==null)
 const id=i+3,note='起點 '+sum(near[0])+' · 終點 '+sum(end)
 const prior=v=>{
 let n=this.lots[3]?.[v.r[3]]?.[i]
 return Number.isInteger(n)&&n>=0&&n<=v.r[4+i]?n:null
 }
 const old=near.map(group=>sum(group.map(v=>({n:prior(v)}))))
 const past=this.lots[3]&&old.some(v=>v!=='未知')?'上次回報（非即時）'+this.lots[4]+' · 起點 '+old[0]+' · 終點 '+old[1]:''
 if(!lot)return {id,title,past,note:end.length?'已回報停車場皆滿':'附近無收錄場站'}
 const walk=Math.ceil(lot.d/60),drive=Math.ceil(this.dist(this.a,lot.r)*1.35/(i?390:350)),park=i?3:5
 return {id,title,past,walk,uncertain:lot.n==null,low:lot.n<3&&lot.n!=null,note,time:drive+park+walk,
 detail:lot.r[0]+' · '+(lot.n==null?(prior(lot)==null?'餘位未知':'上次剩 '+prior(lot)+' 格，現況未知'):'剩 '+lot.n+' 格')+' · 行駛 '+drive+'＋停車 '+park+'＋走 '+walk+' 分（'+Math.round(lot.d)+' m）'+(this.pref==='省錢'&&lot.r[6]?' · 場站費率節錄：'+lot.r[6]:''),pts:[this.a,lot.r,this.b]}
 })},
 closest(){return this.activeRows.map(r=>({r,d:this.dist(this.a,this.pt(r))})).sort((x,y)=>x.d-y.d)[0]},
 wet(){return this.rainTest||this.mm>0},
 terrain(){return Math.max(-1,...(this.options.pair||[]).map(v=>this.net.height[v.row[0]]?.[1]??-1))},
 plans(){
 const walk=m=>Math.ceil(m*1.25/75),rain=this.wet,steep=this.terrain>=5
 const time=walk(this.dist(this.a,this.b))
 let out=[{id:2,title:'步行',time,walk:time,note:'全程步行 · 不用等車',pts:[this.a,this.b]}]
 let pair=this.options.pair
 if(pair){
 let [x,y]=pair,p=this.pt(x.row),q=this.pt(y.row),w=walk(x.d)+walk(y.d),ride=Math.ceil(this.dist(p,q)*1.25/230),t=w+ride+2,low=Math.min(x.qty,y.qty)<3
 out.push({id:0,title:'YouBike',time:t,walk:w,low,steep,note:'走 '+w+' · 騎 '+ride+' · 借還 2 分'+(low?' · 餘量低':''),detail:x.row[1]+'（'+x.qty+' 輛） → '+y.row[1]+'（'+y.qty+' 格）',pts:[this.a,p,q,this.b]})
 }else out.push({id:0,title:'YouBike',note:'範圍內無可用借還組合'})
 let bus=this.buses.map(r=>{
 let stops=this.net.stops[r.key].filter(s=>s[0]>=r.start[0]&&s[0]<=r.end[0]).map(s=>[s[2],s[3],s[4]])
 let m=stops.slice(1).reduce((n,s,i)=>n+this.dist(stops[i],s),0)
 let first=walk(this.dist(this.a,stops[0])),w=first+walk(this.dist(this.b,stops.at(-1))),ride=Math.ceil(m*1.15/250)
 let eta=(this.bus[2]?.[r.start[1]]??-1)-60*this.offset,guess=eta<0||eta<first*60,wait=guess?8:Math.ceil(eta/60)-first,t=w+wait+ride
 return {id:1,title:'公車 '+r.name,time:t,walk:w,note:'走 '+w+' · 等 '+wait+(guess?'（假設）':'')+' · 搭 '+ride+' 分',detail:(guess?'':('約 '+Math.ceil(eta/60)+' 分到站 · '))+Math.round(r.walk)+' m 接駁 · '+r.start[2]+' → '+r.end[2],pts:[this.a,...stops,this.b]}
 }).sort((a,b)=>a.time-b.time)[0]
 out.push(bus||{id:1,title:'公車',note:'範圍內找不到直達公車'})
 out.push(...this.motors,this.rail)
 const rows=out.map(p=>{
 let why=[]
 if(!p.pts)return {...p,group:3}
 if(p.id===3&&!this.car||p.id===4&&!this.scooter)return {...p,group:2,reason:'未使用此車種'}
 if((rain||this.pref==='避雨')&&[0,4].includes(p.id))return {...p,group:2,reason:'雨天不建議騎乘'}
 if(p.uncertain)why.push('無法確認餘位')
 if(p.low)why.push('餘量低')
 if(p.steep)why.push('站旁較陡')
 return {...p,group:why.length&&this.pref!=='最快'?1:0,reason:why.join('、')}
 })
 for(const p of rows){
 let n=this.cost[p.id];p.price=Number.isFinite(n)&&n>=0?n:Infinity
 if(this.pref==='省錢'&&p.group===1)p.group=0
 }
 return rows.sort((a,b)=>a.group-b.group||(this.pref==='省錢'?a.price-b.price:0)||(this.pref==='少走路'||this.pref==='避雨'?a.walk-b.walk:0)||a.time-b.time)},
 chosen(){return this.plans.find(p=>p.id===this.choice&&p.pts)||this.plans[0]},

 frame(){return this.frames[this.idx]||['—',{}]},
 districts(){return [...new Set(Object.values(this.net.districts||{}))].filter(Boolean).sort()},
 visible(){return this.tab!==2?this.rows:this.rows.filter(r=>(this.district==='全市'||this.net.districts?.[r[0]]===this.district)&&(this.filter==='所有站'||(r[6]===1&&({'有車':r[4]>0,'有位':r[5]>0,'空車':r[4]===0,'滿站':r[5]===0})[this.filter])))},
 activeRows(){return this.visible.filter(r=>r[6]===1)},
 stats(){let bikes=0,slots=0,empty=0,full=0;for(const r of this.activeRows){bikes+=Math.max(0,r[4]);slots+=Math.max(0,r[5]);empty+=r[4]===0;full+=r[5]===0}return {bikes,slots,empty,full,rate:100*bikes/(bikes+slots||1)}},
 lists(){return [['無車可借',this.activeRows.filter(r=>r[4]===0).sort((a,b)=>b[5]-a[5])],['無位可還',this.activeRows.filter(r=>r[5]===0).sort((a,b)=>b[4]-a[4])]]},
 matches(){let term=(this.search==='a'?this.from:this.search==='b'?this.to:this.keyword).replaceAll('臺','台').trim()
 return [...this.net.metro,...this.net.exits,...this.rows.map(r=>[r[1],r[2],r[3]]),...this.stopList].filter(v=>v[0].replaceAll('臺','台').includes(term)).slice(0,7)},
 stopList(){let m=new Map();for(let group of Object.values(this.net.stops))for(let s of group)m.set(s[2]+s[3],[s[2],s[3],s[4]]);return [...m.values()]},
 options(){
 const around=(p,k)=>this.activeRows.filter(r=>r[k]>0).map(row=>({row,d:this.dist(p,this.pt(row)),qty:row[k]})).filter(v=>v.d<=this.radius).sort((x,y)=>x.d-y.d)
 const rent=around(this.a,4),ret=around(this.b,5)
 let pair=null,best=Infinity
 for(let x of rent)for(let y of ret){
 if(x.row[0]===y.row[0])continue
 let score=x.d+y.d+(this.safe&&Math.min(x.qty,y.qty)<3?5000:0)
 if(score<best){best=score;pair=[x,y]}}
 if(pair)pair.forEach((r,i)=>{let m=i?this.b:this.a
 r.exit=this.net.exits.filter(e=>e[0].replaceAll('臺','台').startsWith(m[0].replaceAll('臺','台')+'站出口')&&this.dist(e,m)<800).sort((x,y)=>this.dist(x,this.pt(r.row))-this.dist(y,this.pt(r.row)))[0]})
 return {rent,ret,pair}},
 alternatives(){return this.options.rent.filter(r=>!this.options.pair?.some(p=>p.row[0]===r.row[0])).slice(0,2)},
 pairKey(){return this.options.pair?.map(v=>v.row[0]).join('/')||''},
 bikeEstimate(){let [x,y]=this.options.pair;return '兩端直線合計 '+Math.round(x.d+y.d)+' m · 騎車段直線 '+(this.dist(this.pt(x.row),this.pt(y.row))/1000).toFixed(2)+' km'},
 link(){return 'https://www.google.com/maps/dir/?api=1&origin='+this.a.slice(1,3).join(',')+'&destination='+this.b.slice(1,3).join(',')+'&travelmode=transit'},
 busStamp(){return this.bus.length?(this.bus[1]?'市府預估 ':'歷史班次 · 非即時 ')+this.bus[0]:'讀取公車資料中'},
 buses(){
 let result=[]
 for(let [key,group] of Object.entries(this.net.stops)){
 let start=null,d=Infinity,best=null
 for(let s of group){
 let p=[s[2],s[3],s[4]],end=this.dist(p,this.b)
 if(start&&s[0]>start[0]&&end<=this.radius&&(!best||end+d<best.walk)){
 let secs=this.bus[2]?.[start[1]]
 best={start,end:s,key,name:this.net.routes[key.split(':')[0]],walk:end+d,eta:secs==null?'無預估':Math.ceil(secs/60)+' 分到站'}}
 let walk=this.dist(p,this.a)
 if(walk<=this.radius&&walk<d){start=s;d=walk}
 }
 if(best)result.push(best)}
 return result.sort((x,y)=>x.walk-y.walk)}
 },
 watch:{offset(){this.choice=-1;this.draw()},cost:{deep:true,handler(){this.choice=-1;this.draw()}},
 parking(){this.read('parking')},pref(){this.choice=-1;this.draw()},car(){this.choice=-1;this.draw()},scooter(){this.choice=-1;this.draw()},collapsed(){if(this.tab===1)this.fit()},
 rainTest(){this.choice=-1;this.draw()},mm(){this.draw()},
 gps(){this.read('gps')},bikes(){this.read('bikes')},network(){this.read('network')},replay(){this.read('replay')},arrivals(){this.read('arrivals')},
 show:{deep:true,handler(){this.draw()}},idx(){this.draw()},safe(){this.draw()},radius(){this.fit()},
 pairKey(k){if(this.track&&this.previous!==k){this.change='原組合已改變，請確認新方案';this.previous=k}},
 },
 methods:{
 rain(){
 clearTimeout(this.rainTimer);this.mm=null
 const key=this.rainKey=Symbol()
 if(this.demo||this.tab!==1)return
 this.rainTimer=setTimeout(async()=>{
 try{const r=await fetch('https://api.open-meteo.com/v1/forecast?latitude='+this.a[1].toFixed(2)+'&longitude='+this.a[2].toFixed(2)+'&current=precipitation',{signal:AbortSignal.timeout(6000)})
 const value=(await r.json()).current.precipitation
 if(key===this.rainKey&&Number.isFinite(value))this.mm=value
 }catch{}},650)
 },
 async read(key){
 let raw=this[key]
 if(!raw){if(key==='parking')this.lots=[[],{},'讀取中'];if(key==='gps')this.fleet=[];if(key==='arrivals')this.bus=[];return}
 let data=JSON.parse(await new Response(new Blob([Uint8Array.from(atob(raw),c=>c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'))).text())
 if(this[key]!==raw||this.dead)return
 if(key==='parking')this.lots=data
 if(key==='bikes'){this.info=data;this.rows=data.rows}
 if(key==='network'){this.net=data;this.b=data.metro.find(v=>v[0]===this.to)||this.b}
 if(key==='arrivals')this.bus=data
 if(key==='gps')this.fleet=data
 if(key==='replay')this.frames=data
 this.draw()
 },
 go(i){
 this.mode=i+':'+Number(this.demo)
 if(typeof i==='string')return
 this.$refs.panel?.scrollTo(0,0);this.tab=i;this.choice=-1;this.rain();this.playing=false;this.search='';this.selected=null;this.open=false;this.collapsed=false;this.layers=false;this.notice=''
 this.show.bus=i===3;this.show.exit=i===3;this.show.bike=i!==3
 if(i===1||i===3)this.fit();else{this.map?.setView([25.047,121.539],13);this.draw()}
 },
 toggle(){if(!this.offline){this.demo=!this.demo;this.lots=[[],{},'讀取中'];this.bus=[];this.fleet=[];this.rows=[];this.info={};this.go(this.tab)}},
 pt(r){return [r[1],r[2],r[3]]},
 ll(p){return [p[1],p[2]]},
 dist(p,q){let rad=Math.PI/180;return 12742000*Math.asin(Math.sqrt(Math.sin((p[1]-q[1])*rad/2)**2+Math.cos(p[1]*rad)*Math.cos(q[1]*rad)*Math.sin((p[2]-q[2])*rad/2)**2))},
 filterMap(){this.draw();if(this.visible.length)this.map?.fitBounds(this.visible.map(r=>[r[2],r[3]]),{maxZoom:15})},
 async address(){
 const field=this.search,term=field==='a'?this.from:field==='b'?this.to:this.keyword
 if(!term.trim()||Date.now()-(this.lastAddress||0)<1500)return
 this.lastAddress=Date.now()
 try{
 const res=await fetch('https://nominatim.openstreetmap.org/search?format=jsonv2&countrycodes=tw&bounded=1&viewbox=121.4,25.23,121.69,24.92&limit=1&q='+encodeURIComponent(term))
 const [pt]=await res.json()
 if(this.search!==field)return
 this.choose([pt.name||term,+pt.lat,+pt.lon]);this.notice='OSM · '+pt.display_name
 }catch{this.notice='地址未找到，請改用地圖選點。';this.search=''}},
 chooseFirst(){if(this.matches.length)this.choose(this.matches[0])},
 choose(v){if(this.search==='k'){this.keyword=v[0];this.select(v);this.map?.setView(this.ll(v),16)}else this.setPoint(v,this.search);this.search=''},
 setPoint(v,k){this.search="";this[k]=v.slice(0,3);this.from=this.a[0];this.to=this.b[0];this.pick=k==='a'?'b':'a';this.track=false;this.go(this.tab===3?3:1)},
 swap(){let v=this.a;this.a=this.b;this.b=v;this.setPoint(this.a,'a')},
 restore(v){this.b=v[1];this.setPoint(v[0],'a')},
 save(){if(!this.saved.some(s=>JSON.stringify(s)===JSON.stringify([this.a,this.b])))this.saved.push([this.a,this.b]);this.persist();this.notice='已收藏這趟行程'},
 remove(i){this.saved.splice(i,1);this.persist()},
 persist(){try{localStorage.setItem('pb-trips',JSON.stringify(this.saved))}catch{this.notice='瀏覽器未允許儲存'}},
 locate(){if(!navigator.geolocation){this.notice='此裝置不支援定位';return}
 navigator.geolocation.getCurrentPosition(p=>this.setPoint(['目前位置',p.coords.latitude,p.coords.longitude],'a'),()=>this.notice='無法定位，請在地圖點選起點。',{timeout:9000})},
 select(p){if(this.tab===1){this.setPoint(p,this.pick);return}this.selected=p;this.open=true},
 station(r){let h=this.net.height[r[0]]
 this.select([...this.pt(r),(r[6]===1?'借 '+(r[4]??'—')+' 輛 · 還 '+(r[5]??'—')+' 格':'暫停或未知')+(h?' · 地形 '+(h[0]??'—')+' m ／ '+(h[1]??'—')+'°':'')])
 this.map?.setView([r[2],r[3]],16)},
 fit(){this.routeNote='';this.draw();this.map?.fitBounds([this.ll(this.a),this.ll(this.b)],{paddingTopLeft:this.wide?[Math.min(435,innerWidth*.48),60]:[38,this.collapsed?110:this.tab===1?Math.min(innerHeight-140,Math.floor(innerHeight*.64)+80):Math.floor(innerHeight*.46)],paddingBottomRight:this.wide?[this.tab===1?55:Math.min(355,innerWidth*.32),65]:[38,90],maxZoom:15})},
 busPath(r){let pts=this.net.stops[r.key].filter(s=>s[0]>=r.start[0]&&s[0]<=r.end[0]).map(s=>[s[3],s[4]])
 this.draw();this.L.polyline(pts,{color:'#146e85',weight:4,dashArray:'5 6'}).addTo(this.group);this.map.fitBounds(pts,{padding:[50,50]});this.notice=r.name+' · '+pts.length+' 站，站序示意';this.open=false},
 async weather(){try{let c=this.map.getCenter();let res=await fetch('https://api.open-meteo.com/v1/forecast?latitude='+c.lat.toFixed(3)+'&longitude='+c.lng.toFixed(3)+'&current=temperature_2m,precipitation,wind_speed_10m&timezone=Asia%2FTaipei')
 let q=(await res.json()).current;this.sky=q.time+' · '+q.temperature_2m+'°C · '+q.precipitation+' mm · '+q.wind_speed_10m+' km/h · Open-Meteo 模式估計'+(q.precipitation>0?' · 有降水，建議比較公車':'')
 }catch{this.sky='天氣暫時無法取得'}},
 async road(walkOnly=false){
 if(this.busy)return;this.busy=true
 const pair=walkOnly||this.tab===3?null:this.options.pair
 const parts=pair?[[this.a,this.pt(pair[0].row),'foot'],[this.pt(pair[0].row),this.pt(pair[1].row),'bike'],[this.pt(pair[1].row),this.b,'foot']]:[[this.a,this.b,'foot']]
 this.draw();let id=this.gen;this.routeNote='路網查詢中…'
 try{
 const routes=[]
 for(let [p,q,mode] of parts){
 let coords=[p,q].map(v=>v[2]+','+v[1]).join(';')
 let res=await fetch('https://routing.openstreetmap.de/routed-'+mode+'/route/v1/driving/'+coords+'?overview=full&geometries=geojson',{signal:AbortSignal.timeout(9000)})
 let r=(await res.json()).routes[0]
 if(!r)throw Error('無路線')
 if(this.gen!==id)return
 routes.push([r,mode])
 if(routes.length<parts.length)await new Promise(resolve=>setTimeout(resolve,1100))
 }
 if(this.gen!==id)return
 for(let [r,m] of routes)this.L.geoJSON(r.geometry,{style:{color:m==='bike'?'#068775':'#c67318',weight:5}}).addTo(this.group)
 this.mins=Math.ceil(routes.reduce((v,[r])=>v+r.duration,0)/60)
 this.routeNote=routes.map(([r,m])=>(m==='bike'?'騎':'走')+Math.round(r.distance)+'m').join(' › ')+' · 約 '+Math.ceil(routes.reduce((v,[r])=>v+r.duration,0)/60)+' 分，不含借還等待 · OSRM'
 }catch{this.routeNote='路網暫無法取得，顯示直線距離。'}finally{this.busy=false}},
 draw(){
 if(!this.map)return
 this.gen++;this.routeNote='';this.mins=0
 let L=this.L,g=this.group;g.clearLayers()
 const dot=(p,color,size,cb)=>L.circleMarker(p,{radius:size,weight:.7,color:'#263847',fillColor:color,fillOpacity:.9}).on('click',cb).addTo(g)
 if(this.show.bike)for(let r of this.visible){
 if(this.tab===1&&(this.chosen.id!==0||Math.min(this.dist(this.a,this.pt(r)),this.dist(this.b,this.pt(r)))>this.radius))continue
 let v=this.tab===4?(this.frame[1][r[0]]==null?null:this.frame[1][r[0]]?0:6):r[6]===1?r[4]:null
 dot([r[2],r[3]],v==null?'#b4bac1':v===0?'#ee6645':v<=2?'#ffb346':v<10?'#69c9ac':'#53bcd9',v==null?2:v===0?5:3.7,()=>this.tab===4?this.select([...this.pt(r),v==null?'無觀測':v===0?'空車':'有車']):this.station(r))}
 for(let [k,list,color] of [['metro',this.net.metro,'#213a5a'],['exit',this.net.exits,'#ac72c2'],['bus',this.show.bus?this.stopList:[],'#f9d26b']]){
 if(this.show[k])for(let p of list){
 if(this.tab===1&&k==='metro'&&this.chosen.id!==5)continue
 if(k==='bus'&&this.dist(this.a,p)>1800&&this.dist(this.b,p)>1800)continue
 dot(this.ll(p),color,k==='metro'?6:4,()=>this.select([...p.slice(0,3),this.layerNames[k]+(k==='exit'?' · 無障礙標示 '+p[3]:'')]))}}
 if(this.tab===3&&this.fleet.length)for(let [id,y,x,t] of this.fleet[2]){
 const name=this.net.gpsNames?.[id];if(name)dot([y,x],'#2079de',5,()=>this.select([name+' 公車',y,x,t]))}
 if([1,3].includes(this.tab)){
 for(let [p,label,col] of [[this.a,'A','#ad7010'],[this.b,'B','#056f83']]){
 L.circle(this.ll(p),{radius:this.radius,color:col,weight:1,fillOpacity:.08,interactive:false}).addTo(g)
 L.marker(this.ll(p),{icon:L.divIcon({className:'pb-pin',html:label,iconSize:[30,30]})}).addTo(g)}
 if(this.tab===1){let pts=this.chosen.pts.map(v=>this.ll(v))
 if([1,3,4,5].includes(this.chosen.id))for(let p of [this.chosen.pts[1],this.chosen.pts.at(-2)])dot(this.ll(p),'#ffcc42',8,()=>{this.notice=p[0]})
 L.polyline(pts,{color:'#056583',weight:4,dashArray:'6 6',interactive:false}).addTo(g)}
 if(this.tab===1&&this.chosen.id===0&&this.options.pair)for(let v of this.options.pair)dot([v.row[2],v.row[3]],'#fc4',10,()=>this.station(v.row))}
 }
 },
 async mounted(){
 this.tab=+this.mode.split(':')[0];this.demo=this.mode.endsWith(':1');this.gen=0
 try{this.saved=JSON.parse(localStorage.getItem('pb-trips')||'[]')}catch{}
 this.size=()=>{this.wide=innerWidth>820;this.map?.invalidateSize();if(this.map&&this.tab===1)this.fit()}
 this.rain();this.size();window.addEventListener('resize',this.size)
 this.wx=setInterval(()=>this.rain(),900000);this.timer=setInterval(()=>{this.clock=new Date().toLocaleTimeString('en-GB',{timeZone:'Asia/Taipei'});if(this.playing)this.idx=(this.idx+1)%13},1000)
 for(let k of ['parking','network','bikes','arrivals','replay','gps'])this.read(k)
 try{
 const L=await import('https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet-src.esm.js')
 if(this.dead)return
 this.L=L
 const m=this.map=L.map(this.$refs.map,{preferCanvas:true,zoomControl:false}).setView([25.047,121.539],13)
 L.control.zoom({position:'bottomright'}).addTo(m)
 L.tileLayer('https://wmts.nlsc.gov.tw/wmts/EMAP/default/GoogleMapsCompatible/{z}/{y}/{x}',{maxZoom:19,attribution:'© 內政部國土測繪中心'}).addTo(m)
 this.group=L.layerGroup().addTo(m)
 m.on('click',e=>{this.search='';let p=['地圖選點',e.latlng.lat,e.latlng.lng];if([1,3].includes(this.tab))this.setPoint(p,this.pick);else this.select([...p,p[1].toFixed(5)+', '+p[2].toFixed(5)])})
 if(this.tab===1)this.fit();else this.draw();setTimeout(()=>this.map?.invalidateSize(),300)
 }catch(e){console.error(e);this.notice='底圖載入失敗，請重新整理'}
 },
 beforeUnmount(){clearTimeout(this.rainTimer);this.dead=true;clearInterval(this.wx);clearInterval(this.timer);window.removeEventListener('resize',this.size);this.map?.remove();this.map=null},
 beforeDestroy(){clearTimeout(this.rainTimer);this.dead=true;clearInterval(this.wx);clearInterval(this.timer);window.removeEventListener('resize',this.size);this.map?.remove();this.map=null}
}
</script>
<style>
@import url('https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css');
.city{--ink:#182739;--muted:#506074;--paper:#fbfaf5ef;--edge:#24344b30;--gold:#a67503;--sel:#ffe8a6;position:fixed;inset:0;z-index:1050;background:#f1eee5;color:var(--ink);font:14px/1.55 "Microsoft JhengHei",sans-serif;font-variant-numeric:tabular-nums;isolation:isolate}
.city.night{--ink:#faf4e6;--paper:#101926f5;--muted:#bfccd9;--edge:#aecdee49;--gold:#ffd15c;--sel:#5a451b;background:#192331}
.city *{box-sizing:border-box}
.city header,.city nav,.city .tools,.city .inputs,.city .spread,.city h4,.city .metrics,.city .line{display:flex;align-items:center;gap:10px}
.city header{position:absolute;top:0;left:0;right:0;height:58px;background:var(--paper);border-bottom:1px solid var(--edge);padding:0 22px;z-index:10}
.city .brand{display:flex;align-items:center;gap:10px;font:700 22px Georgia,serif;letter-spacing:1px;margin-right:3vw}
.city .spacer{flex:1}
.city button,.city input{color:inherit;font:inherit;outline-offset:3px}
.city button{background:transparent;cursor:pointer;padding:6px 9px;border:0}
.city nav button{height:58px;width:54px;position:relative}
.city nav svg{width:22px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linejoin:round;stroke-linecap:round;vertical-align:middle}
.city button:hover,.city .gold,.city nav .active{background:var(--sel);color:var(--ink)}
.city nav .active{background:linear-gradient(transparent,#ffc94533);color:var(--gold);box-shadow:inset 0 -3px #edb224}
.city time,.city small,.city .eyebrow,.city .status,.city .legend{font:12px/1.6 Consolas,monospace;color:var(--muted)}
.city .mode,.city .tools button{border-radius:22px;border:1px solid var(--edge);font-size:12px}
.city .citymap{position:absolute;inset:58px 0 0;z-index:0;background:#efeee9}
.city .leaflet-tile-pane{filter:saturate(.45) contrast(.87) brightness(1.08)}
.city.night .leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) brightness(.8)}
.city .left,.city aside,.city .explain{position:absolute;top:80px;max-height:calc(100dvh - 150px);overflow:auto;scrollbar-width:thin}
.city .left,.city article,.city .explain,.city .legend{background:var(--paper);border:1px solid var(--edge);backdrop-filter:blur(13px);box-shadow:0 8px 35px #2436510d}
.city .left{left:22px;width:352px;padding:22px}
.city .left.fold{padding:10px;width:210px}
.city .fold h1{display:none}
.city .foldbtn,.city .explain button{float:right}
.city .eyebrow{letter-spacing:1.4px;margin:4px 0 9px}
.city em,.city .big,.city .leg b,.city .bus strong{color:var(--gold);font-style:normal}
.city h1{font:700 40px/1.2 Georgia,"PMingLiU",serif;margin:6px 0 12px;letter-spacing:1px}
.city p{margin:10px 0;font-size:13px}
.city .status{border-bottom:1px solid var(--edge);padding:4px 0 12px;margin-bottom:12px}
.city .status:before{content:"";display:inline-block;background:#159e72;box-shadow:0 0 9px #21a676;width:7px;height:7px;border-radius:50%;margin-right:7px}
.city .warn:before{background:#e59c22;box-shadow:0 0 8px #dfa12e}
.city .inputs{border:1px solid var(--edge);margin:7px 0;background:#fff2;padding:4px;gap:2px}
.city .inputs input{min-width:0;width:100%;padding:4px}
.city .found{max-height:175px;overflow:auto}
.city .found button,.city .bus{display:block;text-align:left;width:100%;border-bottom:1px solid var(--edge)}
.city .metrics,.city .spread,.city h4,.city .line{justify-content:space-between}
.city .metrics{margin-top:18px}
.city .big{font:38px/1.4 Georgia,serif}
.city .metrics>div+div .big{color:var(--ink)}
.city .meter{height:4px;background:#61b8c9;margin:8px 0}
.city .meter i{display:block;height:100%;background:#eeb632}
.city .spread{font-size:12px;margin-bottom:14px}
.city .tools{gap:5px;flex-wrap:wrap;margin-top:12px}
.city .action{display:block;width:100%;border:1px solid var(--edge);padding:10px;margin-top:10px}
.city .action:first-of-type{background:#f8cc58;color:#19242e;font-weight:700}
.city aside{right:22px;width:318px;max-height:calc(100dvh - 180px)}
.city article{margin-bottom:12px;padding:12px 16px;position:relative}
.city article:before,.city .left:before{content:'';position:absolute;top:0;left:0;width:10px;height:10px;border-left:2px solid #e8b435;border-top:2px solid #e8b435}
.city h4{font-size:14px;margin:0 0 7px;padding-bottom:8px;border-bottom:1px solid var(--edge)}
.city h4 span,.city .line b{font:12px Consolas,monospace;color:var(--muted);white-space:nowrap}
.city .line,.city .bus{width:100%;font-size:13px;padding:6px 0;text-align:left}
.city .bus strong{font:700 19px Georgia,serif}
.city .leg{margin:8px 0}
.city .leg .line{font-weight:bold}
.city .leg b{font-size:18px}
.city .legend{position:absolute;bottom:24px;left:24px;padding:8px 14px}
.city .legend i{display:inline-block;width:80px;height:6px;margin:0 8px;background:linear-gradient(90deg,#ee6645,#ffb346,#69c9ac,#53bcd9)}
.city .explain{z-index:12;width:min(440px,94vw);left:50%;transform:translateX(-50%);padding:25px}
.city .handle{display:none}
.city .pb-pin{border:2px solid white;background:#1a3448;color:white;border-radius:50%;text-align:center;line-height:26px;box-shadow:0 0 0 6px #ffb93680}
.city .bars{display:flex;height:116px;align-items:end;gap:4px}
.city .bars button{background:#5ca5ae;flex:1;padding:0}
.city .bars button.gold{background:#f3b23b}
.city input[type=range]{width:100%;accent-color:#c48a10}
.city .leaflet-control-attribution{font-size:10px}
@media(max-width:820px){
.city header{height:48px;padding:0 9px;gap:3px}.city .brand{font-size:17px;margin:0}.city time,.city .legend{display:none}
.city nav{position:fixed;bottom:0;left:0;right:0;justify-content:space-around;background:var(--paper);gap:0;border-top:1px solid var(--edge);padding-bottom:env(safe-area-inset-bottom)}
.city nav button{height:54px}.city .citymap{top:48px;bottom:calc(54px + env(safe-area-inset-bottom))}
.city .left{left:10px;top:58px;width:min(342px,calc(100% - 20px));max-height:45dvh;padding:12px}
.city h1{font-size:26px}.city .eyebrow{font-size:10px;margin:0}.city .big{font-size:30px}
.city aside{top:auto;bottom:calc(74px + env(safe-area-inset-bottom));left:10px;width:calc(100% - 80px);max-height:52dvh}
.city aside.open{width:calc(100% - 20px);background:var(--paper)}
.city .handle{display:block;background:var(--paper);width:100%;border:1px solid var(--edge);padding:10px;position:sticky;top:0;z-index:2}
}
.city select{color:var(--ink);border:1px solid var(--edge);padding:6px 14px;background:var(--paper);appearance:auto}
.city .left .action:hover{background:#f6d77b;color:#19242e}
.city .inputs input{background:transparent;border:0}
.city .citymap{background-color:#f3f1e9}
.city .leaflet-tile-pane{filter:saturate(.48) contrast(.78) brightness(1.06) sepia(.11)}
.city .leaflet-overlay-pane canvas{filter:drop-shadow(0 0 3px #e9a74630)}
.city .metrics .big{font-size:clamp(30px,3.2vw,43px)}
.city .simple:not(.fold){width:min(395px,calc(100% - 20px));padding:16px}
.city .simple h1{font-size:22px;line-height:1.15;margin:5px 0}
.city .simple .eyebrow{display:none}
.city .simple .status{margin:6px 0;padding-bottom:6px}
.city .alertB{color:#aa4818;background:#ffebcf;padding:5px 8px;font-size:13px;margin-top:6px}
.city .climate,.city summary{font-size:13px;margin:7px 0;color:var(--muted)}
.city summary{cursor:pointer}
.city button.trip{width:100%;display:grid;grid-template-columns:1fr auto;text-align:left;border:1px solid var(--edge);padding:9px 11px;margin:5px 0;border-radius:10px}
.city .trip small{grid-column:1/-1;line-height:1.45}
.city .trip strong{font-size:16px}
.city .trip em{font: bold 11px sans-serif;color:#573900;background:#ffcf57;padding:3px 6px;border-radius:6px}
.city .trip.current{border-color:#d39c24;background:#f8bd2520}
@media(max-width:820px){.city .simple:not(.fold){max-height:64dvh;padding:10px}.city .simple h1{display:none}.city button.trip{padding:6px 9px}}
.city .pref{display:flex;gap:4px}
.city .pref button{flex:1;padding:4px;border-radius:6px;font-size:13px;border:1px solid var(--edge)}
.city button.trip{padding:6px 10px}
.city .trip small span{font-weight:600;color:var(--gold)}
.city .simple:not(.fold){max-height:calc(100dvh - 105px)}
@media(max-width:820px){.city .simple:not(.fold){max-height:64dvh}}
.city .fee{display:inline-block;width:50%;margin:4px 0}.city .fee input{width:68px;border:1px solid var(--edge);padding:3px;color:inherit}
</style>
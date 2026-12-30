// The coin people are talking about today. Finds the busiest coins, lets the 2,500 Spores vote on one and checks it a day later.
//   node today.mjs list                       what's busy right now
//   node today.mjs vote <chain> <address>     every Spore's vote on one coin
//   node today.mjs check <chain> <address> <price then> <pot then>
import fs from 'node:fs';import * as R from '../lib/forest.js';import * as C from '../lib/coins.js';import * as G from '../lib/dig.js';import {history} from '../lib/past.js';
const [mode,chain,a,price,liq]=process.argv.slice(2),DIR=process.env.FOREST_DIR||'data',read=(f,d)=>{try{return JSON.parse(fs.readFileSync(DIR+'/'+f))}catch{return d}},nap=ms=>new Promise(r=>setTimeout(r,process.env.FAST?0:ms));
const NET={solana:'solana',base:'base',robinhood:'robinhood',bsc:'bsc',ethereum:'eth',ton:'ton',ink:'ink'},out=o=>process.stdout.write('\n@@'+JSON.stringify(o)+'\n');
if(mode==='list'){const l=[];for(const c in NET){const ids=new Set;for(const d of['1h','24h'])for(let k=0;k<2;k++)try{for(const q of(await C.get(`https://api.geckoterminal.com/api/v2/networks/${NET[c]}/trending_pools?duration=${d}&page=1`)).data||[]){const id=q.relationships?.base_token?.data?.id?.slice(NET[c].length+1);if(id)ids.add(id)}await nap(4000);break}catch(e){console.log(c,e.message);await nap(k?4000:25000)}
 if(ids.size)try{for(const p of Object.values(await C.many(c,[...ids])))l.push({a:p.a,chain:c,sym:p.sym,mc:p.mc,liq:p.liq||0,vol:p.v24,gain:p.c24||0,age:p.ageH,h1:p.b1+p.s1,s1:p.s1})}catch(e){console.log('prices',c,e.message)}}out(l)}
if(mode==='vote'){const c=await C.lookup(a);if(!c||c.chain!==chain)out(null);else{const h=await C.holders(c).catch(()=>({})),t=await G.trades(c).catch(()=>null);await nap(2000);const s=c.ageH>2?await history(c,{}).catch(()=>null):null,E=chain!=='solana',m=E&&read('model-evm.json',null)||read('model.json',null),st=read('stats.json',{}),x=R.features({...c,...h,...R.deep(c,s,t)}),r=R.vote(m,x,R.weights(E&&read('model-evm.json',null)?st.evm?.record:st.record)),b=Buffer.alloc(Math.ceil(R.N/8));r.v.forEach((q,i)=>{if(q)b[i>>3]|=1<<(i&7)});
 out({a:c.a,chain,sym:c.sym,t:Date.now(),price:c.price,mc:c.mc,liq:c.liq||0,vol:c.v24,gain:c.c24||0,yes:r.yes,v:b.toString('base64'),who:!!h.src})}}
if(mode==='check'){let c=null,sure=false;try{c=await C.lookup(a);sure=true}catch{}if(!c||!(c.liq>0))try{const l=await C.lost(a);if(l){c=l;sure=true}}catch{}
 out(sure||c?{y:R.collapsed({price:+price,liq:+liq},c),to:c&&c.price>0?c.price/+price:null}:null)}

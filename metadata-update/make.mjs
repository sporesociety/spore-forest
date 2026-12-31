// Copies the live metadata of every Spore and adds one field: animation_url.
// Name, description, image and traits are kept exactly as they are on OpenSea today.
// It only reads the blockchain. It never needs a wallet or a key.
import fs from 'node:fs';
const E=process.env, CONTRACT=E.CONTRACT||'0x68db909176a70304fa4e37b6e3aa66da94afd149', TOTAL=2500;
const RPC=(E.RPC||'https://ethereum-rpc.publicnode.com,https://eth.llamarpc.com').split(',');
const GATE=(E.GATEWAYS||'https://ipfs.io/ipfs/,https://dweb.link/ipfs/').split(',');
const ANIM=(E.ANIMATIONS||'').trim().replace(/\/+$/,''), ONLY=(E.ONLY||'').split(',').map(s=>s.trim()).filter(Boolean).map(Number);
const OUT=E.OUT||'metadata', WAIT=+(E.WAIT??1500);
if(!/^(ipfs|https):\/\/\S+$/.test(ANIM))throw Error('ANIMATIONS must be the ipfs:// link of the uploaded animations folder');
if(ONLY.some(n=>!Number.isInteger(n)||n<1||n>TOTAL))throw Error('ONLY must be Spore numbers from 1 to 2500');
const D=JSON.parse(fs.readFileSync(new URL('../lib/traits.json',import.meta.url)));
const nap=ms=>new Promise(r=>setTimeout(r,ms));
const tries=async(list,go)=>{let last;for(let k=0;k<4;k++){for(const x of list)try{return await go(x)}catch(e){last=e}await nap(WAIT*(k+1))}throw last};
const get=(u,o={})=>fetch(u,{...o,signal:AbortSignal.timeout(30000)}).then(r=>{if(!r.ok)throw Error(r.status+' '+u);return r.json()});
const tokenURI=n=>tries(RPC,async u=>{
  const j=await get(u,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,method:'eth_call',params:[{to:CONTRACT,data:'0xc87b56dd'+n.toString(16).padStart(64,'0')},'latest']})});
  if(!j.result||j.result.length<130)throw Error('No metadata link for Spore '+n+': '+JSON.stringify(j.error||j.result));
  const b=Buffer.from(j.result.slice(2),'hex'),at=Number(BigInt('0x'+b.subarray(0,32).toString('hex'))),len=Number(BigInt('0x'+b.subarray(at,at+32).toString('hex')));
  return b.subarray(at+32,at+32+len).toString()});
const load=u=>u.startsWith('ipfs://')?tries(GATE,g=>get(g+u.slice(7).replace(/^ipfs\//,''))):tries([u],get);
// Every token's link must be one shared folder plus its number, or a single new folder could not replace it.
const first=await tokenURI(1), m=first.match(/^(.*\/)1(\.json)?$/);
if(!m)throw Error('Unexpected metadata link: '+first);
const [,base,ext='']=m, last=await tokenURI(TOTAL);
if(last!==base+TOTAL+ext)throw Error('Links do not share one folder: '+last);
console.log('Current metadata folder (keep this, it is the undo):',base,ext?'files end in '+ext:'files have no extension');
fs.rmSync(OUT,{recursive:true,force:true});fs.mkdirSync(OUT,{recursive:true});
const bad=[];let next=1,animated=0;
await Promise.all(Array.from({length:8},async()=>{while(next<=TOTAL){const n=next++;
  try{
    const j=await load(base+n+ext);
    if(!j.name||!j.image)throw Error('name or image is missing');
    const live=Object.fromEntries((j.attributes||[]).map(a=>[a.trait_type,String(a.value)]));
    D.order.forEach((k,i)=>{const want=D.vals[k][D.t[n-1][i]];if(live[k]!==want)throw Error(`${k} is ${live[k]}, expected ${want}`)});
    if(!ONLY.length||ONLY.includes(n)){j.animation_url=`${ANIM}/${n}.mp4`;animated++}
    fs.writeFileSync(`${OUT}/${n}${ext}`,JSON.stringify(j));
  }catch(e){bad.push(`Spore ${n}: ${e.message}`)}
  if(n%250===0)console.log(n,'checked')}}));
if(bad.length){fs.rmSync(OUT,{recursive:true,force:true});console.error(bad.slice(0,20).join('\n'));throw Error(bad.length+' Spores failed, so nothing was written')}
console.log(`Done. ${TOTAL} files, ${animated} with an animation.`);

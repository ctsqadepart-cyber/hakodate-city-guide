/* 選用維護工具，重新擷取函館的開放向量圖資。 */
import {mkdir,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';

const directory=resolve(process.argv[2] || 'map-sources');
const overview='[out:json][timeout:28];(way[natural=coastline](41.69,140.43,42.12,141.26);way[highway~"^(motorway|trunk|primary|secondary)$"](41.70,140.55,42.04,141.214););out geom;';
const areas={
 bay:[140.714,41.763,140.735,41.778],motomachi:[140.698,41.7465,140.7215,41.7700],
 park:[140.747,41.791,140.762,41.803],yunokawa:[140.781,41.769,140.799,41.787],
 trappistine:[140.813,41.780,140.832,41.795],north:[140.758,41.819,140.783,41.841],
 toi:[140.934,41.717,140.983,41.746],'toi-south':[140.933,41.701,140.987,41.727],
 esan:[141.119,41.784,141.189,41.830],jomon:[140.930,41.907,140.99,41.948],
 'jomon-north':[140.914,41.945,140.951,41.970],'harbor-approach':[140.694,41.753,140.709,41.770]
};
async function save(file,url,expected) {
  // 只連線到已知圖資端點，若回應逾時、過大或失效就停下檢查。
  const response=await fetch(url,{
    signal:AbortSignal.timeout(45000),redirect:'error',
    headers:{'User-Agent':'HakodateCityExplorer/1.0 (one-time static tourism snapshot)'}
  });
  if(!response.ok) throw Error(file+'：HTTP '+response.status);
  const reader=response.body.getReader();
  const chunks=[];
  let total=0;
  for(;;){
    const {done,value}=await reader.read();
    if(done)break;
    total+=value.byteLength;
    if(total>25_000_000){await reader.cancel();throw Error(file+'：圖資超過上限');}
    chunks.push(value);
  }
  const content=Buffer.concat(chunks);
  if(!content.toString('utf8',0,32).trimStart().startsWith(expected))throw Error(file+'：圖資格式不符');
  await writeFile(join(directory,file),content);
  console.log(file+' 已儲存');
}
await mkdir(directory,{recursive:true});
await save('overview.json','https://maps.mail.ru/osm/tools/overpass/api/interpreter?data='+encodeURIComponent(overview),'{');
for(const [id,box] of Object.entries(areas)){
  await save(id+'.osm','https://www.openstreetmap.org/api/0.6/map?bbox='+box.join(','),'<?xml');
}


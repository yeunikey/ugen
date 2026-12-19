// A cell is loaded once per LOD. A rectangle also records empty cells, so
// panning over water or zooming back out does not repeat network requests.
const cellCount=2**meta.cell_zoom, step=meta.grid/cellCount;
const resident=[], cells=new Map(), styles=new Map(), arcsById=new Map();
const canvas=L.DomUtil.create('canvas','leaflet-layer',map.getPane('overlayPane'));
canvas.style.pointerEvents='none';
const ctx=canvas.getContext('2d'), status=document.getElementById('status');
let hits=[], busy=false, revision=0;
const zoomLOD=()=>meta.zooms.filter(z=>z<=map.getZoom()-1).at(-1)??meta.zooms[0];

function visibleRect(){
  const world=map.options.crs.scale(map.getZoom()), pixels=map.getPixelBounds();
  const index=p=>Math.max(0,Math.min(cellCount,Math.floor(p/world*cellCount)));
  return [index(pixels.min.x),index(pixels.min.y),index(pixels.max.x),index(pixels.max.y)];
}
function intersect(a,b){
  const r=[Math.max(a[0],b[0]),Math.max(a[1],b[1]),Math.min(a[2],b[2]),Math.min(a[3],b[3])];
  return r[0]<=r[2]&&r[1]<=r[3]?r:null;
}
function outside(a,i){
  const [l,t,r,b]=a,[x,y,u,v]=i;
  return [[l,t,r,y-1],[l,v+1,r,b],[l,y,x-1,v],[u+1,y,r,v]]
    .filter(p=>p[0]<=p[2]&&p[1]<=p[3]);
}
function missing(rect,z){
  let pending=[rect];const out=[];
  for(const known of resident.slice().sort((a,b)=>b[4]-a[4])){
    const next=[];
    for(const p of pending){
      const i=intersect(p,known);
      if(!i){next.push(p);continue;}
      if(known[4]<z)out.push([...i,known[4]]);
      next.push(...outside(p,i));
    }
    pending=next;
    if(!pending.length)break;
  }
  return out.concat(pending.map(p=>[...p,-1]));
}
function remember(rect,z){
  for(let i=resident.length-1;i>=0;i--){
    const p=resident[i];
    if(p[4]<=z&&p[0]>=rect[0]&&p[1]>=rect[1]&&p[2]<=rect[2]&&p[3]<=rect[3])resident.splice(i,1);
  }
  resident.push([...rect.slice(0,4),z]);
}
function ingestPacket(buffer){
  const bytes=new Uint8Array(buffer), view=new DataView(buffer);
  const size=view.getUint32(0,true);
  const [layouts,attributes]=JSON.parse(new TextDecoder().decode(bytes.subarray(4,4+size)));
  for(const cell of layouts)cells.set(cell[0]+','+cell[1],cell);
  for(const [key,record] of Object.entries(attributes))styles.set(+key,record);
  let p=4+size;
  while(p<bytes.length){
    const z=bytes[p++],length=view.getUint32(p,true);p+=4;
    const end=p+length;
    if(end>bytes.length)throw Error('Неполный блок');
    function integer(){
      let value=0,weight=1;
      for(let k=0;k<9&&p<end;k++){
        const b=bytes[p++];value+=(b%128)*weight;
        if(b<128)return value;
        weight*=128;
      }
      throw Error('Некорректный блок');
    }
    function signed(){const n=integer();return n%2?-(n+1)/2:n/2;}
    let arc=0;
    while(p<end){
      arc+=integer();const count=integer();
      if(!arcsById.has(arc))arcsById.set(arc,{points:[],births:[],path:null});
      const record=arcsById.get(arc);record.births.push(z);
      const points=record.points;let ordinal=0,x=0,y=0;
      for(let i=0;i<count;i++){
        ordinal+=integer();x+=signed();y+=signed();points[ordinal]=[z,x,y];
      }
    }
  }
}
function localPath(record,z,col,row){
  // Arc coordinates are relative to the cell to preserve precision in Path2D.
  // Pan and zoom reuse the same path until another birth level is crossed.
  const lod=Math.max(...record.births.filter(b=>b<=z));
  if(record.path?.lod===lod)return record.path;
  const line=new Path2D();
  let firstX,lastX,count=0;
  for(const vertex of record.points){
    if(!vertex||vertex[0]>z)continue;
    const x=vertex[1]-col*step,y=vertex[2]-row*step;
    if(count)line.lineTo(x,y);
    else{firstX=x;line.moveTo(x,y);}
    lastX=x;count++;
  }
  const fill=new Path2D(line);
  if(count){fill.lineTo(lastX,step);fill.lineTo(firstX,step);fill.closePath();}
  return record.path={lod,line,fill,count};
}
function paint(rect,z){
  const size=map.getSize(), origin=map.getPixelBounds().min;
  const scale=map.options.crs.scale(map.getZoom())/meta.grid;
  const ratio=window.devicePixelRatio||1;
  canvas.width=Math.round(size.x*ratio);canvas.height=Math.round(size.y*ratio);
  canvas.style.width=size.x+'px';canvas.style.height=size.y+'px';
  L.DomUtil.setPosition(canvas,map.containerPointToLayerPoint([0,0]));
  ctx.setTransform(ratio,0,0,ratio,0,0);
  const X=x=>x*scale-origin.x, Y=y=>y*scale-origin.y;
  const shapes=new Map(), used=new Set();let vertices=0;
  for(const [col,row,last,rows] of cells.values()){
    if(col<rect[0]||col>rect[2]||last<rect[1]||row>rect[3])continue;
    const bottom=Y((last+1)*step);
    const transform=new DOMMatrix([scale,0,0,scale,X(col*step),Y(row*step)]);
    for(const [fid,refs,intervals] of rows){
      const [id,props,kind,first]=styles.get(fid);
      if(z<first)continue;
      const poly=kind.endsWith('Polygon'), point=kind.endsWith('Point');
      if(!shapes.has(fid)){
        const highway=props?.highway;
        const rank=poly?0:point?4:['motorway','trunk','primary'].includes(highway)?3:
          ['secondary','tertiary'].includes(highway)?2:1;
        const ix=meta.contours.indexOf(props?.ContourMin);
        const color=poly?(ix<0?'#85b6a0':'hsl('+(174-140*ix/Math.max(1,meta.contours.length-1))+' 54% 48%)'):
          ['','#66858b','#60797a','#bc783a','#385a60'][rank];
        shapes.set(fid,{rank,color,label:props?.['name:ru']||props?.name||String(id),
          outline:new Path2D(),fill:new Path2D()});
      }
      const s=shapes.get(fid),top=Y(row*step);
      for(let i=0;i<intervals.length;i+=2){
        const left=X(col*step+intervals[i]);
        s.fill.rect(left,top,(intervals[i+1]-intervals[i])*scale,bottom-top);
      }
      for(const ref of refs){
        const record=arcsById.get(ref);
        if(!record)throw Error('Отсутствует дуга '+ref);
        let count;
        if(point){
          const v=record.points[0];const x=X(v[1]),y=Y(v[2]);
          s.fill.moveTo(x+4,y);s.fill.arc(x,y,4,0,2*Math.PI);count=1;
        }else{
          const path=localPath(record,z,col,row);
          s.outline.addPath(path.line,transform);
          if(poly)s.fill.addPath(path.fill,transform);
          count=path.count;
        }
        if(!used.has(ref)){vertices+=count;used.add(ref);}
      }
    }
  }
  hits=[...shapes.entries()].sort(([a,s],[b,t])=>s.rank-t.rank||a-b).map(([,s])=>s);
  for(const s of hits){
    ctx.strokeStyle=ctx.fillStyle=s.color;
    if(s.rank===0||s.rank===4){
      ctx.globalAlpha=s.rank===0?.44:.9;ctx.fill(s.fill,s.rank===0?'evenodd':'nonzero');
    }
    ctx.globalAlpha=.92;ctx.lineWidth=[1,1.25,1.9,2.5,1][s.rank];ctx.stroke(s.outline);
  }
  ctx.globalAlpha=1;canvas.style.visibility='visible';
  status.textContent='LOD '+z+' · Объекты: '+shapes.size.toLocaleString('ru')+' · Вершины: '+vertices.toLocaleString('ru');
  map.getContainer().dataset.ready=String(z);
}
function pick(e){
  const ratio=window.devicePixelRatio||1,x=e.containerPoint.x*ratio,y=e.containerPoint.y*ratio;
  for(let i=hits.length-1;i>=0;i--){
    const s=hits[i];ctx.lineWidth=Math.max(6,[1,1.25,1.9,2.5,1][s.rank]);
    if(ctx.isPointInPath(s.fill,x,y,s.rank===0?'evenodd':'nonzero')||ctx.isPointInStroke(s.outline,x,y)){
      return s;
    }
  }
}
function labelNode(text){
  const node=document.createElement('span');node.textContent=text;return node;
}
map.on('click',e=>{
  const s=pick(e);
  if(s)L.popup().setLatLng(e.latlng).setContent(labelNode(s.label)).openOn(map);
});
const tooltip=L.tooltip({direction:'top',offset:[0,-8]});
let hoverFrame=null,pointer=null;
map.on('mousemove',e=>{
  pointer=e;
  if(hoverFrame!==null)return;
  hoverFrame=requestAnimationFrame(()=>{
    hoverFrame=null;
    if(!pointer)return;
    const s=pick(pointer);
    if(s)tooltip.setLatLng(pointer.latlng).setContent(labelNode(s.label)).addTo(map);
    else tooltip.remove();
  });
});
map.on('mouseout movestart',()=>{pointer=null;tooltip.remove();});
async function refreshViewport(){
  revision++;
  if(busy)return;
  busy=true;
  try{
    let target;
    do{
      target=revision;
      const rect=visibleRect(), z=zoomLOD(), queries=missing(rect,z);
      for(let i=0;i<queries.length;i+=256){
        const group=queries.slice(i,i+256);
        const res=await fetch('/viewport',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({zoom:z,rects:group})});
        if(!res.ok)throw Error('HTTP '+res.status);
        ingestPacket(await res.arrayBuffer());
        for(const r of group)remember(r,z);
      }
      if(target===revision)paint(rect,z);
    }while(target!==revision);
  }catch(error){status.textContent='Ошибка загрузки: '+error.message;}
  finally{busy=false;}
}
map.on('movestart',()=>{delete map.getContainer().dataset.ready;});
map.on('zoomstart',()=>{canvas.style.visibility='hidden';});
map.on('moveend resize',refreshViewport);
status.textContent='Загрузка геометрии…';
function openCamera(){
  const camera=location.hash.slice(1).split('/').map(Number);
  if(camera.length===3&&camera.every(Number.isFinite)&&Math.abs(camera[1])<=85.0512&&Math.abs(camera[2])<=180){
    map.setView([camera[1],camera[2]],camera[0]+1);
  }else fit();
}
window.addEventListener('hashchange',openCamera);
openCamera();

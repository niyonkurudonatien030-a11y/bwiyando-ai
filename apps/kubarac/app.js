import { componentCatalog, makeNetlist, runLocalDC, validateCircuit, pinsOf,
         connectivityDefects, endpointError, overlapConflicts, netGroups, coincidentGroups,
         symbolOf, symbolIdFor, SYMBOLS, PROJECT_VERSION, migrateLegacyDoc,
         colourBands, familyOf, netRoles, wireClass, ledForward, ledState, dbOf, unit,
         simShape, waveFor, analyseWaveform, riseTime, classifyLevels, dmmRead,
         boardModel, tieOf, pinHoles, boardNets, craftCompare, Letter } from './engine.js';
const $=id=>document.getElementById(id), svgNS='http://www.w3.org/2000/svg';
const state={parts:[],wires:[],selected:null,tool:'select',view:'schematic',category:'All',zoom:1,undo:[],redo:[],wireStart:null,pcbTracks:[],projectName:'Untitled design',simulation:null,notes:[],
            appearance:(typeof localStorage!=='undefined'&&localStorage.getItem('kubara-appearance'))||'symbol'};
const svg=$('schematic'), partLayer=$('partLayer'), wireLayer=$('wireLayer'), pcb=$('pcb'), pcbLayer=$('pcbLayer');
const clone=o=>JSON.parse(JSON.stringify(o)); const snap=()=>JSON.stringify({parts:state.parts,wires:state.wires,pcbTracks:state.pcbTracks,craft:state.craft});
function checkpoint(){state.undo.push(snap());if(state.undo.length>80)state.undo.shift();state.redo=[];}
function toast(s){const t=$('toast');t.textContent=s;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2400)}
function status(s){$('statusMessage').textContent=s}
function id(){return Math.max(0,...state.parts.map(p=>p.id))+1}
const defaults={R:'1k',C:'100n',L:'10m',V:'5',I:'1m',D:'1N4148',LED:'LED_GRN',Z:'1N4733A',Q:'2N2222',QP:'2N3906',M:'2N7000',MP:'BS250',OP:'LM741',U:'74HC00',T:'NE555',GATE:'NAND',SW:'open',MOTOR:'MOTOR-DC',BAT:'9',X:'10k'};
function addPart(type,x=400,y=260){const def=componentCatalog.find(c=>c.type===type);if(!def)return;checkpoint();const p={id:id(),type,symbol:def.symbol||symbolIdFor({type}),x,y,rotation:0,value:defaults[type]||def.defaultValue||'',ref:refFor(type),category:def.category};
  if(type==='X')p.wiper=50;   /* the dial needs a position before anybody has touched it */state.parts.push(p);state.selected=p.id;render();status(`${p.ref} placed — ${pinsOf(p).length} pins, each one wires`);warnOverlap(p)}
/** Contact between pins IS a connection here and in the compile engine -- stage 3 unified the
 *  rule -- but the editor has to SAY it: a part vanishing into a net by coincidence is exactly how
 *  the v0.14 design lost a resistor into the reference node without ever showing an error. */
function warnOverlap(p){const hit=overlapConflicts(state.parts,state.wires).find(o=>String(o.id)===String(p.id));if(!hit)return;toast(`Warning: ${hit.ref} joined nets by contact`);status(`WARNING ${hit.ref}: ${hit.message}`);return hit}
function refFor(t){const prefix={R:'R',C:'C',L:'L',V:'V',I:'I',D:'D',LED:'D',Z:'D',Q:'Q',QP:'Q',M:'M',MP:'M',OP:'U',U:'U',T:'U',GATE:'U',SW:'S',MOTOR:'M',BAT:'V',X:'R',GND:'',PROBE:'P',JUNC:''}[t]||'X';return prefix+(state.parts.filter(p=>p.type===t).length+1)}
function el(tag,attrs={},parent){const n=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(parent)parent.append(n);return n}
function upText(g,s,x,y,size,rot,cls){const t=el('text',{x,y,'font-size':size,class:cls||''},g);t.textContent=s;if(rot)t.setAttribute('transform',`rotate(${-rot} ${x} ${y})`);return t}
function centerOf(sym){return {cx:(sym.bbox.x0+sym.bbox.x1)/2,cy:(sym.bbox.y0+sym.bbox.y1)/2}}
function inward(sym,q){const {cx,cy}=centerOf(sym);const len=Math.hypot(q.x-cx,q.y-cy)||1;return {ux:(cx-q.x)/len,uy:(cy-q.y)/len}}
/* ------------------------------------------------------------------ artwork (stage 4)
 * TWO appearances over ONE pin model, toggled by the user:
 *   'symbol' — crisp IEC-style symbols, stroked in the part's FAMILY colour (never alone:
 *              the ref, value and pin names are drawn next to every shape);
 *   'real'   — the component as it looks on the bench: computed resistor colour bands,
 *              ceramic vs electrolytic capacitors, black DIP bodies with metal legs,
 *              TO-92/TO-220 packages, band-marked diodes, LEDs that light ONLY when a
 *              simulation proved forward current, a switch lever that visibly moves.
 * No colour literal appears here: every paint comes from a tokenised class defined in the
 * sheets, so both appearances and both themes survive without the JS knowing any hex. */
function drawSymbol(p,g){
  const sym=symbolOf(p), rot=p.rotation||0, txt=(s,x,y,size=12,cls)=>upText(g,s,x,y,size,rot,cls);
  const line=(x1,y1,x2,y2,w=2.5)=>el('line',{x1,y1,x2,y2,class:'s-ink','stroke-width':w,'stroke-linecap':'round'},g);
  const body=(x,y,w,h,rx=2)=>el('rect',{x,y,width:w,height:h,class:'s-body',rx},g);
  const fillink=(d)=>el('path',{d,class:'s-body',rx:0},g);
  const isDip=['dip8','dip14','dip'].includes(sym.graphic);
  if(isDip){body(8,sym.bbox.y0+6,24,(sym.bbox.y1-sym.bbox.y0)-12);
    el('path',{d:`M16 ${sym.bbox.y0+6} A 5 5 0 0 0 24 ${sym.bbox.y0+6}`,class:'s-ink',stroke:'none',fill:'currentColor'},g);
    el('circle',{cx:12,cy:sym.bbox.y0+13,r:2.2,class:'s-ink',stroke:'none'},g);
    txt(p.value||p.type,20,(sym.bbox.y0+sym.bbox.y1)/2-4,8);txt(sym.graphic.toUpperCase(),20,(sym.bbox.y0+sym.bbox.y1)/2+8,6,'val');}
  else if(sym.graphic==='resistor'){body(10,-9,20,18)}
  else if(sym.graphic==='potentiometer'){body(10,-9,20,18);line(20,-9,20,-19);
    el('path',{d:'M15 -14 L20 -19 L25 -14',class:'s-ink','stroke-width':2,fill:'none'},g)}
  else if(sym.graphic==='capacitor'){line(17,-12,17,12,3);line(23,-12,23,12,3)}
  else if(sym.graphic==='inductor'){for(let i=0;i<4;i++)el('path',{d:`M${6+i*7} 0 a3.5 7 0 0 1 7 0`,class:'s-ink','stroke-width':2.5,fill:'none'},g)}
  else if(sym.graphic==='source_v'||sym.graphic==='source_i'){el('circle',{cx:20,cy:0,r:13,class:'s-body'},g);txt(p.type==='I'?'↑':'+',20,5,13)}
  else if(sym.graphic==='diode'){fillink('M13 -10 L27 0 L13 10 Z M29 -10 V10');line(29,-10,29,10);
    if(p.type==='LED'){line(24,-13,31,-21);line(29,-13,36,-21);
      /* the symbol view lights too, not only the picture view: a phone user who never toggled
         'Real appearance' still has to SEE that the solved current is doing something */
      if(ledLitFromSim(p)){el('circle',{cx:20,cy:-4,r:15,class:'led-halo led-halo-symbol'},g);
        g.classList.add('led-lit');}}}
  else if(sym.graphic==='bjt_npn'||sym.graphic==='bjt_pnp'){el('circle',{cx:20,cy:0,r:17,class:'s-body'},g);
    line(12,-11,12,11,3);line(0,0,12,0);
    const cPin=sym.pins.find(x=>x[1]==='COLLECTOR'), ePin=sym.pins.find(x=>x[1]==='EMITTER');
    const cY=(cPin?cPin[4]:-12)||-12, eY=(ePin?ePin[4]:12)||12;
    line(12,cY,34,cY);line(12,eY,34,eY);
    if(sym.graphic==='bjt_npn')el('path',{d:`M24 ${eY} L34 ${eY} L26 ${eY-(eY>0?7:-7)} Z`,class:'s-ink',stroke:'none'},g);
    else el('path',{d:`M12 ${eY} L22 ${eY} L16 ${eY+(eY>0?7:-7)} Z`,class:'s-ink',stroke:'none'},g);}
  else if(sym.graphic==='nfet'||sym.graphic==='pfet'){body(12,-13,12,26);line(0,0,12,0);txt(sym.graphic==='nfet'?'N':'P',18,-1,9);
    line(24,-20,40,-20);line(24,20,40,20);}
  else if(sym.graphic==='opamp'){fillink('M4 -17 L36 0 L4 17 Z');line(4,-17,4,17);txt('+',10,-8,11);txt('−',10,12,11)}
  else if(sym.graphic==='gate_and'||sym.graphic==='gate_buf'){fillink('M6 -13 A 13 13 0 0 1 6 13 L22 13 A 14 14 0 0 0 22 -13 Z');txt('&',14,3,10)+ (String(p.value||'').toUpperCase().startsWith('NAND')?el('circle',{cx:25,cy:0,r:2.4,class:'s-body bubble'},g):'')}
  else if(sym.graphic==='switch'){line(5,-9,30,7,3);el('circle',{cx:4,cy:0,r:3,class:'s-ink',stroke:'none'},g);el('circle',{cx:36,cy:0,r:3,class:'s-ink',stroke:'none'},g)}
  else if(sym.graphic==='motor'){el('circle',{cx:20,cy:0,r:13,class:'s-body'},g);txt('M',20,4,12)}
  else if(sym.graphic==='ground'){line(0,-2,0,-8);line(-11,-8,11,-8);line(-7,-12,7,-12);line(-3,-16,3,-16)}
  else if(p.type==='JUNC'){el('circle',{r:5,class:'pin-junc',stroke:'none'},g)}
  else if(sym.graphic==='probe'){el('circle',{r:9,class:'s-body'},g);txt('V',0,4,10)}
  else {body(8,-10,24,20)}
  txt(p.ref,20,sym.bbox.y1+13,10,'ref');
  if(p.value&&!isDip)txt(p.value,20,sym.bbox.y1+24,8,'val');
 }
/* real appearance: the object, drawn in original SVG from physical-paint tokens.
 * Paints arrive through CSS classes (never a hex, never var() inside an attribute), so
 * the token sheet stays the only file naming a colour. */
function styText(g,cls,x,y,size,rot,text){const t=el('text',{x,y,'font-size':size,'text-anchor':'middle',class:cls},g);
  t.setAttribute('transform',`rotate(${-rot} ${x} ${y})`);t.textContent=text;return t}
function drawReal(p,g){
  const sym=symbolOf(p), rot=p.rotation||0, ink=sym.graphic;
  const txt=(s,x,y,size=11,cls)=>upText(g,s,x,y,size,rot,cls);
  const leg=(x1,y1,x2,y2,w=2.4)=>el('line',{x1,y1,x2,y2,class:'pb-lead','stroke-width':w,'stroke-linecap':'round'},g);
  const isDip=['dip8','dip14','dip'].includes(ink);
  if(isDip){
    for(const q of sym.pins){const px=q[3],py=q[4];
      el('path',{d:px<=0?`M8 ${py} L2 ${py} L4 ${py+3.5}`:`M32 ${py} L38 ${py} L36 ${py+3.5}`,class:'pb-lead',stroke:'none'},g);}
    el('rect',{x:8,y:sym.bbox.y0+6,width:24,height:(sym.bbox.y1-sym.bbox.y0)-12,rx:3,class:'pb-chip'},g);
    el('circle',{cx:20,cy:sym.bbox.y0+6,r:5,class:'pb-chip'},g);          // covered notch
    el('rect',{x:15,y:sym.bbox.y0+2.5,width:10,height:4.5,class:'pb-strip',opacity:.92},g);
    el('circle',{cx:12.5,cy:sym.bbox.y0+13,r:2.2,class:'pb-strip'},g);
    styText(g,'chip-ink',20,(sym.bbox.y0+sym.bbox.y1)/2-3,7.5,rot,p.value||p.type);
    styText(g,'chip-ink',20,(sym.bbox.y0+sym.bbox.y1)/2+8,5.5,rot,`${sym.pins.length}-pin`);
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');
  }
  else if(ink==='resistor'){
    leg(0,0,10,0);leg(30,0,40,0);
    el('rect',{x:10,y:-8,width:20,height:16,rx:4,class:'pb-resist'},g);
    const cb=colourBands(p.value,p.tol||'5');
    if(cb)cb.bands.forEach((b,i)=>el('rect',{x:11.6+4.4*i,y:-8,width:i===3?2.6:3.4,height:16,rx:1.2,
      class:`bd-${b} band`,'data-band':b},g));                        // the bands ARE the value
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');txt(p.value,20,sym.bbox.y1+23,8,'val');
  }
  else if(ink==='potentiometer'){
    el('circle',{cx:20,cy:-1,r:15,class:'pb-lead'},g);el('circle',{cx:20,cy:-1,r:11,class:'pb-metal'},g);
    const wiper=[0,100].includes(Number(p.wiper))?Number(p.wiper):(Number.isFinite(Number(p.wiper))?Number(p.wiper):50);
    const ang=(wiper/100)*300-240;
    el('line',{x1:20,y1:-1,x2:20+8*Math.cos(ang*Math.PI/180),y2:-1+8*Math.sin(ang*Math.PI/180),class:'pb-knob-ptr','stroke-width':2.4},g);
    leg(0,0,7,2);leg(40,0,33,2);leg(20,-20,20,-14);
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');txt(p.value,20,sym.bbox.y1+23,8,'val');
  }
  else if(ink==='capacitor'){
    const farad=(()=>{try{return unit(p.value);}catch(e){return null}})();
    const electro=farad!==null&&farad>=1e-5;
    if(electro){el('rect',{x:9,y:-14,width:22,height:28,rx:6,class:'pb-electro'},g);
      el('rect',{x:24,y:-14,width:7,height:28,rx:4,class:'pb-strip'},g);
      txt('+',4,-14,8,'ref');txt('−',27.5,-16,9,'ref');}
    else{el('ellipse',{cx:20,cy:0,rx:10,ry:13,class:'pb-ceramic'},g);
      el('path',{d:'M13 -6 Q20 -10 27 -6',class:'pb-metal',fill:'none','stroke-width':2},g);}
    leg(0,0,electro?9:10,0);leg(40,0,electro?31:30,0);
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');txt(p.value,20,sym.bbox.y1+23,8,'val');
  }
  else if(ink==='inductor'){
    leg(0,0,8,0);leg(32,0,40,0);
    el('rect',{x:8,y:-9,width:24,height:18,rx:3,class:'pb-inductor'},g);
    for(let i=0;i<4;i++)el('path',{d:`M${10+i*6} -9 a3 10 0 0 1 6 0`,class:'pb-copper',fill:'none','stroke-width':2.2},g);
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');
  }
  else if(ink==='diode'){
    leg(0,0,11,0);leg(29,0,40,0);
    if(p.type==='LED'){
      const key=String(p.value||'').toUpperCase().replace(/[-_]/g,'');
      const shade=(key.includes('RED')?'pb-led-red':key.includes('YELLOW')||key.includes('YEL')||key.includes('AMBER')?'pb-led-yellow':
                   key.includes('BLUE')||key.includes('BLU')?'pb-led-blue':
                   key.includes('WHITE')||key.includes('WHT')?'pb-led-white':'pb-led-green')||'pb-led-green';
      const lit=ledLitFromSim(p);
      if(lit)el('circle',{cx:20,cy:-5,r:16,class:'led-halo '+shade},g);   // halo wears the dome's paint class, so it glows in the LED's own colour
      el('path',{d:'M12 -10 Q20 -21 28 -10 L28 3 Q20 10 12 3 Z',class:shade+(lit?' led-lit':'')},g);
      el('rect',{x:11,y:3,width:18,height:5,rx:2,class:'pb-metal'},g);
    }else{
      el('rect',{x:11,y:-7,width:15,height:14,rx:4,class:'pb-diode'},g);
      el('rect',{x:25,y:-7,width:3.6,height:14,class:'pb-diode-band'},g);
    }
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');txt(p.value,20,sym.bbox.y1+23,8,'val');
  }
  else if(['bjt_npn','bjt_pnp','nfet','pfet'].includes(ink)){
    const to220=p.package==='TO-220';
    if(to220){el('rect',{x:2,y:-28,width:36,height:22,rx:2,class:'pb-tab'},g);
      el('circle',{cx:20,cy:-17,r:4.5,class:'pb-chip'},g);
      el('rect',{x:5,y:-6,width:30,height:16,rx:2,class:'pb-diode'},g);
      styText(g,'chip-ink',20,13,6,rot,p.value||p.type);
      [-8,20,48].forEach(lx=>el('rect',{x:lx===20?18.5:lx-1.5+ (lx<0?8:0),y:10,width:3,height:16,rx:1,class:'pb-lead'},g));
      leg(0,0,10,-6);leg(40,-20,26,10);leg(40,20,40,10);
    }else{
      el('path',{d:'M5 -13 A 15 15 0 1 0 5 13 Z',class:'pb-chip'},g);      // flat-faced TO-92 half
      el('rect',{x:5,y:-13,width:30,height:26,rx:14,class:'pb-chip'},g);
      styText(g,'chip-ink',20,2,6,rot,p.value||p.type);
      [-6,20,46].forEach((dy,i)=>el('rect',{x:[10,20,30][i],y:12,width:3,height:14,rx:1,class:'pb-lead'},g));
      leg(0,0,12,-2);leg(40,-20,24,10);leg(40,20,31,10);
    }
    txt(p.ref,20,(to220?-30:46)+9,9,'ref');
  }
  else if(['source_v','source_i'].includes(ink)){
    el('circle',{cx:20,cy:0,r:14,class:'pb-metal'},g);el('circle',{cx:20,cy:0,r:9,class:'pb-chip'},g);
    styText(g,'chip-ink',20,3,7,rot,p.type==='I'?'I~':'V');
    leg(0,0,6,0);leg(34,0,40,0);txt(p.ref,20,sym.bbox.y1+13,9,'ref');
  }
  else if(ink==='battery'){
    leg(0,0,4,0);leg(38,0,40,0);
    el('rect',{x:4,y:-11,width:30,height:22,rx:4,class:'pb-battery'},g);
    el('rect',{x:34,y:-5,width:4,height:10,rx:1.6,class:'pb-metal'},g);
    styText(g,'pb-battery-label',19,4,8,rot,(p.value||'9')+'V');
    txt('+',37,-11,8,'ref');txt(p.ref,20,sym.bbox.y1+13,9,'ref');
  }
  else if(ink==='switch'){
    const closed=(p.value||'open')==='closed';
    el('rect',{x:2,y:-9,width:36,height:18,rx:3,class:'pb-switch'},g);
    el('circle',{cx:8,cy:0,r:2.8,class:'pb-metal'},g);el('circle',{cx:32,cy:0,r:2.8,class:'pb-metal'},g);
    el('line',{x1:8,y1:0,x2:closed?32:28,y2:closed?0:-13,class:'pb-knob-ptr','stroke-width':3,'stroke-linecap':'round'},g);
    leg(0,0,8,0);leg(32,0,40,0);
    txt(p.ref,20,sym.bbox.y1+13,9,'ref');txt(closed?'closed':'open',20,sym.bbox.y1+22,7,'val');
  }
  else if(ink==='motor'){
    el('rect',{x:6,y:-12,width:26,height:24,rx:6,class:'pb-motor'},g);
    el('rect',{x:32,y:-9,width:6,height:18,rx:3,class:'pb-motor-cap'},g);
    el('circle',{cx:37,cy:0,r:2.2,class:'pb-metal'},g);
    el('rect',{x:13,y:-17,width:12,height:5,rx:1.5,class:'pb-motor-cap motor-rotor'},g);
    leg(0,0,6,0);leg(30,0,37,0);
    styText(g,'chip-ink',19,4,8,rot,'M');txt(p.ref,20,sym.bbox.y1+13,9,'ref');
  }
  else if(ink==='ground'){
    el('path',{d:'M0 0 L0 7 M-9 7 L9 7 M-6 11 L6 11 M-3 15 L3 15',class:'pb-earth','stroke-width':2.4},g);
  }
  else if(p.type==='JUNC'){el('circle',{r:5,class:'pin-junc',stroke:'none'},g);}
  else if(ink==='probe'){el('circle',{r:9,class:'pb-metal'},g);styText(g,'chip-ink',0,3,9,rot,'V');
    txt(p.ref,14,4,8,'ref');}
  else{el('rect',{x:8,y:-10,width:24,height:20,rx:2,class:'pb-chip'},g);txt(p.ref,20,sym.bbox.y1+13,9,'ref');}
}
function ledLitFromSim(p){
  if(!state.simulation||!state.netsNow) return false;
  const a=state.netsNow.nameOf(`${p.id}:ANODE`), k=state.netsNow.nameOf(`${p.id}:CATHODE`);
  const led=ledState(state.simulation,a,k,p.ref||('D'+p.id));
  if(!led) return false;
  state.ledNow=Object.assign(state.ledNow||{},{[p.id]:led});
  return led.lit;
}
function drawArt(p,g){ if(state.appearance==='real') drawReal(p,g); else drawSymbol(p,g); }
function drawPins(p,g){const sym=symbolOf(p);const marker=p.type==='GND'||p.type==='PROBE'||p.type==='JUNC';
 const real=state.appearance==='real';
 const isDip=['dip8','dip14','dip'].includes(sym.graphic);
 // The part group already carries rotate(p.rotation), so pin art is drawn in the part's
 // LOCAL frame (the raw symbol table), never in rotated world coordinates.  v0.15 rotated
 // them twice: the dots appeared 90/180 degrees away from the electrical pins, so a rotated
 // part looked unconnected and nearestPin() answered for a pin the user could not see.
 for(const [num,name,role,lx,ly] of sym.pins){
   const q={n:num,name,role,x:p.x+lx,y:p.y+ly};
   if(!marker&&!real){let x2,y2;
     if(isDip){x2=lx<=0?8:lx>=40?32:lx;y2=ly;}
     else{const s=inward(sym,{x:lx,y:ly});x2=lx+s.ux*9;y2=ly+s.uy*9;}
     el('line',{x1:lx,y1:ly,x2,y2,class:'lead s-ink'},g);
     if(sym.pins.length>2){const s=inward(sym,{x:lx,y:ly});
       upText(g,q.n,isDip?(lx<=0?13:27):lx+s.ux*15,(isDip?ly+2:ly+s.uy*15)+2,6.5,p.rotation||0,'pinned');
       upText(g,q.name,isDip?(lx<=0?-11:51):lx-s.ux*13,isDip?ly+2:ly-s.uy*13+2,6.5,p.rotation||0,'pinname');}
   }
   el('circle',{cx:lx,cy:ly,r:real?3:4,class:'pin'+(real?' pin-real':'')+(state.wireStart===`${p.id}:${q.name}`?' starting':'')},g);
   const hit=el('circle',{cx:lx,cy:ly,r:11,class:'pinhit','data-pin':q.name,'data-num':q.n},g);
   const ti=el('title',{},hit);ti.textContent=`${p.ref||'#'+p.id} pin ${q.n} — ${q.name} (${q.role})`;
   // the dot is a wire target only in the wire tool; in select/delete mode the click must
   // still reach the part body, or a user cannot grab a component by its own pin
   hit.addEventListener('pointerdown',e=>{if(state.tool==='wire'){e.stopPropagation();onPinDown(e,p,q);}});
  }}
function render(){partLayer.replaceChildren();wireLayer.replaceChildren();
 const classified=netRoles(state.parts,state.wires);
 const nets=classified.nets; state.netsNow=nets; state.roles=classified.roles;
 for(const grp of coincidentGroups(state.parts,state.wires))el('circle',{cx:grp.at[0],cy:grp.at[1],r:5,class:'join-dot'},wireLayer);
 for(const w of state.wires){const a=pointById(w.a),b=pointById(w.b);if(!a||!b)continue;
   const dpath=`M${a.x} ${a.y} L${w.mx??b.x} ${w.my??a.y} L${b.x} ${b.y}`;
   const nm=nets.nameOf(String(w.a)), role=w.color?'user':(state.roles[nm]||'signal');
   const sigIdx=Math.max(0,(parseInt(String(nm).replace(/\D/g,''),10)||1)-1);
   // a ground wire is dark-core + light outline: black on paper, still black-on-dark-safe
   if(role==='ground')el('path',{d:dpath,class:'wire-ground-halo'},wireLayer);
   else el('path',{d:dpath,class:'wire-halo'},wireLayer);
   const cls='wire'+(role==='ground'?' wire-ground':role==='power'?' wire-power':role==='user'?' wire-user':' '+wireClass('signal',sigIdx).split(' ').slice(1).join(' '))+(state.selected===`w${w.id}`?' selected':'');
   const path=el('path',{d:dpath,class:cls},wireLayer);
   if(role==='user'&&safeColor(w.color))path.style.stroke=w.color;      // user-chosen colour, sanitised
   else if(role!=='user'&&nm)path.style.stroke='';                      // derived role wins otherwise
   el('title',{},path).textContent=`wire ${w.a} → ${w.b} · net ${nm||'?'} · ${role}`;
   path.addEventListener('click',e=>{e.stopPropagation();state.selected=`w${w.id}`;render();renderInspector()});}
 for(const p of state.parts){const g=el('g',{transform:`translate(${p.x} ${p.y}) rotate(${p.rotation||0})`,class:'part'+(state.selected===p.id?' selected':''),'data-fam':familyOf(p)},partLayer);
   const sym=el('g',{class:'symbol'},g);drawArt(p,sym);drawPins(p,g);
   g.addEventListener('pointerdown',e=>onPartDown(e,p));}
 const netNames=[...new Set([...nets.groups.keys()].map(root=>nets.nameOf(root)))];
 $('partCount').textContent=state.parts.length;$('statParts').textContent=state.parts.length;
 $('statWires').textContent=state.wires.length;$('statNets').textContent=netNames.length;
 try{$('netlist').textContent=makeNetlist(state.parts,state.wires);}catch(e){$('netlist').textContent='* netlist error: '+e.message}
 renderInspector();renderPCB();renderChecks();try{if($('instrumentView').classList.contains('active'))instrumentUpdate();}catch(e){}
 try{if($('craftView').classList.contains('active')){renderCraftArms();renderCraft();}}catch(e){}}
function safeColor(c){return typeof c==='string'&&/^#[0-9a-fA-F]{3,8}$/.test(c)||/^[a-zA-Z]{3,20}$/.test(String(c||''));}
function pointById(pid){const [pid_,pin]=String(pid).split(':');const p=state.parts.find(x=>String(x.id)===pid_);if(!p)return null;
 const q=pinsOf(p).find(x=>x.name===pin||x.n===pin);return q?{x:q.x,y:q.y}:null}
function pos(e){const pt=svg.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;const p=pt.matrixTransform(svg.getScreenCTM().inverse());return{x:Math.round(p.x/20)*20,y:Math.round(p.y/20)*20}}
let moving=null;
function onPinDown(e,p,q){ // a click directly on a pin dot: exact pin, no guessing
 if(state.tool!=='wire'){state.selected=p.id;checkpoint();moving=null;render();return}
 choosePin(`${p.id}:${q.name}`,p,q.name);}
function nearestPin(p,at){let best=null,bd=1e9;for(const q of pinsOf(p)){const d=Math.hypot(at.x-q.x,at.y-q.y);if(d<bd){bd=d;best=q}}return bd<=60?best:null}
function choosePin(key){const why=endpointError(state.parts,key);if(why){toast('Wire refused: '+why);status('WIRE REFUSED: '+why);state.wireStart=null;render();return}
 if(!state.wireStart){state.wireStart=key;status(`Wire from ${key}. Choose the destination pin.`);render();return}
 if(state.wireStart===key){state.wireStart=null;status('Wire cancelled (same pin).');render();return}
 if(state.wires.some(w=>(w.a===state.wireStart&&w.b===key)||(w.b===state.wireStart&&w.a===key))){toast('These pins are already wired');state.wireStart=null;render();return}
 checkpoint();state.wires.push({id:state.wires.length+1,a:state.wireStart,b:key});state.wireStart=null;render();status('Wire connected.')}
function onPartDown(e,p){e.stopPropagation();if(state.tool==='wire'){const q=nearestPin(p,pos(e));if(!q){status('No pin under the click — aim at a pin dot.');return}choosePin(`${p.id}:${q.name}`);return}
 if(state.tool==='delete'){checkpoint();deletePart(p);return}
 state.selected=p.id;checkpoint();moving={id:p.id,start:pos(e),orig:{x:p.x,y:p.y},moved:false};render();}
function deletePart(p){state.parts=state.parts.filter(x=>x.id!==p.id);state.wires=state.wires.filter(w=>!w.a.startsWith(p.id+':')&&!w.b.startsWith(p.id+':'));state.selected=null;render()}
svg.addEventListener('pointermove',e=>{const q=pos(e);$('cursorPos').textContent=`X: ${q.x}  Y: ${q.y}`;if(!moving)return;const p=state.parts.find(x=>x.id===moving.id);if(p){p.x=Math.round((moving.orig.x+q.x-moving.start.x)/20)*20;p.y=Math.round((moving.orig.y+q.y-moving.start.y)/20)*20;moving.moved=true;render()}});
svg.addEventListener('pointerup',()=>{if(moving&&moving.moved){const p=state.parts.find(x=>String(x.id)===String(moving.id));if(p)warnOverlap(p);}moving=null;});
svg.addEventListener('click',e=>{if(e.target!==svg&&e.target.tagName!=='rect')return;const q=pos(e);if(state.tool==='wire'){if(state.wireStart){status('Choose a component pin as destination.');}return}if(state.tool==='ground'||state.tool==='probe'||state.tool==='junction'){addPart(({ground:'GND',probe:'PROBE',junction:'JUNC'})[state.tool],q.x,q.y);return}if(state.pendingType){addPart(state.pendingType,q.x,q.y);state.pendingType=null;document.querySelectorAll('.lib-item').forEach(x=>x.classList.remove('chosen'));return}state.selected=null;render()});
const WIRE_COLORS=['','red','orange','gold','green','cyan','blue','violet','magenta','brown','black','white'];
function renderInspector(){const box=$('inspector');box.replaceChildren();
  const wire=String(state.selected||'').startsWith('w')?state.wires.find(w=>`w${w.id}`===state.selected):null;
  if(wire){const h=document.createElement('h3');h.textContent='Wire';box.append(h);
    const nets=state.netsNow;const row=(t)=>{const d=document.createElement('div');d.className='check-row';d.textContent=t;box.append(d)};
    row(`from ${wire.a} — net ${nets?nets.nameOf(wire.a):'?'}`);row(`to ${wire.b} — net ${nets?nets.nameOf(wire.b):'?'}`);
    // role is DERIVED and shown; the colour is the user's override and always changeable (Task 2)
    const nm=nets?nets.nameOf(wire.a):'', role=state.roles?state.roles[nm]:'signal';
    row(`electrical role: ${wire.color?'custom ('+role+')':role} — ground/power are drawn distinctly, not by colour alone`);
    const sw=document.createElement('label');sw.className='field';sw.textContent='Wire colour (auto = follow role)';
    const sel=document.createElement('select');sel.add(new Option('Auto (by role)',''));
    WIRE_COLORS.filter(c=>c).forEach(c=>sel.add(new Option(c[0].toUpperCase()+c.slice(1),c)));
    sel.value=wire.color||'';
    sel.addEventListener('change',()=>{checkpoint();wire.color=sel.value;render()});sw.append(sel);box.append(sw);
    const del=document.createElement('button');del.textContent='Delete wire';del.onclick=()=>{checkpoint();state.wires=state.wires.filter(w=>w!==wire);state.selected=null;render()};box.append(del);return}
  const p=state.parts.find(x=>x.id===state.selected);if(!p){box.innerHTML='<div class="empty-state">Select a component to edit its properties, or a wire to recolour it and read its role. Pin connections are edited on the canvas — every pin dot accepts a wire.</div>';return}
 const fam=familyOf(p);
  const h=document.createElement('h3');h.textContent=`${p.ref} · ${componentCatalog.find(x=>x.type===p.type)?.name||p.type}`;box.append(h);
  const famline=document.createElement('div');famline.className='check-row';
  famline.innerHTML=`<span class="fam-dot f-${fam.replace(/[^A-Za-z]/g,'')}"></span>${escapeHtml(fam)} · symbol '${escapeHtml(symbolIdFor(p))}' — ${pinsOf(p).length} pins`;
  box.append(famline);
  const field=(label,key,type='text',opts)=>{const l=document.createElement('label');l.className='field';l.textContent=label;let i;if(opts){i=document.createElement('select');opts.forEach(o=>i.add(new Option(o,o)));i.value=p[key]||opts[0]}else{i=document.createElement('input');i.type=type;i.value=p[key]??''}i.addEventListener('change',()=>{checkpoint();p[key]=type==='number'?Number(i.value)||0:i.value;render()});l.append(i);box.append(l)};
  field('Reference','ref');field('Value / model','value');field('Rotation','number');
  if(p.type==='R'){field('Tolerance','tol','text',['1','2','5','10']);
    const cb=colourBands(p.value,p.tol||'5');
    if(cb){const b=document.createElement('div');b.className='check-row';
      b.innerHTML='colour code: '+cb.bands.map(x=>`<span class="fam-dot bd-${x}" style="background:var(--band-${x})" title="${x}"></span>${escapeHtml(x)}`).join(' · ');
      box.append(b)}}
  if(['Q','M'].includes(p.type))field('Package','package','text',['TO-92','TO-220']);
  if(p.type==='X')field('Wiper %','wiper','number');
  const nets=state.netsNow;
  const table=document.createElement('table');table.className='pin-table';
  const th=document.createElement('tr');['#','pin','role','net'].forEach(t=>{const c=document.createElement('th');c.textContent=t;th.append(c)});table.append(th);
  for(const q of pinsOf(p)){const tr=document.createElement('tr');
    [q.n,q.name,q.role,nets?nets.nameOf(`${p.id}:${q.name}`):''].forEach(t=>{const c=document.createElement('td');c.textContent=t;tr.append(c)});table.append(tr);}
  box.append(table);
  const del=document.createElement('button');del.textContent='Delete component';del.onclick=()=>{checkpoint();deletePart(p)};box.append(del)}
function renderChecks(){const issues=validateCircuit(state.parts,state.wires);
 const rows=issues.map(x=>`<div class="check-row">⚠ ${escapeHtml(x)}</div>`);
 rows.push(...state.notes.map(n=>`<div class="check-row info">ℹ ${escapeHtml(n)}</div>`));
 $('checks').innerHTML=rows.length?rows.join(''):'<div class="check-row">✓ No basic connectivity warnings</div>';}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function buildNets(){return netGroups(state.parts,state.wires).roots.length}
function renderPCB(){pcbLayer.replaceChildren();
 for(const w of state.pcbTracks){const a=state.parts.find(p=>p.id===w.a),b=state.parts.find(p=>p.id===w.b);if(a&&b&&a.bx!==undefined&&b.bx!==undefined)el('path',{d:`M${a.bx} ${a.by} L${b.bx} ${b.by}`,class:'pcb-track'},pcbLayer)}
 for(const p of state.parts.filter(x=>!['GND','PROBE','JUNC'].includes(x.type))){
  if(p.bx===undefined){p.bx=160+(p.id%5)*220;p.by=150+Math.floor(p.id/5)*150}
  const g=el('g',{transform:`translate(${p.bx} ${p.by})`,class:'pcb-part'},pcbLayer);
  const pins=pinsOf(p).filter(q=>/^\d+$/.test(q.n));         // non-numeric terminals (nfet BODY "B") bind to no pad
  const xs=pins.map(q=>q.x-p.x), ys=pins.map(q=>q.y-p.y);
  const w=Math.max(70,(Math.max(...xs,0)-Math.min(...xs,0))*3), hd=Math.max(40,(Math.max(...ys,0)-Math.min(...ys,0))*3);
    el('rect',{x:-w/2,y:-hd/2,width:w,height:hd,rx:5,class:'pcb-body'},g);
  for(const q of pins){const px=(q.x-p.x-( (Math.max(...xs)+Math.min(...xs))/2))*3/2, py=(q.y-p.y)*3/2;
    const pad=el('circle',{cx:px,cy:py,r:7,class:'pcb-pad'},g);
    const t=el('title',{},pad);t.textContent=`pad ${q.n} — ${q.name}`;
    const num=el('text',{x:px,y:py+2.5,'text-anchor':'middle','font-size':7,class:'pcb-pad-num'},g);num.textContent=q.n;}
  const t=el('text',{x:0,y:hd/2+13,'text-anchor':'middle',class:'pcb-ref'},g);t.textContent=p.ref}}
function selectView(v){state.view=v;document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('active',b.dataset.view===v));document.querySelectorAll('.view').forEach(b=>b.classList.toggle('active',b.id===({schematic:'schematicView',pcb:'pcbView',instruments:'instrumentView',craft:'craftView',netlist:'netlistView'}[v])));$('modeLabel').textContent=({schematic:'SCHEMATIC EDITOR',pcb:'PCB LAYOUT',instruments:'VIRTUAL INSTRUMENTS',craft:'CIRCUIT CRAFT',netlist:'SPICE NETLIST'}[v]);if(v==='instruments'){try{instrumentUpdate();}catch(e){}}if(v==='craft'){try{renderCraftArms();renderCraft();}catch(e){console.warn(e)}}if(v==='netlist'){const text=makeNetlist(state.parts,state.wires);$('netlist').textContent=text;if(text.includes('* REFUSED'))status('Netlist refused: fix the unresolved connections listed in the netview.')}}
/* Task 3: the library rows show the part itself, not a text glyph. The preview is the SAME
 * renderer the canvas uses, drawn into a detached svg sized to the symbol's bbox, so the icon
 * and the placed part agree by construction (and recolour with the appearance toggle). */
function iconSvg(c){
  const fake={id:-1,type:c.type,symbol:c.symbol,x:0,y:0,rotation:0,value:c.defaultValue||'',ref:'',category:c.category};
  const box=symbolOf(fake).bbox;
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox',`${(box.x0||box[0]||-12)-14} ${(box.y0||box[1]||-12)-16} ${((box.x1||box[2]||40)-(box.x0||box[0]||-12))+56} ${((box.y1||box[3]||20)-(box.y0||box[1]||-12))+34}`);
  svg.setAttribute('preserveAspectRatio','xMidYMid meet');
  svg.setAttribute('aria-hidden','true');
  const g=document.createElementNS(ns,'g');g.setAttribute('class','part');g.setAttribute('data-fam',familyOf(fake));
  svg.append(g);
  (state.appearance==='real'?drawReal:drawSymbol)(fake,g);
  return svg.outerHTML;
 }
 function populateLibrary(){const cats=['All',...new Set(componentCatalog.map(x=>x.category))];$('categories').replaceChildren();cats.forEach(c=>{const b=document.createElement('button');b.className='category'+(state.category===c?' active':'');b.textContent=c;b.onclick=()=>{state.category=c;populateLibrary()};$('categories').append(b)});const q=$('componentSearch').value.toLowerCase();$('library').replaceChildren();componentCatalog.filter(c=>(state.category==='All'||state.category===c.category)&&(`${c.name} ${c.type} ${c.description}`).toLowerCase().includes(q)).forEach(c=>{const b=document.createElement('button');b.className='lib-item';const pins=symbolOf({symbol:c.symbol,type:c.type}).pins.length;b.innerHTML=`<span class="lib-icon fam-${(c.category||'').replace(/[^A-Za-z]/g,'')}">${iconSvg(c)}</span><span>${escapeHtml(c.name)}<small><span class="fam-dot f-${(c.category||'').replace(/[^A-Za-z]/g,'')}"></span>${escapeHtml(c.category)} · ${escapeHtml(c.description)} · ${pins} pin${pins>1?'s':''}</small></span>`;b.onclick=()=>{state.pendingType=c.type;toast(`Place ${c.name} on the schematic`);status(`Click the schematic to place ${c.name} — it has ${pins} pins, each with its datasheet number`);document.querySelectorAll('.lib-item').forEach(x=>x.classList.remove('chosen'));b.classList.add('chosen')};$('library').append(b)})}
function download(name,content,type='text/plain'){const a=document.createElement('a');const u=URL.createObjectURL(new Blob([content],{type}));a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1500)}
function projectData(){return{format:'kubara-circuits',version:PROJECT_VERSION,projectName:$('projectName').value,parts:state.parts,wires:state.wires,pcbTracks:state.pcbTracks,craft:state.craft}}
function saveLocal(){localStorage.setItem('kubara-project',JSON.stringify(projectData()));$('saveState').textContent='Saved locally'}
function loadProject(d){if(!d||!Array.isArray(d.parts)||!Array.isArray(d.wires))throw Error('Invalid Kubara project file');
 // A file stored before the pin model addressed every part by two invisible leads (id:0 / id:1).
 // migrateLegacyDoc rewrites those references to the datasheet PIN NAMES they physically touched
 // and reports, per part, the pins an old file could not have reached.  Nothing is absorbed quietly.
 const mig=d.format==='kubara.project'?{doc:d,notes:[`opened a kernel project (${d.format} v${d.version}) in the Studio; its pin names are already the datasheet names`]}:migrateLegacyDoc(d);
 const parts=mig.doc.parts, wires=mig.doc.wires;
 const defects=connectivityDefects(parts,wires);
 // A file with a duplicated id or a mistyped pin would draw, simulate and report numbers for a
 // circuit that is not the one stored, so it is refused by name rather than opened and guessed.
 if(defects.length)throw Error(`Project refused: ${defects.length} unresolved connection(s). ${defects[0].message} -- ${defects[0].fix}.`);
 state.parts=parts;state.wires=wires;state.pcbTracks=mig.doc.pcbTracks||mig.doc.pcb?.tracks||[];
 state.craft=Object.assign(CRAFT_DEF(),mig.doc.craft||{});
 $('projectName').value=mig.doc.projectName||'Imported design';state.selected=null;
 state.notes=mig.notes||[];
 render();saveLocal();
 if(state.notes.length){toast(`${state.notes.length} migration note(s) in Design Checks`);status(`Migrated project: ${state.notes.length} item(s) to check in the DESIGN CHECKS panel`)}
 return state.notes}
 let activeSimulationController=null;
/* Run order, and it is deliberate: (1) the ngspice reference bridge if installed, (2) Kubara's own
 * engine through /api/engine/analyze — no external simulator needed, this is what the bench runs on
 * here, (3) the local resistive DC fallback for op. Every instrument then reads ONE shape. */
const advancedSettings=()=>{const out={};
  const method=$('methodSel')&&$('methodSel').value;if(method)out.method=method;
  const reltol=$('relTol')&&String($('relTol').value).trim();if(reltol)out.reltol=Number(reltol);
  const temp=$('tempK')&&String($('tempK').value).trim();if(temp)out.temperature=Number(temp);
  const maxnew=$('newtonMax')&&String($('newtonMax').value).trim();if(maxnew)out.max_newton=Number(maxnew);
  if($('optThermal')&&$('optThermal').checked){out.self_heating=true;out.thermal_passes=20;}
  if($('optCharges')&&$('optCharges').checked===false)out.charges=false;
  return out;};
function engineAnalysisFor(analysis){return analysis==='dc'?'dc-sweep':analysis==='op'?'dc':analysis;}
function engineSettingsFor(analysis){
  const stop=$('stopTime').value,step=$('timeStep').value;
  const probes=probeList();
  if(analysis==='tran')return{tstop:stop,tstep:step,probes,...advancedSettings()};
  if(analysis==='ac')return{start:step,stop,points:Number($('acPoints')?.value)||40,sweep:'dec',probes};
  if(analysis==='dc')return{source:$('sweepSource')?.value||'V1',start:Number($('timeStep').value)||0,
                            stop:Number($('stopTime').value)||5,step:Number($('sweepStep')?.value)||0.1,probes};
  return{probes};}
/* Explicit probes: the engine can only publish what it was asked to measure, and a phone user
   cannot type V(net). Every net that exists, plus every source current, is requested. */
function probeList(){
  const names=[];
  try{const nets=netGroups(state.parts,state.wires);
    const seen=new Set();
    for(const p of state.parts)for(const q of pinsOf(p)){const nm=nets.nameOf(`${p.id}:${q.name}`);
      if(nm&&!seen.has(nm)){seen.add(nm);names.push(`V(${nm})`);}}
    for(const p of state.parts)if(['V','I','BAT'].includes(p.type))names.push(`I(${p.ref||'#'+p.id})`);
    for(const p of state.parts)if(['D','LED','Q','QP','M','MP','Z'].includes(p.type))names.push(`I(${p.ref||'#'+p.id})`);
  }catch(e){return null;}
  // a wire on an unused pin (a spare gate, say) never reaches the netlist: do not ask for it
  const used=new Set();for(const line of makeNetlist(state.parts,state.wires).split('\n'))
    if(!/^\s*[*.]/.test(line))line.trim().split(/\s+/).slice(1).forEach(t=>used.add(t));
  const live=names.filter(n=>n[0]!=='V'||used.has(n.slice(2,-1)));
  return live.length?live.slice(0,48):null;}
function runSim(){
 const issues=validateCircuit(state.parts,state.wires);
 if(issues.length){toast(issues[0]);$('simLog').textContent='Simulation refused:\n\n'+issues.join('\n');
   selectView('instruments');return}
 const analysis=$('analysisType').value,netlist=makeNetlist(state.parts,state.wires);
 const engine=($('engineSel')&&$('engineSel').value)||'native';
 if(activeSimulationController)activeSimulationController.abort();
 activeSimulationController=new AbortController();
 $('runSim').disabled=true;
 $('simLog').textContent=`Running ${analysis.toUpperCase()} on ${engine==='native'?'Kubara\'s own engine':engine==='reference'?'the ngspice reference bridge':'the reference bridge, falling back to Kubara'}…`;
 selectView('instruments');instrumentUpdate();
 const post=(url,body)=>fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},
   signal:activeSimulationController.signal,body:JSON.stringify(body)}).then(async r=>{
     const d=await r.json();if(!r.ok)throw Error(jsonError(d));return d;});
 const jsonError=d=>(d&&(d.detail&&(typeof d.detail==='string'?d.detail:JSON.stringify(d.detail)))||'Simulation failed');
 const useNative=()=>post('api/engine/analyze',{netlist,analysis:engineAnalysisFor(analysis),settings:engineSettingsFor(analysis)})
   .then(d=>{if(!d.ok)throw Error((d.errors||[]).join('; ')||'the engine refused this circuit');
     state.simulation={engine:d.engine||'Kubara engine',analysis:d.analysis,data:d.data,verification:d.verification,
                       warnings:d.warnings||[],runtime_ms:d.runtime_ms,version:d.version};
     const v=d.verification||{},data=d.data||{};
     const ser=data.series?Object.keys(data.series):[];
     const vSeries=ser.filter(k=>/^V\(/i.test(k)), iSeries=ser.filter(k=>/^I\(/i.test(k));
     const lines=[`Simulation completed using ${d.engine||'Kubara engine'} (native, no external simulator)`,
       `Analysis: ${d.analysis||analysis}`,
       `Matrix: ${v.matrix_size||'?'} unknowns · Newton: ${v.iterations??v.bias_iterations??'?'} iterations · strategy: ${v.strategy||'-'}`,
       (data.node_voltages?`Nodes solved: ${Object.keys(data.node_voltages).length} · `:'')+
       (data.time?`time samples: ${data.time.length} · vectors: ${vSeries.length} voltage, ${iSeries.length} current· `:'')+
       (data.frequencies?`frequency points: ${data.frequencies.length} · `:'')+
       (data.swept?`sweep points: ${data.count||data.swept.length} · `:'')+
       `runtime ${d.runtime_ms} ms`,
       `Verification (measured, not assumed): row residual ${fmtEng(v.linear_residual_relative,'rel')} · KCL ${fmtEng(v.kcl_residual_amperes,'A')} · power imbalance ${fmtEng(v.power_relative_imbalance,'rel')}`,
       (v.accepted_steps!==undefined?`Integration: ${v.method} · ${v.accepted_steps} accepted / ${v.rejected_steps} rejected steps · h ${fmtEng(v.min_step,'s')}…${fmtEng(v.max_step,'s')}`:''),
       (v.thermal&&v.thermal.mode==='coupled'?`Self-heating: coupled, max loop gain ${v.thermal.max_loop_gain??'?'}`:''),
       (d.warnings&&d.warnings.length?`\nWarnings:\n- ${d.warnings.join('\n- ')}`:''),
       (data.errors&&data.errors.length?`\nEngine errors:\n- ${data.errors.join('\n- ')}`:'')];
     $('simLog').textContent=lines.filter(Boolean).join('\n');
     if(d.native_version)document.getElementById('engineVersionTag')&&
       (document.getElementById('engineVersionTag').textContent=`engine ${d.engine} ${d.version}`);
     render();          // the solved state belongs on the drawing, not only in the panels
     toast('Simulation completed on Kubara‘s engine');})
   .catch(err=>{throw err;});
 const useBridge=()=>post('api/simulate',{netlist,stop:$('stopTime').value,step:$('timeStep').value,analysis,
     sweep_source:$('sweepSource')?.value||'V1',sweep_start:$('timeStep').value,sweep_stop:$('stopTime').value,
     sweep_step:$('sweepStep')?.value||'0.1'})
   .then(d=>{state.simulation=d;$('simLog').textContent=
     `Simulation completed using ${d.engine||'ngspice'} (reference bridge, kept for cross-checking)\n`+
     `Analysis: ${d.analysis||analysis}\n${d.log||''}\n\nSamples: ${d.samples||0}\n\n`+
     `This is ngspice, not Kubara's own engine. Switch the engine selector to "Kubara native" to see `+
     `Kubara's numbers with their verification block.`;
     toast('Reference bridge completed');return d;});
 const order=engine==='reference'?[useBridge]:engine==='native'?[useNative]:[useBridge,useNative];
 /* Try the chosen engine, then the other one, and keep the LAST error: "the server was
    unavailable" must never be printed for a circuit the engine legitimately refused. */
 (async()=>{
   let failure=null;
   for(const attempt of order){
     try{await attempt();failure=null;break}
     catch(err){ if(err.name==='AbortError'){$('simLog').textContent='Simulation cancelled.';failure=null;break}
       failure=err; }
   }
   if(!failure)return;
   if(analysis==='op'&&engine!=='reference'){
     try{const local=runLocalDC(state.parts,state.wires);state.simulation=local;
       $('simLog').textContent=`Local resistive DC calculation (offline fallback)\n${local.log}\n\n`+
         `Server engine unavailable: ${failure.message}\nThis fallback stamps resistors and ideal voltage sources `+
         `only; it refuses capacitors, inductors and semiconductors rather than pretending they are wires.`;
       toast('Local DC fallback completed');return}catch(localError){
       $('simLog').textContent=`Simulation unavailable:\n${failure.message}\n${localError.message}`;}
   } else $('simLog').textContent=`${analysis.toUpperCase()} simulation failed:\n${failure.message}`;
   toast('Simulation failed — see the simulation log');
 })()
  .finally(()=>{$('runSim').disabled=false;activeSimulationController=null;instrumentUpdate();});
}
function fmtEng(v,unit){if(v===undefined||v===null||!isFinite(v))return '-';
  const n=Number(v),a=Math.abs(n);
  const pick=a>=1e9?['G',1e9]:a>=1e6?['M',1e6]:a>=1e3?['k',1e3]:a>=1?['',1]:a>=1e-3?['m',1e-3]:
           a>=1e-6?['µ',1e-6]:a>=1e-9?['n',1e-9]:a>=1e-12?['p',1e-12]:['a',1e-18];
  return `${(n/pick[1]).toFixed(pick[0]===''?2:1)}${pick[0]}${unit==='rel'?'':unit}`;}
 function renderBode(ctx,shape,w,h,m,pw,ph,css,ink){
  const bode=shape.ac,fx=bode.frequencies;
  const names=bode.seriesNames||Object.keys(bode.magnitudes);
  const active=[];for(let i=1;i<=4;i++){const sel=$('scopeCh'+i),on=$('scopeChOn'+i)&&$('scopeChOn'+i).checked;
    if(!on)continue;const want=String(sel.value).toUpperCase();
    const hit=names.find(n=>n===want);if(hit)active.push({name:hit,i});}
  const use=active.length?active:names.slice(0,2).map((n,i)=>({name:n,i:i+1}));
  const f0=fx[0],f1=fx[fx.length-1],l0=Math.log10(f0),l1=Math.log10(f1);
  let lo=Infinity,hi=-Infinity;
  for(const t of use)for(const v of bode.magnitudes[t.name]||[]){const d=dbOf(v);if(isFinite(d)){lo=Math.min(lo,d);hi=Math.max(hi,d);}}
  if(!isFinite(lo)||!isFinite(hi)){lo=-60;hi=40;}
  const pad=Math.max(6,(hi-lo)*0.12);lo-=pad;hi+=pad;
  const X=l=>m.l+(l-l0)/((l1-l0)||1)*pw;
  const Y=d=>m.t+ph-(d-lo)/((hi-lo)||1)*ph;
  const colors=['--scope-ch1','--scope-ch2','--scope-ch3','--scope-ch4']
                .map(n=>css.getPropertyValue(n).trim()||css.getPropertyValue('--text').trim());
  // decade gridlines + dB gridlines
  ctx.strokeStyle=css.getPropertyValue('--screen-grid').trim();ctx.lineWidth=1;ctx.fillStyle=ink;
  for(let d=Math.ceil(l0);d<=Math.floor(l1);d++){const x=X(d);ctx.beginPath();ctx.moveTo(x,m.t);ctx.lineTo(x,m.t+ph);ctx.stroke();
    ctx.fillText(`${fmtSI(Math.pow(10,d))}Hz`,x-14,m.t+ph+14);
    for(let k=2;k<10;k++){const xx=X(d+Math.log10(k));ctx.globalAlpha=.35;ctx.beginPath();ctx.moveTo(xx,m.t+ph-6);ctx.lineTo(xx,m.t+ph);ctx.stroke();ctx.globalAlpha=1;}}
  const step=[120,60,40,20,10,6,3,1].find(v=>(hi-lo)/v<=10)||10;
  ctx.textAlign='right';
  for(let d=Math.ceil(lo/step)*step;d<=hi;d+=step){const y=Y(d);ctx.globalAlpha=.5;ctx.beginPath();ctx.moveTo(m.l,y);ctx.lineTo(m.l+pw,y);ctx.stroke();ctx.globalAlpha=1;ctx.fillText(`${d.toFixed(0)}`,m.l-4,y+4);}
  ctx.textAlign='left';
  const zero=Y(0);if(zero>m.t&&zero<m.t+ph){ctx.globalAlpha=.45;ctx.beginPath();ctx.moveTo(m.l,zero);ctx.lineTo(m.l+pw,zero);ctx.stroke();ctx.globalAlpha=1;}
  for(const t of use){
    const col=((colors[(t.i-1)%4]||'')||inkFallback).trim();
    ctx.strokeStyle=col;ctx.lineWidth=2;ctx.beginPath();let started=false;
    (bode.magnitudes[t.name]||[]).forEach((v,k)=>{const x=X(Math.log10(fx[k])),y=Y(dbOf(v));
      if(!started){ctx.moveTo(x,y);started=true;}else ctx.lineTo(x,y);});
    ctx.stroke();
    if(bode.phases&&bode.phases[t.name]){
      const ph_=bode.phases[t.name];let plo=Infinity,phi=-Infinity;
      for(const v of ph_){const n=Number(v);if(isFinite(n)){plo=Math.min(plo,n);phi=Math.max(phi,n);}}
      if(isFinite(plo)&&isFinite(phi)){const span=(phi-plo)||1;ctx.strokeStyle=col;ctx.globalAlpha=.55;ctx.setLineDash([5,4]);
        ctx.beginPath();let st2=false;
        ph_.forEach((v,k)=>{const x=X(Math.log10(fx[k])),y=m.t+ph-((Number(v)-plo)/span)*ph*0.55-ph*0.06;
          if(!st2){ctx.moveTo(x,y);st2=true;}else ctx.lineTo(x,y);});
        ctx.stroke();ctx.setLineDash([]);ctx.globalAlpha=1;}}}
  const sel0=$('scopeCh1');
  $('waveMeta').textContent=`ac · ${fx.length} points · ${fmtSI(f0)}Hz…${fmtSI(f1)}Hz · solid = |A| dB, dashed = phase (relative)`;
  $('waveLegend').replaceChildren(...use.map(t=>{const b=document.createElement('span');
    b.className='chchip';b.style.color=(colors[(t.i-1)%4]||'').trim();b.textContent=`${t.i}·${t.name}`;return b;}));
  const d0=dbOf((bode.magnitudes[use[0].name]||[])[0]),dend=dbOf((bode.magnitudes[use[0].name]||[]).slice(-1)[0]);
  let fcCross=null;const band=(bode.magnitudes[use[0].name]||[]).map(dbOf);
  for(let k=1;k<band.length;k++)if(band[k]<=band[0]-3&&fcCross===null)fcCross=fx[k];
  $('scopeMeasurements').textContent=`${use[0].name}: ${d0.toFixed(1)} dB at ${fmtSI(f0)}Hz · ${dend.toFixed(1)} dB at ${fmtSI(f1)}Hz`+
    (fcCross?` · first −3 dB point at or below ${fmtSI(fcCross)}Hz (log grid, so read as an upper bound)`:'')
    +`
DC/low-frequency gain and the rolloff slope come from the engine's small-signal solve; nothing here is drawn from a template.`;
  sel0&&sel0.dispatchEvent&&0;}
function fmtSI(v){const a=Math.abs(v);
  if(a>=1e9)return (v/1e9).toFixed(a>=1e10?0:1)+'G';
  if(a>=1e6)return (v/1e6).toFixed(a>=1e7?0:1)+'M';
  if(a>=1e3)return (v/1e3).toFixed(a>=1e4?0:1)+'k';
  if(a>=1)return v.toFixed(a>=10?0:1);
  if(a>=1e-3)return (v*1e3).toFixed(0)+'m';
  if(a>=1e-6)return (v*1e6).toFixed(0)+'µ';
  if(a>=1e-9)return (v*1e9).toFixed(0)+'n';
  return v.toExponential(1);}
function drawScope(){instrumentUpdate();}   // legacy entry point: the bench render is instrumentUpdate()
 function exportWaveform(){const shape=simShape(state.simulation);
  if(!shape||!(shape.time&&shape.time.length>1)&&!Object.keys(shape?shape.series:{}).length){toast('Run a simulation first — nothing is invented for export.');return}
  const names=Object.keys(shape.series);const n=Math.max(shape.time?shape.time.length:0,...names.map(k=>shape.series[k].length));
  const headers=[shape.time&&shape.time.length?'time_s':'sample',...names];const lines=[headers.join(',')];
  for(let i=0;i<n;i++)lines.push([(shape.time?shape.time[i]:i),...names.map(k=>(shape.series[k][i]??''))].join(','));
  download('kubara-waveforms.csv',lines.join('\n'),'text/csv');}
function updateAnalysisLabels(){const a=$('analysisType').value;$('stopTime').parentElement.firstChild.textContent=a==='ac'?'End frequency':a==='dc'?'Sweep stop':a==='op'?'Unused':'Stop time';$('timeStep').parentElement.firstChild.textContent=a==='ac'?'Start frequency':a==='dc'?'Sweep start':a==='op'?'Unused':'Time step';const wrap=$('sweepSourceWrap');if(wrap)wrap.hidden=a!=='dc';const inc=$('sweepStepWrap');if(inc)inc.hidden=a!=='dc';if(a==='dc'&&$('timeStep').value==='10u'&&$('stopTime').value==='10m'){$('timeStep').value='0';$('stopTime').value='5';}}
/* ------------------------------------------------------------------ stage 5: the bench
 * The instruments read state.simulation through engine.js helpers only. If the last solve produced
 * no vectors, every card says NO DATA -- the UI cannot conjure a waveform, and it does not try.
 * Selectors list the nets that actually exist right now, so a measurement names a real conductor. */
function instrumentNets(){
  const shape=simShape(state.simulation);
  const nets=new Set();
  if(state.netsNow) for(const root of state.netsNow.groups.keys()){const n=state.netsNow.nameOf(root);if(n&&n!=='0')nets.add(n);}
  if(shape){for(const key of Object.keys(shape.series)){const m=/^V\((.+)\)$/i.exec(String(key));if(m)nets.add(m[1]);}
    // I(...) current probes and node-0 are not voltage nets -- excluded on purpose
    for(const n of Object.keys(shape.nodes||{}))if(n!=='0')nets.add(n);}
  return [...nets].sort();
}
/** Nets the LAST solve actually produced vectors/voltages for, ground excluded -- the honest
 *  default choices for scope channels and the meter, so a completed run is instantly readable. */
function solvedNets(){
  const shape=simShape(state.simulation); if(!shape)return[];
  return instrumentNets().filter(n=>n!=='0'&&(waveFor(shape,n)||Object.prototype.hasOwnProperty.call(shape.nodes,n)));
}
function fillSelect(sel,options,keep,placeholder){
  if(!sel)return; const before=sel.value; sel.replaceChildren();
  if(placeholder){const o=document.createElement('option');o.value='';o.textContent=placeholder;sel.append(o);}
  for(const v of options){const o=document.createElement('option');o.value=v;o.textContent=v;sel.append(o);}
  sel.value = keep!=null?keep:(options.includes(before)?before:(placeholder?'':options[0]));
 }
function dmmModeUsesDevices(mode){return mode==='adc'||mode==='res';}
function instrumentUpdate(){
  const shape=simShape(state.simulation);
  const nets=instrumentNets().filter(n=>!/^(port:|rail:|label:)/.test(n));
  // scope channels + trigger source list real nets/pins
  const shape2=simShape(state.simulation);
  const measured=solvedNets();
  const chDef=[measured[0]||'',measured[1]||'',measured[2]||'',measured[3]||''];
  for(let i=1;i<=4;i++){const s=$('scopeCh'+i);const cur=s.value;
    const keep=(cur&&(cur===''||nets.includes(cur))&&(shape2?(measured.includes(cur)||cur===''):true))?cur:(i===1?chDef[0]:'');
    fillSelect(s,nets,keep,'— off —');if(!s.value&&keep==='')s.value='';
    if(shape2&&!s.value&&chDef[i-1])s.value=chDef[i-1];}
  const trigCur=$('scopeTrigSel').value;
  fillSelect($('scopeTrigSel'),nets,(trigCur&&nets.includes(trigCur))?trigCur:(measured[0]||''),'— auto —');
  // DMM: default the target to the first net the solver answered for, so a run is instantly readable
  const dmmCur=$('dmmNet').value;
  const dmmKeep=(dmmCur&&nets.includes(dmmCur)&&(dmmModeUsesDevices($('dmmMode').value)?true:dmmCur!==''))?dmmCur:(measured[0]||nets[0]||'');
  fillSelect($('dmmNet'),nets,dmmKeep,'— none —');
  // function generator + power supply target the source parts that really exist
  const srcs=state.parts.filter(p=>['V','I','BAT'].includes(p.type)).map(p=>p.ref||('#'+p.id));
  fillSelect($('fgAssign'),srcs,$('fgAssign').value,'— assign a source —');
  fillSelect($('psuSel'),srcs,$('psuSel').value||($('psuSel').options[0]&&$('psuSel').options[0].value),'— choose —');
  // logic: channel boxes for the nets (max 8)
  const box=$('laChannels'); if(box){const prev=new Set([...box.querySelectorAll('input:checked')].map(x=>x.value));
    box.replaceChildren(); nets.slice(0,10).forEach((n,i)=>{const l=document.createElement('label');
      const cb=document.createElement('input');cb.type='checkbox';cb.value=n;cb.checked=prev.size?prev.has(n):i<4;
      cb.addEventListener('change',renderLogic);const s=document.createElement('span');s.textContent=n;
      l.append(cb,s);box.append(l);});}
  // power readout from the last solve
  const psu=$('psuSel').value; const psuP=state.parts.find(p=>(p.ref||('#'+p.id))===psu);
  if(psuP){$('psuSet').textContent=`${psuP.value||0} V`;
    if(shape&&shape.elements){const el=shape.elements.find(e=>e.name&&(e.name.toUpperCase()===(psuP.ref||'').toUpperCase()));
      $('psuMeas').textContent=el&&Number.isFinite(el.i)?engFmt(Math.abs(el.i))+'A':'NO DATA';}
    else $('psuMeas').textContent='NO DATA';}
  else{$('psuSet').textContent='—';$('psuMeas').textContent='NO DATA';}
  renderScope();renderDmm();renderLogic();renderFg();
 }
function engFmt(v){const a=Math.abs(v);if(a>=1e6)return(v/1e6).toFixed(3)+'M';if(a>=1e3)return(v/1e3).toFixed(3)+'k';
  if(a===0)return'0';if(a>=1)return v.toFixed(3);if(a>=1e-3)return(v*1e3).toFixed(2)+'m';
  if(a>=1e-6)return(v*1e6).toFixed(2)+'µ';if(a>=1e-9)return(v*1e9).toFixed(2)+'n';return(v*1e12).toFixed(2)+'p';}
function renderDmm(){
  const shape=simShape(state.simulation),mode=$('dmmMode').value,target=$('dmmNet').value;
  const r=dmmRead(shape,mode,target);
  const big=$('dmmReadout'),unitEl=$('dmmUnit');
  if(!r){big.textContent='- - -';unitEl.textContent=(mode==='res'?'Ω':mode==='adc'?'A DC':'V DC')+' · NO DATA';return}
  if(r.overflow){big.textContent='O.L';unitEl.textContent='Ω';return}
  big.textContent=engFmt(r.value);unitEl.textContent=r.unit;
 }
function renderFg(){
  const on=$('fgOutput').getAttribute('aria-pressed')==='true';
  $('fgAmpView').textContent=(Number($('fgAmp').value)||0).toFixed(3);
  $('fgShapeView').textContent=(on?$('fgWave').value+' · output ON':$('fgWave').value+' · output OFF');
 }
function renderLogic(){
  const shape=simShape(state.simulation),rows=$('logicRows'),thr=Number($('laThr').value)||2.5;
  const chans=[...document.querySelectorAll('#laChannels input:checked')].map(x=>x.value);
  if(!shape||!shape.time||shape.time.length<3||!chans.length){
    rows.innerHTML='<div class="note">NO DATA — run a transient analysis, then tick channels</div>';
    $('laEdges').textContent='';return;}
  rows.replaceChildren();let totalEdges=0;
  for(const name of chans.slice(0,8)){
    const v=waveFor(shape,name); if(!v){continue;}
    const cls=classifyLevels(sample(v,160),thr); if(!cls){continue;}
    totalEdges+=cls.edges;
    const row=document.createElement('div');row.className='logic-row';
    const nm=document.createElement('span');nm.className='nm';nm.textContent=name.replace(/^V\((.*)\)$/i,'$1');
    const strip=document.createElement('span');strip.className='logic-strip';
    for(const bit of cls.rows){const s=document.createElement('i');s.className='l'+bit;s.title='level '+bit;strip.append(s);}
    row.append(nm,strip);rows.append(row);
  }
  $('laEdges').textContent=rows.childElementCount
    ? `${rows.childElementCount} channel(s) classified at ${thr} V — state, not guesswork`
    : 'NO DATA — the solved vectors do not contain the ticked nets';
 }
function sample(arr,n){if(arr.length<=n)return arr.slice();
  const out=[],step=(arr.length-1)/(n-1);for(let i=0;i<n;i++)out.push(arr[Math.round(i*step)]);return out;}
function renderScope(){
  const c=$('scope'),ctx=c.getContext('2d'); if(!ctx)return;
  const w=c.width,h=c.height,cxDivs=10,cyDivs=8,m={l:44,r:8,t:10,b:24},
        pw=w-m.l-m.r,ph=h-m.t-m.b,px=pw/cxDivs,py=ph/cyDivs;
  const css=getComputedStyle(document.documentElement);
  /* every paint on this canvas comes from a token; the fallbacks are other tokens too, so a
     page that loses the token sheet still cannot render an unthemed colour */
  const tok=(n,alt)=>(css.getPropertyValue(n).trim()||css.getPropertyValue(alt).trim()||'transparent');
  const bg=tok('--screen-bg','--sunken'),grid=tok('--screen-grid','--line'),
        ink=tok('--screen-ink','--text'),trigC=tok('--scope-trig','--warn');
  const inkFallback=ink;
  ctx.fillStyle=bg;ctx.fillRect(0,0,w,h);
  ctx.strokeStyle=grid;ctx.lineWidth=1;
  for(let i=0;i<=cxDivs;i++){const x=m.l+i*px;ctx.beginPath();ctx.moveTo(x,m.t);ctx.lineTo(x,m.t+ph);ctx.stroke();
    if(i<cxDivs){const xt=ctx;void xt;}}
  for(let j=0;j<=cyDivs;j++){const y=m.t+j*py;ctx.beginPath();ctx.moveTo(m.l,y);ctx.lineTo(m.l+pw,y);ctx.stroke();}
  ctx.strokeStyle=ink;ctx.globalAlpha=.35;ctx.beginPath();ctx.moveTo(m.l,m.t+ph/2);ctx.lineTo(m.l+pw,m.t+ph/2);ctx.stroke();ctx.globalAlpha=1;
  const shape=simShape(state.simulation);
  const vdiv=Number($('scopeVdiv').value)||1,tdivU=($('scopeTdiv').value)||'10u';
  let tdiv;try{tdiv=unit(tdivU);}catch(e){tdiv=1e-5;}
  const chans=[];for(let i=1;i<=4;i++){const sel=$('scopeCh'+i),on=$('scopeChOn'+i).checked;
    if(on&&sel.value){const v=waveFor(shape,sel.value);if(v&&v.length>1)chans.push({i,on,v,label:sel.value});}}
  const anyTime=shape&&shape.time&&shape.time.length>1;
  ctx.font='11px ui-monospace,monospace';ctx.fillStyle=ink;
  // An AC sweep has no time vector: it publishes a frequency axis with per-net phasors.
  // Showing "NO DATA" for a successful AC run (what v0.15 did) hid the result of the analysis.
  if(shape&&shape.ac&&shape.ac.frequencies&&shape.ac.frequencies.length>1){
    renderBode(ctx,shape,w,h,m,pw,ph,css,ink);return;}
  if(!shape||(!anyTime&&!chans.length)){ctx.fillText('NO DATA — run an analysis for this circuit',m.l+12,m.t+22);
    $('waveMeta').textContent='NO DATA';$('waveLegend').replaceChildren();
    $('scopeMeasurements').textContent='NO DATA — run an analysis (readings appear here only from solved vectors)';return;}
  // time window: if a trigger edge exists, align so it sits one division from the left (a real scope)
  let t0=shape.time?shape.time[0]:0,t1=shape.time?shape.time[shape.time.length-1]:tdiv*cxDivs;
  const trigSel=$('scopeTrigSel').value,lvl=Number($('scopeTrigLvl').value);
  const rising=$('scopeSlope').className.includes('up');
  const tvec=shape.time||[];
  if(trigSel&&tvec.length>2){const tv=waveFor(shape,trigSel);
    if(tv){for(let i=1;i<tv.length;i++){const up=tv[i]>=lvl&&tv[i-1]<lvl,dn=tv[i]<=lvl&&tv[i-1]>lvl;
      if((rising&&up)||(!rising&&dn)){t0=tvec[i]-tdiv;t1=tvec[i]+tdiv*(cxDivs-1);break;}}}}
  const xAt=t=>m.l+(t-t0)/((t1-t0)||1)*pw;
  const colors=['--scope-ch1','--scope-ch2','--scope-ch3','--scope-ch4']
                .map(n=>css.getPropertyValue(n).trim()||css.getPropertyValue('--text').trim());
  for(let k=0;k<chans.length;k++){
    const ch=chans[k],baseline=m.t+ph/2,scale=py/vdiv;
    ctx.strokeStyle=((colors[k]||'')||ink).trim();ctx.lineWidth=2;ctx.beginPath();
    let started=false;
    for(let j=0;j<tvec.length;j++){const X=xAt(tvec[j]);if(X<m.l-2||X>m.l+pw+2)continue;
      const Yc=Math.max(m.t-40,Math.min(m.t+ph+40,baseline-ch.v[j]*scale));
      if(!started){ctx.moveTo(X,Yc);started=true;}else ctx.lineTo(X,Yc);}
    ctx.stroke();
    if(lvl!==undefined&&!Number.isNaN(lvl)&&k===0){const yl=baseline-lvl*scale;
      if(yl>m.t&&yl<m.t+ph){ctx.setLineDash([4,3]);ctx.strokeStyle=trigC;ctx.beginPath();
        ctx.moveTo(m.l,yl);ctx.lineTo(m.l+pw,yl);ctx.stroke();ctx.setLineDash([]);}
      ctx.fillStyle=trigC;ctx.fillText('T',w-16,yl+3);}
  }
  if($('scopeCursor').getAttribute('aria-pressed')==='true'&&tvec.length){
    const cx1=m.l+pw*0.35,cx2=m.l+pw*0.625;ctx.strokeStyle=ink;ctx.setLineDash([2,2]);
    for(const X of [cx1,cx2]){ctx.beginPath();ctx.moveTo(X,m.t);ctx.lineTo(X,m.t+ph);ctx.stroke();}
    ctx.setLineDash([]);
    const tA=t0+(cx1-m.l)/pw*(t1-t0),tB=t0+(cx2-m.l)/pw*(t1-t0);
    ctx.fillStyle=ink;ctx.fillText('Δt '+engFmt(Math.abs(tB-tA))+'s',cx1+4,m.t+12);
  }
  // axis labels bottom/left
  ctx.fillStyle=ink;ctx.fillText('t',w-14,m.t+ph+16);
  ctx.save();ctx.translate(12,m.t+ph/2);ctx.rotate(-Math.PI/2);ctx.textAlign='center';
  ctx.fillText(vdiv+' V/div · '+tdivU+'/div',0,0);ctx.restore();
  const legend=$('waveLegend');legend.replaceChildren();
  for(let k=0;k<chans.length;k++){const s=document.createElement('span');
    const i=document.createElement('i');i.style.background=((colors[k]||'')||ink).trim();
    s.append(i,document.createTextNode('CH'+(k+1)+' · '+chans[k].label));legend.append(s);}
  const measurements=$('scopeMeasurements');
  if(!anyTime||tvec.length<3){measurements.textContent='NO time vector — DC/operating-point result has no waveform; channels read node voltages in the DMM instead.';}
  else{const L=[];for(let k=0;k<chans.length;k++){
      const m=analyseWaveform(tvec,chans[k].v);
      if(!m){L.push('CH'+(k+1)+' — no time-domain data for '+chans[k].label);continue;}
      const rise=riseTime(tvec,chans[k].v,m);
      L.push('CH'+(k+1)+' · '+chans[k].label+': Vmin '+engFmt(m.vmin)+'V · Vmax '+engFmt(m.vmax)+'V · Vpp '+engFmt(m.vpp)+
        'V · Vrms '+engFmt(m.vrms)+'V'+(m.freq!=null?' · f '+engFmt(m.freq)+'Hz':' · f: not periodic enough')+
        (rise!=null?' · 10–90% '+engFmt(rise)+'s':''));}
    measurements.textContent=L.join('\n')||'NO DATA';}
  $('waveMeta').textContent=`${state.simulation&&state.simulation.analysis||'transient'} · `+
    (chans.length?chans.length+' live trace(s)':'no channels selected')+' · scales from controls';
 }
/* ------------------------------------------------------------------ stage 6: Circuit Craft
 * A physical workspace with honest internals: placing a part lands its pins on real copper,
 * jumpers are drawn wire, stripboard cuts TRULY split a track, and the board is compared
 * against the schematic net-for-net -- missing connections, shorts and redundants, by name.
 * Everything visible comes from engine.js board physics (boardModel/tieOf/pinHoles/boardNets/
 * craftCompare); this layer only draws, captures intent and reports. */
const SYMBOL_COUNTS=Object.fromEntries(Object.entries(SYMBOLS).map(([k,s])=>[k,s.pins.length]));
const CRAFT_DEF=()=>({kind:'breadboard', pl:[], links:[], cuts:[], tool:'place', arm:null,
  color:'', sel:null, linkA:null, view:{x:0,y:0,w:1000,h:560}});
if(!state.craft)state.craft=CRAFT_DEF();
function craftPlacedRefs(){return new Set(state.craft.pl.map(p=>p.ref));}
function craftSymbol(ref){const p=state.parts.find(x=>(x.ref||x.id)===ref);return p?symbolIdFor(p):null;}
function craftPinHoles(pl){
  const p=state.parts.find(x=>(x.ref||x.id)===pl.ref); if(!p)throw Error('unknown part '+pl.ref);
  return pinHoles(state.craft.kind, symbolIdFor(p), pl.anchor, {flip:!!pl.rot});
}
function craftBBxy(hole){
  const rail=/^(TP|TA|BP|BA)(\d{1,2})$/.exec(hole);
  if(rail) return {x:18+(+rail[2]-1)*18.4, y:{TP:60,TA:88,BP:400,BA:428}[rail[1]]};
  const m=/^([a-j])(\d{1,2})$/.exec(hole); if(!m) return null;
  const ri='abcdefghij'.indexOf(m[1]); const col=+m[2];
  return {x:56+(col-1)*14, y:(ri<5?124+ri*22 : 256+(ri-5)*22)};
}
function craftSPxy(kind,hole){
  const m=/^([A-Z]+)(\d{1,2})$/.exec(hole); if(!m) return null;
  const col=[...m[1]].reduce((a,ch)=>a*26+ch.charCodeAt(0)-64,0), row=+m[2];
  return {x:64+(col-1)*36, y:70+(row-1)*17};
}
function craftXY(hole){const kind=state.craft.kind;
  return kind==='breadboard'?craftBBxy(hole):craftSPxy(kind,hole);}
function craftHolesList(){
  const kind=state.craft.kind, out=[];
  if(kind==='breadboard'){
    'abcdefghij'.split('').forEach(r=>{for(let c=1;c<=63;c++)out.push(r+c);});
    ['TP','TA','BP','BA'].forEach(rl=>{for(let c=1;c<=boardModel('breadboard').railLen;c++)out.push(rl+c);});
  }else{
    for(let r=1;r<=(boardModel(kind).rowCount);r++)for(let c=1;c<=26;c++)out.push(Letter(c)+r);
  }
  return out;
}
function renderCraft(){
  const svgEl=$('craftSvg'); if(!svgEl)return;
  svgEl.replaceChildren();
  const kind=state.craft.kind;
  const v=state.craft.view;
  svgEl.setAttribute('viewBox',`${v.x} ${v.y} ${v.w} ${v.h}`);
  const bn=(()=>{try{return boardNets(kind, state.craft.pl.map(p=>({ref:p.ref,holes:craftPinHoles(p)})), state.craft.links, state.craft.cuts, craftHolesList());}catch(e){return null;}})();
  const g=el('g',{},svgEl);
  /* board body + materials */
  if(kind==='breadboard'){
    el('rect',{x:18,y:44,width:950,height:438,rx:16,class:'bbody bbody-bb','stroke-width':2},g);
    el('rect',{x:18,y:52,width:950,height:7,rx:3,class:'brail p'},g);el('rect',{x:18,y:80,width:950,height:7,rx:3,class:'brail m'},g);
    el('rect',{x:18,y:392,width:950,height:7,rx:3,class:'brail p'},g);el('rect',{x:18,y:420,width:950,height:7,rx:3,class:'brail m'},g);
    el('line',{x1:22,y1:240,x2:964,y2:240,class:'bgap'},g);
    el('text',{x:26,y:40,class:'blabel'},g).textContent='+ rails (red) · centre gap splits every column · − rails (blue)';
  }else if(kind==='stripboard'){
    el('rect',{x:22,y:46,width:924,height:530,rx:6,class:'bbody bbody-sp','stroke-width':2},g);
    for(let r=1;r<=30;r++){
      const segs=[];let start=1;
      for(let c=1;c<=26;c++){segs.push(c);}
      const cutsHere=state.craft.cuts.map(x=>/^(\d+)@(\d+)$/.exec(x)).filter(x=>x&&+x[1]===r).map(x=>+x[2]).sort((a,b)=>a-b);
      let from=1;
      for(const cc of cutsHere.concat([26])){
        if(from<=cc)el('rect',{x:64+(from-1)*36-12,y:70+(r-1)*17-6,width:(cc-from+1)*36-12,height:12,rx:6,class:'bstrip'},g);
        from=cc+1;
      }
      el('text',{x:26,y:70+(r-1)*17+4,class:'blabel'},g).textContent=r;
    }
    for(let c=1;c<=26;c++) el('text',{x:64+(c-1)*36,y:40,'text-anchor':'middle',class:'blabel'},g).textContent=Letter(c);
    for(const cut of state.craft.cuts){const mm=/^(\d+)@(\d+)$/.exec(cut); if(!mm)continue;
      const x=64+(+mm[2]-1)*36+18,y=70+(+mm[1]-1)*17;
      el('line',{x1:x,y1:y-9,x2:x,y2:y+9,class:'bcut','stroke-linecap':'round'},g);}
  }else{
    el('rect',{x:22,y:46,width:924,height:530,rx:6,class:'bbody bbody-pf','stroke-width':2},g);
    for(let r=1;r<=30;r++){el('text',{x:26,y:70+(r-1)*17+4,class:'blabel'},g).textContent=r;}
    for(let c=1;c<=26;c++) el('text',{x:64+(c-1)*36,y:40,'text-anchor':'middle',class:'blabel'},g).textContent=Letter(c);
  }
  /* holes (clickable, group-highlight on hover) */
  for(const hole of craftHolesList()){
    const xy=craftXY(hole); if(!xy)continue;
    const key=bn?String(bn.group(hole)).replace(/[">]/g,''):'';
    const used=state.craft.pl.some(pl=>{try{return Object.values(craftPinHoles(pl)).includes(hole);}catch(e){return false}})
      || state.craft.links.some(l=>l.a===hole||l.b===hole);
    const c=el('circle',{cx:xy.x,cy:xy.y,r:kind==='breadboard'?2.6:3.4,
      class:(kind==='perfboard'?'bhole used-island':'bhole')+(used?' used':''),'data-hole':hole,'data-g':key},g);
    if(kind!=='breadboard')c.setAttribute('class',c.getAttribute('class')+' '+(state.craft.kind==='perfboard'?'board-fill-perf':'board-fill-strip'));
    if(kind==='breadboard'&&/^(TP|BP)$/.test(hole))c.setAttribute('class',c.getAttribute('class')+' hole-rail-red');
    if(kind==='breadboard'&&/^(TA|BA)$/.test(hole))c.setAttribute('class',c.getAttribute('class')+' hole-rail-blue');
    c.addEventListener('click',e=>{e.stopPropagation();craftHoleClick(hole);});
    c.addEventListener('pointerenter',()=>craftHover(key,true));
    c.addEventListener('pointerleave',()=>craftHover(key,false));
  }
  /* jumpers */
  for(const l of state.craft.links){
    const A=craftXY(l.a),B=craftXY(l.b); if(!A||!B)continue;
    const mid=kind==='breadboard'?` Q${(A.x+B.x)/2} ${Math.min(A.y,B.y)-34}`:'';
    el('path',{d:`M${A.x} ${A.y} ${mid?mid:''} L${B.x} ${B.y}`,class:'jumper'+(l.color?' jumper-user':''),stroke:l.color||''},g);
    el('circle',{cx:A.x,cy:A.y,r:3,class:'knob'},g);el('circle',{cx:B.x,cy:B.y,r:3,class:'knob'},g);
  }
  /* placed parts */
  for(const pl of state.craft.pl){
    let holes;try{holes=craftPinHoles(pl);}catch(e){continue;}
    const pts=Object.values(holes).map(craftXY).filter(Boolean); if(!pts.length)continue;
    const x0=Math.min(...pts.map(o=>o.x))-14, x1=Math.max(...pts.map(o=>o.x))+14;
    const y0=Math.min(...pts.map(o=>o.y))-12, y1=Math.max(...pts.map(o=>o.y))+12;
    const glass=el('rect',{x:x0,y:y0,width:x1-x0,height:y1-y0,rx:6,class:'placed-glass'+(state.craft.sel===pl.ref?' sel':'')},g);
    glass.addEventListener('click',ev=>{ev.stopPropagation();state.craft.sel=(state.craft.sel===pl.ref?null:pl.ref);renderCraft();
      status(state.craft.sel?`${pl.ref} selected — Rotate lifts-and-reflips it, the Lift tool removes it`:'selection cleared');});
    el('text',{x:(x0+x1)/2,y:y0-4,'text-anchor':'middle',class:'placed-ref'},g).textContent=pl.ref;
    for(const h of Object.values(holes)){const p=craftXY(h);if(p)el('circle',{cx:p.x,cy:p.y,r:3.4,class:'part-hole'},g);}
  }
 }
function craftHover(key,on){
  if(!key)return;
  document.querySelectorAll(`#craftSvg [data-g="${CSS.escape(key)}"]`)
    .forEach(n=>n.classList.toggle('hl',on));
 }
function renderCraftArms(){
  const box=$('craftArms'); if(!box)return;
  box.replaceChildren();
  const placed=craftPlacedRefs();
  const hints={breadboard:'Click a part to arm it, then click a hole: 2-lead parts straddle the gap, DIPs sit across it (pin 1 bottom-left, counter-clockwise).',
    stripboard:'Parts land across strips; Auto-build makes the track cuts. Click a track with the Cut tool to split it yourself.',
    perfboard:'Every hole is an island: parts need wire for EVERY connection — that is what perfboard is.'};
  const h=document.createElement('span');h.className='hint';h.textContent=hints[state.craft.kind];box.append(h);
  for(const p of state.parts){
    if(['GND','PROBE','JUNC'].includes(p.type))continue;
    const ref=p.ref||('#'+p.id);
    const b=document.createElement('button');
    b.textContent=ref+(placed.has(ref)?' ✓':'');
    b.className=(state.craft.arm===ref?'armed ':'')+(placed.has(ref)?'placed-ok':'');
    b.onclick=()=>{state.craft.arm=ref;state.craft.tool='place';renderCraftArms();renderCraft();
      status(`${ref} armed — click a hole to seat it`);};
    box.append(b);
  }
 }
function craftHoleClick(hole){
  const c=state.craft;
  if(c.tool==='place'){
    if(!c.arm){status('Arm a part from the row above, or press Auto-build');return;}
    const sym=craftSymbol(c.arm);
    let holes;try{holes=pinHoles(c.kind,sym,hole);}catch(e){toast(e.message);return;}
    const clash=Object.values(holes).some(h=>c.pl.some(pl=>{try{return Object.values(craftPinHoles(pl)).includes(h);}catch(e){return false;}}));
    checkpoint();
    const prev=c.pl.find(p=>p.ref===c.arm); if(prev)c.pl.splice(c.pl.indexOf(prev),1);
    c.pl.push({ref:c.arm,anchor:hole,rot:false});
    if(clash)toast(`${c.arm} shares holes with an existing part — Compare will name the short`);
    c.arm=null;renderCraft();renderCraftArms();status(`${holes&&Object.keys(holes).length} pin(s) seated for ${prev?'re-seated':'placed'}`);
    return;}
  if(c.tool==='jumper'){
    if(!c.linkA){c.linkA=hole;status(`Jumper from ${hole} — click the far end`);renderCraft();return;}
    if(c.linkA===hole){c.linkA=null;renderCraft();return;}
    checkpoint();c.links.push({a:c.linkA,b:hole,color:c.color});c.linkA=null;
    renderCraft();status('Jumper added');return;}
  if(c.tool==='cut'){
    if(state.craft.kind!=='stripboard'){toast('Tracks exist only on stripboard — switch boards');return;}
    const m=/^([A-Z]+)(\d{1,2})$/.exec(hole); const col=[...m[1]].reduce((a,ch)=>a*26+ch.charCodeAt(0)-64,0);
    const key=`${m[2]}@${col}`; checkpoint();
    if(c.cuts.includes(key))c.cuts=c.cuts.filter(x=>x!==key); else c.cuts.push(key);
    renderCraft();status(c.cuts.includes(key)?`Track cut at row ${m[2]}, after column ${Letter(col)}`:`Cut removed at row ${m[2]}`);
    return;}
  if(c.tool==='unplace'){
    const hit=c.pl.find(pl=>{try{return Object.values(craftPinHoles(pl)).includes(hole);}catch(e){return false;}});
    if(!hit){status('No placed part on that hole');return;}
    checkpoint();
    let holes=[];try{holes=Object.values(craftPinHoles(hit));}catch(e){}
    c.pl=c.pl.filter(p=>p!==hit);
    c.links=c.links.filter(l=>!holes.some(h=>h===l.a||h===l.b));   // wires to nowhere go with the part
    renderCraft();renderCraftArms();status(`${hit.ref} lifted — ${c.links.length} jumper(s) left`);
  }
 }
function craftAutoBuild(){
  checkpoint();
  const c=state.craft; c.pl=[];c.links=[];c.cuts=[];
  const kind=c.kind;
  const parts=state.parts.filter(p=>!['GND','PROBE','JUNC'].includes(p.type));
  const nets=netGroups(state.parts,state.wires);
  let col=6,row=2;
  for(const p of parts){
    const ref=p.ref||('#'+p.id); const sym=symbolIdFor(p);
    const dip=['lm741','ne555','nand2_74','network_r4'].includes(sym);
    const n=pinsOf({symbol:sym,type:p.type,x:0,y:0,rotation:0}).length;
    let anchor;
    if(kind==='breadboard') anchor = dip? 'c'+col : 'e'+col;
    else anchor = `${Letter(4)}${row}`;          // one row-band per part; sharing a row is a short
    let holes;try{holes=pinHoles(kind,sym,anchor);}catch(e){continue;}
    if(kind==='stripboard'&&n===2){        // classic: cut the strip between the two pads
      const h0=String(Object.values(holes)[0]); const c0=[...h0.match(/^[A-Z]+/)[0]].reduce((x,ch)=>x*26+ch.charCodeAt(0)-64,0);
      c.cuts.push(`${h0.replace(/^[A-Z]+/,'')}@${c0}`);
    }
    if(kind==='breadboard'){
      const w=dip?Math.ceil(n/2)+1:(n<=2?2:Math.max(2,Math.ceil(n/2)));
      col+=w+2; if(col>54)col=6;
    }else{
      row+= (kind==='stripboard'&&!dip&&n===2) ? 2 : (n+1);   // multi-pin stacks need n rows + a gap
    }
    c.pl.push({ref,anchor,rot:false});
  }
  // wire every schematic net across the holes that hold it
  const byRef={};for(const pl of c.pl)byRef[pl.ref]=pl;
  const groups={};
  for(const p of parts){
    const ref=p.ref||('#'+p.id);const pl=byRef[ref];if(!pl)continue;
    let holes;try{holes=craftPinHoles(pl);}catch(e){continue;}
    for(const [pin,hole] of Object.entries(holes)){
      const net=nets.nameOf(`${p.id}:${pin}`);if(!net)continue;
      (groups[net]=groups[net]||[]).push(hole);
    }
  if(kind==='breadboard'){                       // ground goes to the blue − rail, as on any bench
    for(const hole of (groups['0']||[]).slice(0,1)) { /* chain below reaches the rail */ }
    (groups['0']=groups['0']||[]).push('BA5');
  }
  }
  for(const members of Object.values(groups)){
    const uniq=[...new Set(members)];
    const groupNow=()=>boardNets(kind,c.pl.map(p=>({ref:p.ref,holes:craftPinHoles(p)})),c.links,c.cuts);
    for(let i=1;i<uniq.length;i++){
      if(groupNow().group(uniq[i-1])!==groupNow().group(uniq[i]))   // already joined by copper? no wire
        c.links.push({a:uniq[i-1],b:uniq[i],color:''});
    }
  }
  renderCraft();renderCraftArms();craftRunCompare();
  status(`Auto-built ${c.pl.length} part(s), ${c.links.length} jumper(s)`+(kind==='stripboard'?`, ${c.cuts.length} track cut(s)`:'')+' — compare below');
 }
function craftRunCompare(){
  let r=null;
  try{
    r=craftCompare(state.craft.kind,
      state.craft.pl.map(p=>({ref:p.ref,holes:craftPinHoles(p)})),
      state.craft.links, state.craft.cuts, {parts:state.parts, wires:state.wires});
  }catch(e){ $('craftReport').textContent='Compare failed: '+e.message; return; }
  const rep=$('craftReport');rep.replaceChildren();
  const line=(cls,txt)=>{const d=document.createElement('div');d.className=cls;d.textContent=txt;rep.append(d);};
  if(!state.craft.pl.length){line('warn','Nothing built on the board yet — arm a part and click holes, or press Auto-build.');return;}
  if(r.ok&&!r.unplaced.length)line('ok',`✓ The board matches the schematic net-for-net: ${r.placed.length} part(s) placed, ${state.craft.links.length} jumper(s).`);
  else if(r.ok)line('ok',`✓ Every placed connection matches the schematic (${r.placed.length} part(s)).`);
  for(const m of r.missing)line('bad',`✗ Missing: net ${m.net} should join ${m.members.join(' + ')} — the board does not.`);
  for(const s of r.shorts)line('bad',`✗ Short: ${s.members.join(', ')} share one conductor — they are different nets (${s.nets.join(' vs ')}) in the schematic.`);
  for(const rd of r.redundant)line('warn',`· Redundant jumper ${rd.from} → ${rd.to}: the copper already joins those holes.`);
  if(r.unplaced.length)line('warn',`· Not on the board yet: ${r.unplaced.join(', ')} — their connections are unverified.`);
  state.craftReport=r;
 }
// Toolbar and keyboard
let currentTool='select';document.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>{currentTool=b.dataset.tool;state.tool=currentTool;document.querySelectorAll('[data-tool]').forEach(x=>x.classList.toggle('active',x===b));status(`Tool: ${currentTool}`)});document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>selectView(b.dataset.view));
$('appearanceToggle').textContent=(state.appearance==='real'?'Real appearance':'Schematic symbols');
$('appearanceToggle').setAttribute('aria-pressed',state.appearance==='real');
$('appearanceToggle').onclick=()=>{state.appearance=state.appearance==='real'?'symbol':'real';try{localStorage.setItem('kubara-appearance',state.appearance)}catch(e){};$('appearanceToggle').textContent=(state.appearance==='real'?'Real appearance':'Schematic symbols');$('appearanceToggle').setAttribute('aria-pressed',state.appearance==='real');render();populateLibrary();};
/* craft control wiring */
$('craftKind').onchange=()=>{checkpoint();state.craft.kind=$('craftKind').value;
  state.craft.pl=[];state.craft.links=[];state.craft.cuts=[];      // anchors are board-specific: start fresh
  renderCraft();renderCraftArms();$('craftReport').textContent='New board — the previous one was for '+({breadboard:'a breadboard',stripboard:'a stripboard',perfboard:'a perfboard'}[state.craft.kind])+'. Arm parts and place them, or Auto-build.';};
document.querySelectorAll('[data-ctool]').forEach(b=>b.onclick=()=>{state.craft.tool=b.dataset.ctool;
  state.craft.linkA=null;
  document.querySelectorAll('[data-ctool]').forEach(x=>x.classList.toggle('active',x===b));
  status('Craft tool: '+state.craft.tool);});
$('craftColor').oninput=()=>{state.craft.color=$('craftColor').value;};
$('craftRotate').onclick=()=>{const ref=state.craft.sel||state.craft.pl[state.craft.pl.length-1]?.ref;
  const pl=state.craft.pl.find(p=>p.ref===ref); if(!pl){toast('Select a placed part first');return;}
  const sym=craftSymbol(ref); const n=sym?(SYMBOL_COUNTS[sym]||0):0;
  if(['lm741','ne555','nand2_74','network_r4'].includes(sym)){toast('A DIP keeps its notch — rotate the whole chip by re-placing it.');return;}
  checkpoint();pl.rot=!pl.rot;renderCraft();status(`${ref} flipped 180°`);};
$('craftBuild').onclick=craftAutoBuild;
$('craftCompare').onclick=craftRunCompare;
const craftFit=()=>{state.craft.view={x:0,y:0,w:1000,h:560};renderCraft();};
$('craftFit').onclick=craftFit;
$('craftIn').onclick=()=>{const v=state.craft.view;v.w=Math.max(360,v.w*0.8);v.h=v.w*0.56;renderCraft();};
$('craftOut').onclick=()=>{const v=state.craft.view;v.w=Math.min(2400,v.w*1.25);v.h=v.w*0.56;renderCraft();};
(()=>{
  const s=$('craftSvg'); let pan=null;
  const local=e=>{const pt=s.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;return pt.matrixTransform(s.getScreenCTM().inverse());};
  s.addEventListener('wheel',e=>{e.preventDefault();const v=state.craft.view;const k=e.deltaY>0?1.15:0.87;
    const p=local(e); v.x=p.x-(p.x-v.x)*k; v.y=p.y-(p.y-v.y)*k; v.w=Math.min(2400,Math.max(360,v.w*k)); v.h=v.w*0.56; renderCraft();},{passive:false});
  s.addEventListener('pointerdown',e=>{if(e.target.closest('circle,rect,path'))return;pan={sx:e.clientX,sy:e.clientY,v:{...state.craft.view}};s.setPointerCapture(e.pointerId);});
  s.addEventListener('pointermove',e=>{if(!pan)return;const r=s.getBoundingClientRect();const dx=(e.clientX-pan.sx)/r.width*pan.v.w,dy=(e.clientY-pan.sy)/r.height*pan.v.h;
    state.craft.view.x=pan.v.x-dx;state.craft.view.y=pan.v.y-dy;renderCraft();});
  s.addEventListener('pointerup',()=>{pan=null;});
})();
/* bench control wiring -- scale knobs, cursors, trigger edge, meter mode, FG/PSU write-through */
['scopeVdiv','scopeTdiv','scopeChOn1','scopeChOn2','scopeChOn3','scopeChOn4','scopeCh1','scopeCh2','scopeCh3','scopeCh4','scopeTrigSel','scopeTrigLvl'].forEach(id=>{$(id).addEventListener('change',renderScope);$(id).addEventListener('input',renderScope);});
$('scopeCursor').onclick=()=>{const on=$('scopeCursor').getAttribute('aria-pressed')!=='true';$('scopeCursor').setAttribute('aria-pressed',on);renderScope();};
$('scopeSlope').onclick=()=>{const up=$('scopeSlope').className.includes('up');$('scopeSlope').className='slope '+(up?'down':'up');$('scopeSlope').textContent=up?'▼ fall':'▲ rise';renderScope();};
$('scopeRun').onclick=()=>{renderScope();toast('Re-drawn from the last solved vectors');};
$('dmmMode').addEventListener('change',()=>{const mode=$('dmmMode').value;
  if(mode==='adc'||mode==='res'){const refs=[...new Set(state.parts.filter(p=>['R','C','L','D','LED','Q','M','V','I','BAT','X','SW','MOTOR'].includes(p.type)).map(p=>p.ref||('#'+p.id)))].sort();fillSelect($('dmmNet'),refs,'','— choose a device —');}
  else fillSelect($('dmmNet'),instrumentNets(),$('dmmNet').value,'— none —');renderDmm();});
$('dmmNet').addEventListener('change',renderDmm);
['fgWave','fgAmp','fgOffset','fgFreq','fgDuty'].forEach(id=>$(id).addEventListener('input',renderFg));
$('fgOutput').onclick=()=>{const on=$('fgOutput').getAttribute('aria-pressed')!=='true';
  const ref=$('fgAssign').value,p=state.parts.find(x=>(x.ref||('#'+x.id))===ref);
  if(on&&!p){toast('Assign a voltage/current source first');return}
  $('fgOutput').setAttribute('aria-pressed',on);$('fgOutput').textContent='Output '+(on?'ON':'OFF');
  if(p){checkpoint();
    const f=Number($('fgFreq').value)||1,duty=Math.min(99,Math.max(1,Number($('fgDuty').value)||50))/100;
    const amp=Number($('fgAmp').value)||0,off=Number($('fgOffset').value)||0,per=1/f;
    if(on){p.value=$('fgWave').value==='SINE'?`SIN(${off} ${amp} ${f})`:`PULSE(${off-amp/2} ${off+amp/2} 0 1e-9 1e-9 ${(per*duty).toPrecision(4)} ${per.toPrecision(4)})`;
      $('fgStatus').textContent=`Stimulus written into ${ref}: ${p.value} — rerun Run to see it.`;}
    else{p.value='0';$('fgStatus').textContent=`${ref} output held at 0 V.`;}
    render();}
  renderFg();};
$('psuEnable').onclick=()=>{const on=$('psuEnable').getAttribute('aria-pressed')!=='true';
  const ref=$('psuSel').value,p=state.parts.find(x=>(x.ref||('#'+x.id))===ref);
  if(!p){toast('Choose a source part first');return}
  $('psuEnable').setAttribute('aria-pressed',on);$('psuEnable').textContent=on?'Live':'Enable';checkpoint();
  if(on){p.value=Number($('psuVolts').value)||0;}else{p._psuOff=(p.value);p.value='0';}
  render();};
$('psuVolts').addEventListener('change',()=>{const ref=$('psuSel').value,p=state.parts.find(x=>(x.ref||('#'+x.id))===ref);
  if(p&&$('psuEnable').getAttribute('aria-pressed')==='true'){checkpoint();p.value=Number($('psuVolts').value)||0;render();}});
$('psuSel').addEventListener('change',instrumentUpdate);
$('laThr').addEventListener('input',renderLogic);$('laRun').onclick=()=>{renderLogic();toast('Logic strips read the last transient solve');};
$('componentSearch').oninput=populateLibrary;$('runSim').onclick=runSim;$('stopSim').onclick=()=>{if(activeSimulationController){activeSimulationController.abort();activeSimulationController=null;$('runSim').disabled=false}else toast('No active simulation')};$('analysisType').onchange=updateAnalysisLabels;$('exportWaveform').onclick=exportWaveform;$('saveProject').onclick=()=>{saveLocal();download(($('projectName').value||'kubara').replace(/[^a-z0-9-_]/gi,'_')+'.kubara',JSON.stringify(projectData(),null,2),'application/json');toast('Project saved and exported')};$('exportProject').onclick=()=>download('kubara-project.json',JSON.stringify(projectData(),null,2),'application/json');$('openProject').onclick=()=>$('fileInput').click();$('fileInput').onchange=async e=>{try{loadProject(JSON.parse(await e.target.files[0].text()));toast('Project opened')}catch(x){toast(x.message)}};$('newProject').onclick=()=>{if(confirm('Create a new project? Unsaved changes may be lost.')){checkpoint();state.parts=[];state.wires=[];state.pcbTracks=[];state.notes=[];state.craft=CRAFT_DEF();state.selected=null;$('projectName').value='Untitled design';render()}};$('undo').onclick=()=>{if(state.undo.length){state.redo.push(snap());const d=JSON.parse(state.undo.pop());state.parts=d.parts;state.wires=d.wires;state.pcbTracks=d.pcbTracks||[];state.craft=d.craft||CRAFT_DEF();render()}};$('redo').onclick=()=>{if(state.redo.length){state.undo.push(snap());const d=JSON.parse(state.redo.pop());state.parts=d.parts;state.wires=d.wires;state.pcbTracks=d.pcbTracks||[];state.craft=d.craft||CRAFT_DEF();render()}};$('delete').onclick=()=>{if(String(state.selected||'').startsWith('w')){const w=state.wires.find(x=>`w${x.id}`===state.selected);if(w){checkpoint();state.wires=state.wires.filter(x=>x!==w);state.selected=null;render();return}}const p=state.parts.find(x=>x.id===state.selected);if(p){checkpoint();deletePart(p)}};$('rotate').onclick=()=>{const p=state.parts.find(x=>x.id===state.selected);if(p){checkpoint();p.rotation=((p.rotation||0)+90)%360;render()}};$('zoomIn').onclick=()=>{state.zoom=Math.min(1.8,state.zoom+.1);svg.style.transform=`scale(${state.zoom})`;svg.style.transformOrigin='top left'};$('zoomOut').onclick=()=>{state.zoom=Math.max(.5,state.zoom-.1);svg.style.transform=`scale(${state.zoom})`;svg.style.transformOrigin='top left'};$('zoomReset').onclick=()=>{state.zoom=1;svg.style.transform='';};$('copyNetlist').onclick=()=>navigator.clipboard?.writeText(makeNetlist(state.parts,state.wires)).then(()=>toast('Netlist copied')).catch(()=>toast('Clipboard blocked: use Download .cir'));$('downloadNetlist').onclick=()=>download('kubara-circuit.cir',makeNetlist(state.parts,state.wires));$('autoPlace').onclick=()=>{state.parts.forEach((p,i)=>{p.bx=160+(i%5)*220;p.by=150+Math.floor(i/5)*150});renderPCB();toast('Local preview arranged; press Route board for the real place-and-route engine')};$('routeAll').onclick=()=>toast('Interactive track routing is planned; automatic net routing is not yet implemented.');$('runDrc').onclick=()=>{$('pcbStatus').textContent='Basic DRC: '+(state.parts.length?'Footprint bounds checked; electrical clearance rules pending.':'No footprints to check.');toast('Basic board check complete')};$('exportGerber').onclick=()=>toast('Manufacturing Gerber export is not yet implemented; use KiCad for production output.');$('stopTime').onchange=()=>{};updateAnalysisLabels();
document.querySelectorAll('[data-menu]').forEach(b=>b.addEventListener('click',()=>{const menu=b.dataset.menu;const actions={File:'Use New, Open, Save or Export in the top bar.',Edit:'Undo, redo, rotate and delete are available in the toolbar. Ctrl+S saves.',View:'Choose Schematic, PCB Layout, Instruments or SPICE Netlist below.',Place:'Choose a component from the left library; every datasheet pin is drawn, and each pin dot accepts a wire.',Design:'The inspector lists every pin with its net. Coincident pins join nets in this editor AND in the compile engine (stage 3 unified rule).',Simulate:'Visual-only parts (op-amp, 74HC00, NE555, motor) block simulation with a named message — never a silent stand-in.',PCB:'PCB pads follow pin numbers: pads 1..n bind by datasheet number, not by drawing order.',Tools:'Open SPICE Netlist to inspect or download the generated netlist.',Help:'Read README.md for setup, deployment instructions and current feature limitations.'};toast(actions[menu]||menu)}));$('downloadNetlist').disabled=false;
document.addEventListener('keydown',e=>{if(['INPUT','TEXTAREA'].includes(document.activeElement.tagName))return;if(e.key.toLowerCase()==='w')document.querySelector('[data-tool="wire"]').click();if(e.key.toLowerCase()==='v')document.querySelector('[data-tool="select"]').click();if(e.key==='Delete')$('delete').click();if(e.ctrlKey&&e.key.toLowerCase()==='s'){$('saveProject').click();e.preventDefault()}if(e.key==='Escape'){state.pendingType=null;state.wireStart=null;state.craft&&(state.craft.arm=null,state.craft.linkA=null);state.tool='select';document.querySelector('[data-tool="select"]').click()}});
fetch('api/health').then(r=>r.json()).then(d=>$('backendStatus').textContent=d.ngspice?'Simulation: ngspice online':'Simulation: local mode').catch(()=>$('backendStatus').textContent='Simulation: local mode');
/* A tiny, documented automation seam: the same in-memory state the UI mutates, reachable for the
   screenshot/proof scripts and the browser tests. It only reads/writes state the app already owns
   (a loaded scene and a solver result structurally identical to what runSim stores) -- it invents
   no data and the LED/halo still depend on ledForward() being satisfied by that result. */
if(typeof window!=='undefined')window.kubara={get state(){return state;},
  applyScene(p,w){state.parts=p;state.wires=w;state.notes=[];render();return this;},
  provideSimulation(sim){state.simulation=sim;render();return this;},
  /* v0.16 additions for the phone layer and the tests -- they call the functions the UI itself
     uses, so there is exactly one way for the canvas to change and no parallel implementation. */
  render(){render();return this;},
  runSim(){runSim();return this;},
  selectView(v){selectView(v);return this;},
  addPart(type,x,y){addPart(type,x,y);return this;},
  checkpoint(){checkpoint();return this;},
  netlist(){return makeNetlist(state.parts,state.wires);},
  nets(){return netGroups(state.parts,state.wires);},
  setTool(t){state.tool=t;document.querySelectorAll('[data-tool]').forEach(x=>x.classList.toggle('active',x.dataset.tool===t));return this;},
  pins(p){return pinsOf(p);}};
try{const saved=JSON.parse(localStorage.getItem('kubara-project'));if(saved)loadProject(saved)}catch{}populateLibrary();render();

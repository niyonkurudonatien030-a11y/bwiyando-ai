/* Kubara Lab Engineering Toolboxes — LEGACY API SURFACE (preserved from 1.0-1.4)
 * ------------------------------------------------------------------
 * These routines are kept unchanged so that every historical example, test and
 * script continues to run (see docs/COMPATIBILITY.md). New code should use the
 * integrated engines:
 *    circuits  -> js/circuit/*  (netlist + MNA + semiconductor stamps)
 *    numerics  -> js/num/*      (dense/sparse linear algebra, ODE, optimisation)
 *    signals   -> js/signal/*   (modems, spectrum, codecs, RF, link budget)
 *    control   -> js/control/*  (transfer functions, state space, PID)
 *    digital   -> js/digital/*  (gates, sequential, FSM, CPU, event simulation)
 *    physics   -> js/physics/*  (mechanical, thermal, multiphysics)
 *    phone     -> js/phone/*    (subsystem models for a smartphone design study)
 * All calculations remain local: no network, no proprietary engine.
 */
(function () {
  'use strict';
  const real = v => { const m = M(v); if (m.i && m.i.some(x => Math.abs(x) > 1e-12)) err('This operation requires real-valued inputs.'); return m.d.slice(); };
  const vector = v => { const m = M(v); if (m.r !== 1 && m.c !== 1) err('A vector is required.'); return m.d.slice(); };
  const square = (A, b) => {
    const n = b.length; if (A.length !== n*n) err('Matrix and right-hand side dimensions do not agree.');
    const a = Array.from({length:n}, (_,r) => Array.from({length:n+1}, (_,c) => c===n ? b[r] : A[r+c*n]));
    for (let k=0;k<n;k++) { let p=k; for(let r=k+1;r<n;r++) if(Math.abs(a[r][k])>Math.abs(a[p][k])) p=r;
      if(Math.abs(a[p][k])<1e-14) err('The system matrix is singular or ill-conditioned.'); [a[k],a[p]]=[a[p],a[k]];
      const d=a[k][k]; for(let c=k;c<=n;c++) a[k][c]/=d;
      for(let r=0;r<n;r++) if(r!==k){ const f=a[r][k]; for(let c=k;c<=n;c++) a[r][c]-=f*a[k][c]; }
    }
    return a.map(r=>r[n]);
  };
  const rk4 = (f,t0,t1,y0,steps) => { const h=(t1-t0)/steps, out=[]; let t=t0,y=y0.slice(); out.push([t,y.slice()]);
    for(let k=0;k<steps;k++){const add=(a,b,s)=>a.map((v,j)=>v+s*b[j]), k1=f(t,y), k2=f(t+h/2,add(y,k1,h/2)), k3=f(t+h/2,add(y,k2,h/2)), k4=f(t+h,add(y,k3,h)); y=y.map((v,j)=>v+h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6); t=t0+(k+1)*h; if(y.some(v=>!Number.isFinite(v))) err('Integration became non-finite; check the model and step size.'); out.push([t,y.slice()]); }
    return out;
  };
  def({
    kubara_dcsolve: a => { need(a,2,'kubara_dcsolve'); const A=M(a[0]), b=vector(a[1]); if(A.r!==A.c || A.r!==b.length) err('G must be square and match the current vector.'); return simp(col(square(A.d,b))); },
    kubara_spice_dc: a => {
      need(a,2,'kubara_spice_dc');
      const nn=Math.floor(N(a[0])), Cmp=M(a[1]);
      const maxIter=a[2]===undefined?100:Math.floor(N(a[2]));
      const tol=a[3]===undefined?1e-9:N(a[3]);
      if(!(nn>=1&&nn<=500&&Cmp.c===5&&Cmp.r>=1&&Cmp.r<=2000&&maxIter>=2&&maxIter<=500&&tol>0&&Number.isFinite(tol))) err('Use 1..500 nodes, a non-empty N-by-5 component matrix, 2..500 iterations and a positive tolerance.');
      const parts=Array.from({length:Cmp.r},(_,r)=>Array.from({length:5},(_,c)=>Cmp.d[r+c*Cmp.r]));
      let nv=0;
      for(let k=0;k<parts.length;k++){
        const [type,n1,n2,value,extra]=parts[k];
        if(![1,2,3,4].includes(type)||!Number.isInteger(n1)||!Number.isInteger(n2)||n1<0||n1>nn||n2<0||n2>nn||n1===n2||![value,extra].every(Number.isFinite)) err('Each component row must be [type,n1,n2,value,extra] with valid nodes; types are 1=R, 2=I, 3=V, 4=diode.');
        if(type===1&&value<=0) err('Resistances must be positive.');
        if(type===4&&(!(value>0)||!(extra>0))) err('Diode rows require Is > 0 and nVt > 0.');
        if(type===3) nv++;
      }
      const Ntot=nn+nv, vsrc=[]; parts.forEach((p,k)=>{if(p[0]===3)vsrc.push([k,nn+vsrc.length]);});
      const sourceIndex=new Map(vsrc);
      let x=new Array(Ntot).fill(0), iterations=0, delta=Infinity;
      const stamp=(A,i,j,val)=>{if(i>=0&&j>=0)A[i+j*Ntot]+=val;};
      const node=(n)=>n===0?-1:n-1;
      for(iterations=1;iterations<=maxIter;iterations++){
        const A=new Array(Ntot*Ntot).fill(0), b=new Array(Ntot).fill(0);
        for(let k=0;k<nn;k++) A[k*Ntot+k]+=1e-12;
        for(let k=0;k<parts.length;k++){
          const [type,n1,n2,val,extra]=parts[k], p=node(n1), q=node(n2), vp=p<0?0:x[p], vq=q<0?0:x[q], vd=vp-vq;
          if(type===1){const g=1/val;stamp(A,p,p,g);stamp(A,q,q,g);stamp(A,p,q,-g);stamp(A,q,p,-g);}
          else if(type===2){if(p>=0)b[p]-=val;if(q>=0)b[q]+=val;}
          else if(type===3){const z=sourceIndex.get(k);stamp(A,p,z,1);stamp(A,q,z,-1);stamp(A,z,p,1);stamp(A,z,q,-1);b[z]=val;}
          else {const e=Math.max(-40,Math.min(40,vd/extra)), ex=Math.exp(e), id=val*(ex-1), g=val*ex/extra, ieq=id-g*vd;stamp(A,p,p,g);stamp(A,q,q,g);stamp(A,p,q,-g);stamp(A,q,p,-g);if(p>=0)b[p]-=ieq;if(q>=0)b[q]+=ieq;}
        }
        const next=square(A,b); let step=1;
        for(let k=0;k<nn;k++){const change=Math.abs(next[k]-x[k]);if(change>0.5)step=Math.min(step,0.5/change);}
        delta=Math.max(...next.map((z,k)=>Math.abs(step*(z-x[k]))));
        x=x.map((z,k)=>z+step*(next[k]-z));
        if(delta<=tol) break;
      }
      if(iterations>maxIter) err('Newton-Raphson did not converge. Check circuit topology, source polarity and model parameters, or increase maxIter.');
      const volt=[0,...x.slice(0,nn)], currents=[];
      for(const [type,n1,n2,val,extra] of parts){const vd=volt[n1]-volt[n2]; if(type===1)currents.push(vd/val); else if(type===2)currents.push(val); else if(type===4)currents.push(val*(Math.exp(Math.max(-40,Math.min(40,vd/extra)))-1)); else {const idx=sourceIndex.get(currents.length);currents.push(x[idx]);}}
      return struct({V:col(volt),I:col(currents),iterations:iterations,residual:delta,converged:true,component_types:col(parts.map(p=>p[0]))});
    },
    kubara_spice_tran: a => {
      need(a,4,'kubara_spice_tran');
      const nn=Math.floor(N(a[0])), Cmp=M(a[1]), end=N(a[2]), steps=Math.floor(N(a[3]));
      const maxIter=a[4]===undefined?60:Math.floor(N(a[4])), tol=a[5]===undefined?1e-8:N(a[5]);
      if(!(nn>=1&&nn<=100&&Cmp.c===5&&Cmp.r>=1&&Cmp.r<=1000&&end>0&&steps>=2&&steps<=50000&&maxIter>=2&&maxIter<=200&&tol>0&&Number.isFinite(tol))) err('Use 1..100 nodes, 1..1000 component rows, positive end time, 2..50000 steps, 2..200 iterations and positive tolerance.');
      const parts=Array.from({length:Cmp.r},(_,r)=>Array.from({length:5},(_,c)=>Cmp.d[r+c*Cmp.r]));
      let nv=0;
      for(const [type,n1,n2,value,extra] of parts){
        if(![1,2,3,4,5,6].includes(type)||!Number.isInteger(n1)||!Number.isInteger(n2)||n1<0||n1>nn||n2<0||n2>nn||n1===n2||![value,extra].every(Number.isFinite)) err('Rows are [type,n1,n2,value,extra]: 1=R, 2=I, 3=V, 4=diode, 5=C, 6=L. Node 0 is ground.');
        if(type===1&&value<=0) err('Resistances must be positive.');
        if(type===4&&(!(value>0)||!(extra>0))) err('Diode rows require Is > 0 and nVt > 0.');
        if(type===5&&value<=0) err('Capacitances must be positive; extra is initial capacitor voltage.');
        if(type===6&&value<=0) err('Inductances must be positive; extra is initial inductor current.');
        if(type===3) nv++;
      }
      const Ntot=nn+nv, h=end/steps, vsrc=[];
      parts.forEach((p,k)=>{if(p[0]===3)vsrc.push([k,nn+vsrc.length]);});
      const sourceIndex=new Map(vsrc), node=n=>n===0?-1:n-1;
      const stamp=(A,i,j,val)=>{if(i>=0&&j>=0)A[i+j*Ntot]+=val;};
      const vcap=new Map(), il=new Map();
      parts.forEach((p,k)=>{if(p[0]===5)vcap.set(k,p[4]);if(p[0]===6)il.set(k,p[4]);});
      let x=new Array(Ntot).fill(0), iterationsTotal=0, maxResidual=0;
      const times=[], voltageRows=[], currentRows=[];
      const record=(t,sol)=>{
        const volts=[0,...sol.slice(0,nn)], currents=[];
        for(let k=0;k<parts.length;k++){
          const [type,n1,n2,val,extra]=parts[k], vd=volts[n1]-volts[n2];
          if(type===1) currents.push(vd/val);
          else if(type===2) currents.push(val);
          else if(type===3) currents.push(sol[sourceIndex.get(k)]);
          else if(type===4) currents.push(val*(Math.exp(Math.max(-40,Math.min(40,vd/extra)))-1));
          else if(type===5) currents.push(val/h*(vd-vcap.get(k)));
          else currents.push(il.get(k)+h/val*vd);
        }
        times.push(t); voltageRows.push(volts); currentRows.push(currents);
      };
      record(0,x);
      for(let step=1;step<=steps;step++){
        const prevX=x.slice(); let converged=false, delta=Infinity, iter=0;
        for(iter=1;iter<=maxIter;iter++){
          const A=new Array(Ntot*Ntot).fill(0), b=new Array(Ntot).fill(0);
          for(let k=0;k<nn;k++)A[k*Ntot+k]+=1e-12;
          for(let k=0;k<parts.length;k++){
            const [type,n1,n2,val,extra]=parts[k], p=node(n1), q=node(n2), vp=p<0?0:x[p], vq=q<0?0:x[q], vd=vp-vq;
            if(type===1){const g=1/val;stamp(A,p,p,g);stamp(A,q,q,g);stamp(A,p,q,-g);stamp(A,q,p,-g);}
            else if(type===2){if(p>=0)b[p]-=val;if(q>=0)b[q]+=val;}
            else if(type===3){const z=sourceIndex.get(k);stamp(A,p,z,1);stamp(A,q,z,-1);stamp(A,z,p,1);stamp(A,z,q,-1);b[z]=val;}
            else if(type===4){const e=Math.max(-40,Math.min(40,vd/extra)), ex=Math.exp(e), id=val*(ex-1), g=val*ex/extra, ieq=id-g*vd;stamp(A,p,p,g);stamp(A,q,q,g);stamp(A,p,q,-g);stamp(A,q,p,-g);if(p>=0)b[p]-=ieq;if(q>=0)b[q]+=ieq;}
            else if(type===5){const g=val/h, ih=-g*vcap.get(k);stamp(A,p,p,g);stamp(A,q,q,g);stamp(A,p,q,-g);stamp(A,q,p,-g);if(p>=0)b[p]-=ih;if(q>=0)b[q]+=ih;}
            else {const g=h/val, ih=il.get(k);stamp(A,p,p,g);stamp(A,q,q,g);stamp(A,p,q,-g);stamp(A,q,p,-g);if(p>=0)b[p]-=ih;if(q>=0)b[q]+=ih;}
          }
          const next=square(A,b); let damping=1;
          for(let k=0;k<nn;k++){const change=Math.abs(next[k]-x[k]);if(change>1)damping=Math.min(damping,1/change);}
          delta=Math.max(...next.map((z,k)=>Math.abs(damping*(z-x[k]))));
          x=x.map((z,k)=>z+damping*(next[k]-z));
          if(delta<=tol){converged=true;break;}
        }
        iterationsTotal+=iter; maxResidual=Math.max(maxResidual,delta);
        if(!converged)err(`Transient Newton iteration failed at t=${(step*h).toPrecision(6)} s. Reduce the time step, check initial conditions or inspect circuit topology.`);
        const volts=[0,...x.slice(0,nn)];
        record(step*h,x);
        for(let k=0;k<parts.length;k++){const [type,n1,n2,val]=parts[k],vd=volts[n1]-volts[n2];if(type===5)vcap.set(k,vd);else if(type===6)il.set(k,il.get(k)+h/val*vd);}
      }
      const rowsToMatrix=(rows,cols)=>{const data=[];for(let c=0;c<cols;c++)for(let r=0;r<rows.length;r++)data.push(rows[r][c]);return mat(rows.length,cols,data);};
      return struct({time:col(times),node_voltage:rowsToMatrix(voltageRows,nn+1),branch_current:rowsToMatrix(currentRows,parts.length),steps:steps,time_step:h,method:'backward Euler',converged:true,average_newton_iterations:iterationsTotal/steps,max_residual:maxResidual});
    },
    kubara_spice_ac: a => {
      need(a,3,'kubara_spice_ac');
      const nn=Math.floor(N(a[0])), Cmp=M(a[1]), fs=vector(a[2]).map(Number);
      if(!(nn>=1&&nn<=100&&Cmp.c===5&&Cmp.r>=1&&Cmp.r<=1000&&fs.length>=1&&fs.length<=2000&&fs.every(f=>Number.isFinite(f)&&f>0))) err('Use 1..100 nodes, 1..1000 component rows and 1..2000 positive frequencies in Hz.');
      const parts=Array.from({length:Cmp.r},(_,r)=>Array.from({length:5},(_,c)=>Cmp.d[r+c*Cmp.r]));
      let nv=0;
      for(const [type,n1,n2,value,phase] of parts){
        if(![1,2,3,5,6].includes(type)||!Number.isInteger(n1)||!Number.isInteger(n2)||n1<0||n1>nn||n2<0||n2>nn||n1===n2||![value,phase].every(Number.isFinite)) err('AC rows are [type,n1,n2,value,phaseDeg]: 1=R, 2=AC current source, 3=AC voltage source, 5=C, 6=L.');
        if(type===1&&value<=0)err('Resistance must be positive.');
        if((type===5||type===6)&&value<=0)err('Capacitance and inductance must be positive.');
        if(type===3)nv++;
      }
      const Ntot=nn+nv, node=n=>n===0?-1:n-1, src=[]; parts.forEach((p,k)=>{if(p[0]===3)src.push([k,nn+src.length]);});
      const srcIdx=new Map(src), voltageRows=[], currentRows=[];
      const solveComplex=(Ar,Ai,br,bi)=>{
        const m=br.length, a=Array.from({length:m},(_,r)=>Array.from({length:m+1},(_,c)=>c===m?[br[r],bi[r]]:[Ar[r+c*m],Ai[r+c*m]]));
        for(let k=0;k<m;k++){
          let pivot=k,best=0; for(let r=k;r<m;r++){const z=a[r][k], mag=z[0]*z[0]+z[1]*z[1];if(mag>best){best=mag;pivot=r;}}
          if(best<1e-28)err('AC matrix is singular at '+fs[0]+' Hz; check grounding and circuit topology.');
          [a[k],a[pivot]]=[a[pivot],a[k]]; const d=a[k][k], den=d[0]*d[0]+d[1]*d[1];
          for(let c=k;c<=m;c++){const z=a[k][c];a[k][c]=[(z[0]*d[0]+z[1]*d[1])/den,(z[1]*d[0]-z[0]*d[1])/den];}
          for(let r=0;r<m;r++)if(r!==k){const f=a[r][k];for(let c=k;c<=m;c++){const z=a[r][c],v=a[k][c];a[r][c]=[z[0]-(f[0]*v[0]-f[1]*v[1]),z[1]-(f[0]*v[1]+f[1]*v[0])];}}
        }
        return [a.map(r=>r[m][0]),a.map(r=>r[m][1])];
      };
      for(const f of fs){
        const Ar=new Array(Ntot*Ntot).fill(0),Ai=new Array(Ntot*Ntot).fill(0),br=new Array(Ntot).fill(0),bi=new Array(Ntot).fill(0),w=2*Math.PI*f;
        const stamp=(i,j,re,im)=>{if(i>=0&&j>=0){Ar[i+j*Ntot]+=re;Ai[i+j*Ntot]+=im;}};
        for(let k=0;k<nn;k++)Ar[k+k*Ntot]+=1e-12;
        for(let k=0;k<parts.length;k++){
          const [type,n1,n2,val,phase]=parts[k],u=node(n1),v=node(n2),ph=phase*Math.PI/180, sr=val*Math.cos(ph),si=val*Math.sin(ph);
          if(type===1||type===5||type===6){let gr=0,gi=0;if(type===1)gr=1/val;else if(type===5)gi=w*val;else {const den=w*val;gi=-1/den;} stamp(u,u,gr,gi);stamp(v,v,gr,gi);stamp(u,v,-gr,-gi);stamp(v,u,-gr,-gi);}
          else if(type===2){if(u>=0){br[u]-=sr;bi[u]-=si;}if(v>=0){br[v]+=sr;bi[v]+=si;}}
          else {const z=srcIdx.get(k);stamp(u,z,1,0);stamp(v,z,-1,0);stamp(z,u,1,0);stamp(z,v,-1,0);br[z]=sr;bi[z]=si;}
        }
        const [xr,xi]=solveComplex(Ar,Ai,br,bi), voltsR=[0,...xr.slice(0,nn)],voltsI=[0,...xi.slice(0,nn)],currR=[],currI=[];
        for(let k=0;k<parts.length;k++){const [type,n1,n2,val,phase]=parts[k],vr=voltsR[n1]-voltsR[n2],vi=voltsI[n1]-voltsI[n2],ph=phase*Math.PI/180;if(type===1){currR.push(vr/val);currI.push(vi/val);}else if(type===5){currR.push(-w*val*vi);currI.push(w*val*vr);}else if(type===6){const den=w*val;currR.push(vi/den);currI.push(-vr/den);}else if(type===2){currR.push(val*Math.cos(ph));currI.push(val*Math.sin(ph));}else {const z=srcIdx.get(k);currR.push(xr[z]);currI.push(xi[z]);}}
        voltageRows.push([voltsR,voltsI]);currentRows.push([currR,currI]);
      }
      const matrix=(rows,cols)=>{const re=[],im=[];for(let c=0;c<cols;c++)for(let r=0;r<rows.length;r++){re.push(rows[r][0][c]);im.push(rows[r][1][c]);}return mat(rows.length,cols,re,im);};
      return struct({frequency:col(fs),node_voltage:matrix(voltageRows,nn+1),branch_current:matrix(currentRows,parts.length),method:'complex-frequency MNA',model:'linear RLC small-signal; independent AC sources',converged:true});
    },
    kubara_bjt_bias: a => {
      need(a,9,'kubara_bjt_bias');
      const Vcc=N(a[0]), R1=N(a[1]), R2=N(a[2]), Rc=N(a[3]), Re=N(a[4]), beta=N(a[5]), Vbe=N(a[6]), Va=N(a[7]), Vt=N(a[8]);
      if(!(Vcc>0&&R1>0&&R2>0&&Rc>0&&Re>=0&&beta>0&&Vbe>0&&((Va>0)||Va===Infinity)&&Vt>0)) err('Use Vcc,R1,R2,Rc > 0, Re >= 0, beta > 0, Vbe > 0, optional Early voltage Va > 0 and thermal voltage Vt > 0.');
      const vth=Vcc*R2/(R1+R2), rth=R1*R2/(R1+R2), ib=Math.max(0,(vth-Vbe)/(rth+(beta+1)*Re)), ic=beta*ib, ie=(beta+1)*ib, vb=vth-ib*rth, ve=ie*Re, vc=Vcc-ic*Rc, vce=vc-ve;
      const region=ib<=0?'cutoff':vce<=0.2?'saturation':'forward-active', gm=ic/Vt, rpi=gm>0?beta/gm:Infinity, ro=ic>0&&Va!==Infinity?Va/ic:Infinity, parallel=(x,y)=>Number.isFinite(x)&&Number.isFinite(y)?x*y/(x+y):Math.min(x,y), av=-gm*parallel(Rc,ro)/(1+gm*(1+1/beta)*Re);
      return struct({Vth:vth,Rth:rth,Ib:ib,Ic:ic,Ie:ie,Vb:vb,Ve:ve,Vc:vc,Vce:vce,Vbe_actual:vb-ve,Vcb:vc-vb,region:region,region_code:region==='cutoff'?0:(region==='forward-active'?1:2),gm:gm,r_pi:rpi,r_o:ro,Av_common_emitter:av,thermal_voltage:Vt,model:'NPN fixed-divider bias; constant VBE; forward-active small-signal approximation',warning:region==='saturation'?'Calculated forward-active current predicts VCE <= 0.2 V; active-region equations are no longer physically valid.':(region==='cutoff'?'Base network does not forward-bias the base-emitter junction.':'Idealised bias estimate; no temperature-dependent or charge-storage model.')});
    },
    kubara_mosfet_bias: a => {
      need(a,8,'kubara_mosfet_bias');
      const Vdd=N(a[0]), Rg1=N(a[1]), Rg2=N(a[2]), Rd=N(a[3]), Rs=N(a[4]), Kp=N(a[5]), Vth=N(a[6]), lambda=N(a[7]);
      if(!(Vdd>0&&Rg1>0&&Rg2>0&&Rd>0&&Rs>=0&&Kp>0&&Vth>=0&&lambda>=0)) err('Use VDD,Rg1,Rg2,Rd,Kp > 0; Rs,Vth,lambda >= 0. Kp is in A/V^2.');
      const vg=Vdd*Rg2/(Rg1+Rg2), lo=0, hi=Vdd/(Rd+Rs||Rd), current=id=>{const vs=id*Rs, vd=Vdd-id*Rd, vds=vd-vs, vov=vg-vs-Vth; if(vov<=0)return 0; const channel=vds>=vov?0.5*Kp*vov*vov:Kp*(vov*vds-0.5*vds*vds); return Math.max(0,channel)*(1+lambda*Math.max(0,vds));};
      let left=lo,right=hi; for(let k=0;k<120;k++){const mid=(left+right)/2; if(current(mid)>mid)left=mid;else right=mid;} const id=(left+right)/2, vs=id*Rs, vd=Vdd-id*Rd, vds=vd-vs, vgs=vg-vs, vov=vgs-Vth, region=vov<=0?'cutoff':(vds>=vov?'saturation':'triode'), gm=region==='cutoff'?0:(region==='saturation'?Kp*vov*(1+lambda*vds):Kp*vds);
      return struct({Vg:vg,Vs:vs,Vd:vd,Vgs:vgs,Vds:vds,Vov:vov,Id:id,gm:gm,region:region,region_code:region==='cutoff'?0:(region==='triode'?1:2),power_dissipation:Math.max(0,vds*id),model:'Enhancement NMOS, long-channel square-law; channel-length modulation optional',warning:'Idealised square-law model; ignores body effect, subthreshold conduction, mobility degradation, capacitances, temperature and manufacturer compact-model parameters.'});
    },
    kubara_bjt_small_signal: a => {
      need(a,3,'kubara_bjt_small_signal'); const ic=N(a[0]), beta=N(a[1]), Rc=N(a[2]), Va=a[3]===undefined?Infinity:N(a[3]), Vt=a[4]===undefined?0.02585:N(a[4]), Re=a[5]===undefined?0:N(a[5]);
      if(!(ic>0&&beta>0&&Rc>0&&((Va>0)||Va===Infinity)&&Vt>0&&Re>=0))err('Use Ic,beta,Rc,Vt > 0, Re >= 0 and optional Early voltage Va > 0.');
      const gm=ic/Vt,rpi=beta/gm,ro=Va===Infinity?Infinity:Va/ic,par=(x,y)=>Number.isFinite(x)&&Number.isFinite(y)?x*y/(x+y):Math.min(x,y),av=-gm*par(Rc,ro)/(1+(beta+1)*Re/rpi);
      return struct({gm:gm,r_pi:rpi,r_o:ro,r_e:Vt/(ic*(1+1/beta)),Av:av,input_resistance:rpi+(beta+1)*Re,output_resistance:par(Rc,ro),model:'Hybrid-pi low-frequency approximation; emitter degeneration included; no capacitances'});
    },
    kubara_rlc: a => { need(a,5,'kubara_rlc'); const R=N(a[0]), L=N(a[1]), C=N(a[2]), V=N(a[3]), end=N(a[4]), steps=a[5]===undefined?1000:Math.floor(N(a[5])); if(!(R>=0&&L>0&&C>0&&end>0&&steps>=2&&steps<=200000)) err('Use R >= 0, L > 0, C > 0, end time > 0 and 2..200000 steps.');
      const data=rk4((t,y)=>[y[1]/C,(V-R*y[1]-y[0])/L],0,end,[0,0],steps), t=data.map(x=>x[0]), vc=data.map(x=>x[1][0]), i=data.map(x=>x[1][1]); return [col(t),col(vc),col(i)]; },
    kubara_tline: a => { need(a,4,'kubara_tline'); const z0=N(a[0]), zl=N(a[1]), f=N(a[2]), len=N(a[3]), er=a[4]===undefined?1:N(a[4]), c0=299792458; if(!(z0>0&&f>0&&len>=0&&er>0)) err('Z0, frequency and relative permittivity must be positive; length cannot be negative.');
      const vp=c0/Math.sqrt(er), beta=2*Math.PI*f/vp, theta=beta*len, g=(zl-z0)/(zl+z0), swr=Math.abs(g)>=1?Infinity:(1+Math.abs(g))/(1-Math.abs(g));
      const zr=z0*zl*Math.cos(theta), zi=z0*z0*Math.sin(theta), dr=z0*Math.cos(theta), di=zl*Math.sin(theta), d=dr*dr+di*di;
      const zinr=(zr*dr+zi*di)/d, zini=(zi*dr-zr*di)/d;
      return struct({Z0:z0,ZL:zl,frequency:f,length:len,epsilon_r:er,velocity_factor:1/Math.sqrt(er),phase_velocity:vp,wavelength:vp/f,beta:beta,electrical_length_rad:theta,electrical_length_deg:theta*180/Math.PI,Gamma:g,SWR:swr,Zin:mat(1,1,[zinr],[zini]),round_trip_delay:2*len/vp}); },
    kubara_spectrum: a => { need(a,2,'kubara_spectrum'); const x=vector(a[0]), fs=N(a[1]); if(!(fs>0)||x.length<2) err('Provide at least two samples and a positive sampling frequency.'); const n=x.length, X=M(B.fft([row(x)])), bins=Math.floor(n/2)+1, amp=[], phase=[], freq=[]; for(let k=0;k<bins;k++){const re=X.d[k], im=X.i?X.i[k]:0; freq.push(k*fs/n); amp.push((k===0||k===n/2&&n%2===0?1:2)*Math.hypot(re,im)/n); phase.push(Math.atan2(im,re));} return struct({frequency:col(freq),amplitude:col(amp),phase_rad:col(phase),sample_rate:fs,number_of_samples:n,frequency_resolution:fs/n}); },
    kubara_pid: a => { need(a,6,'kubara_pid'); const kp=N(a[0]),ki=N(a[1]),kd=N(a[2]),plant=N(a[3]),set=N(a[4]),end=N(a[5]),dt=a[6]===undefined?0.001:N(a[6]); if(!(dt>0&&end>0&&end/dt<=2000000&&plant>0)) err('Plant gain, time and step size must be positive; simulation is limited to 2,000,000 steps.'); let y=0,integ=0,prev=0; const t=[],u=[],out=[],e=[]; for(let time=0;time<=end+dt*1e-8;time+=dt){const er=set-y;integ+=er*dt;const der=(er-prev)/dt,ctrl=kp*er+ki*integ+kd*der; y+=dt*plant*ctrl;prev=er;t.push(time);u.push(ctrl);out.push(y);e.push(er);} return [col(t),col(out),col(u),col(e)]; },
    kubara_crc16: a => { need(a,1,'kubara_crc16'); const s=S(a[0]); if([...s].some(ch=>ch.codePointAt(0)>255)) err('CRC input must use byte-valued characters (0..255).'); let crc=0xFFFF; for(let i=0;i<s.length;i++){crc^=s.charCodeAt(i)<<8;for(let b=0;b<8;b++)crc=crc&0x8000?(crc<<1)^0x1021:crc<<1;crc&=0xFFFF;} return crc; },
    kubara_qam: a => { need(a,2,'kubara_qam'); const bits=vector(a[0]).map(x=>x?1:0), Mq=Math.floor(N(a[1])); if(![4,16,64,256].includes(Mq)) err('QAM order must be 4, 16, 64 or 256.'); const bps=Math.log2(Mq); if(bits.length%bps) err('Bit count must be divisible by log2(M).'); const side=Math.sqrt(Mq), norm=Math.sqrt(2/3*(Mq-1)), re=[],im=[]; for(let k=0;k<bits.length;k+=bps){let v=0;for(let j=0;j<bps;j++)v=(v<<1)|bits[k+j]; const grayI=v>>Math.ceil(bps/2),grayQ=v&((1<<Math.floor(bps/2))-1); const grayToBin=g=>{let b=0;for(;g;g>>=1)b^=g;return b;}; re.push((2*grayToBin(grayI)-(side-1))/norm);im.push((2*grayToBin(grayQ)-(side-1))/norm);} return mat(1,re.length,re,im); },
    kubara_friis: a => { need(a,5,'kubara_friis'); const pt=N(a[0]),gt=N(a[1]),gr=N(a[2]),lambda=N(a[3]),distance=N(a[4]),systemLoss=a[5]===undefined?1:N(a[5]); if(!(pt>=0&&gt>0&&gr>0&&lambda>0&&distance>0&&systemLoss>=1)) err('Power must be non-negative; gains, wavelength and distance must be positive; system loss must be at least 1.'); return pt*gt*gr*(lambda/(4*Math.PI*distance))**2/systemLoss; }
  });
  const entries=[
    ['kubara_dcsolve','kubara_dcsolve(G, I)','Solve a linear DC nodal system G·V = I using pivoted elimination.'],
    ['kubara_spice_dc','s = kubara_spice_dc(nNodes, components, maxIter, tolerance)','Nonlinear DC modified-nodal analysis with resistors, current sources, ideal voltage sources and Shockley diodes. Components are rows [type,n1,n2,value,extra]: 1=R (ohms), 2=I (amps from n1 to n2), 3=V (volts n1 relative to n2), 4=diode (Is amps, nVt volts). Node 0 is ground.'],
    ['kubara_spice_tran','s = kubara_spice_tran(nNodes, components, tEnd, steps, maxIter, tolerance)','Transient modified-nodal circuit simulation using backward Euler. Rows are [type,n1,n2,value,extra]: 1=R (ohms), 2=I (amps), 3=V (volts), 4=diode (Is amps,nVt volts), 5=C (farads,initial voltage), 6=L (henries,initial current). Node 0 is ground. Returns time, node_voltage and branch_current matrices.'],
    ['kubara_spice_ac','s = kubara_spice_ac(nNodes, components, frequencies)','Complex-frequency MNA for linear RLC networks. Rows [type,n1,n2,value,phaseDeg]: 1=R, 2=AC current source (A), 3=AC voltage source (V), 5=C (F), 6=L (H). Returns complex node-voltage and branch-current matrices. Node 0 is ground.'],
    ['kubara_bjt_bias','s = kubara_bjt_bias(Vcc,R1,R2,Rc,Re,beta,Vbe,Va,Vt)','NPN voltage-divider bias estimate and hybrid-pi gm, r_pi, r_o and common-emitter gain.'],
    ['kubara_mosfet_bias','s = kubara_mosfet_bias(Vdd,Rg1,Rg2,Rd,Rs,Kp,Vth,lambda)','Enhancement-NMOS square-law bias solver with self-consistent source degeneration and cutoff/triode/saturation region.'],
    ['kubara_bjt_small_signal','s = kubara_bjt_small_signal(Ic,beta,Rc,Va,Vt,Re)','Low-frequency hybrid-pi estimate including emitter degeneration.'],
    ['kubara_rlc','[t, Vc, i] = kubara_rlc(R, L, C, V, tEnd, steps)','RK4 transient simulation of a series RLC circuit driven by a DC step.'],
    ['kubara_tline','s = kubara_tline(Z0, ZL, f, length, epsilon_r)','Lossless transmission-line quantities: reflection, SWR, phase and input impedance.'],
    ['kubara_spectrum','s = kubara_spectrum(x, fs)','Single-sided amplitude and phase spectrum with frequency axis.'],
    ['kubara_pid','[t, y, u, e] = kubara_pid(Kp, Ki, Kd, plantGain, setpoint, tEnd, dt)','Discrete PID controller driving a first-order integrator plant model.'],
    ['kubara_crc16','crc = kubara_crc16(text)','CRC-16/CCITT-FALSE checksum for a text message.'],
    ['kubara_qam','symbols = kubara_qam(bits, M)','Gray-coded square QAM constellation mapping for 4, 16, 64 or 256-QAM.'],
    ['kubara_friis','Pr = kubara_friis(Pt, Gt, Gr, wavelength, distance, systemLoss)','Friis free-space received-power estimate; gains are linear, distance is metres, optional system loss is linear.']
  ];
  HELPG.push(['Kubara Engineering Toolboxes', entries]); for(const [n,s,d] of entries) HELP[n]=[s,d];
})();

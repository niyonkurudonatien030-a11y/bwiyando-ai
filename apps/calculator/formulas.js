/* formulas.js: engineering formula library, plus a small programming language.
   Line format: name | equation | symbol=meaning, unit, starting value ; … */
'use strict';
const LIB = {
'Electrical basics': `Ohm's law|V=I*R|V=Voltage, V, 12;I=Current, A, 2;R=Resistance, Ω, 6
Power from voltage and current|P=V*I|P=Power, W, 60;V=Voltage, V, 12;I=Current, A, 5
Power in a resistor|P=V^2/R|P=Power, W, 100;V=Voltage, V, 230;R=Resistance, Ω, 529
Energy cost|C=P*t/1000*r|C=Cost, RWF, 500;P=Power, W, 100;t=Time, h, 20;r=Price per kWh, RWF, 250
Resistance of a wire|R=rho*l/A|R=Resistance, Ω, 0.7;rho=Resistivity, Ω·m, 1.68e-8;l=Length, m, 100;A=Cross-section, m², 2.5e-6
Resistance and temperature|R=R0*(1+alpha*(T-T0))|R=Resistance, Ω, 120;R0=Resistance at T0, Ω, 100;alpha=Coefficient, 1/°C, 0.00393;T=Temperature, °C, 70;T0=Reference, °C, 20
Voltage divider|Vo=Vs*R2/(R1+R2)|Vo=Output, V, 5;Vs=Supply, V, 12;R1=Upper resistor, Ω, 1400;R2=Lower resistor, Ω, 1000
Two parallel resistors|1/R=1/R1+1/R2|R=Total, Ω, 50;R1=First, Ω, 100;R2=Second, Ω, 100
Coulomb's law|F=q1*q2/(4*pi*eps*r^2)|F=Force, N, 0.09;q1=Charge 1, C, 1e-6;q2=Charge 2, C, 1e-6;eps=Permittivity, F/m, 8.854e-12;r=Distance, m, 0.316`,
'AC and passive circuits': `Capacitive reactance|Xc=1/(2*pi*f*C)|Xc=Reactance, Ω, 1592;f=Frequency, Hz, 1000;C=Capacitance, F, 1e-7
Inductive reactance|Xl=2*pi*f*L|Xl=Reactance, Ω, 62.8;f=Frequency, Hz, 1000;L=Inductance, H, 0.01
Resonance frequency|f=1/(2*pi*sqrt(L*C))|f=Frequency, Hz, 1592;L=Inductance, H, 0.01;C=Capacitance, F, 1e-6
Series RLC impedance|Z=sqrt(R^2+(Xl-Xc)^2)|Z=Impedance, Ω, 50;R=Resistance, Ω, 30;Xl=Inductive reactance, Ω, 80;Xc=Capacitive reactance, Ω, 40
Quality factor (series)|Q=1/R*sqrt(L/C)|Q=Quality factor, , 10;R=Resistance, Ω, 10;L=Inductance, H, 0.01;C=Capacitance, F, 1e-6
Bandwidth|B=f/Q|B=Bandwidth, Hz, 159;f=Resonance, Hz, 1592;Q=Quality factor, , 10
RC charging|v=Vs*(1-e^(-t/(R*C)))|v=Capacitor voltage, V, 3.16;Vs=Supply, V, 5;t=Time, s, 0.01;R=Resistance, Ω, 10000;C=Capacitance, F, 1e-6
RL current rise|I=V/R*(1-e^(-R*t/L))|I=Current, A, 0.63;V=Voltage, V, 10;R=Resistance, Ω, 10;t=Time, s, 0.001;L=Inductance, H, 0.01
RC cut-off frequency|f=1/(2*pi*R*C)|f=Cut-off, Hz, 995;R=Resistance, Ω, 1600;C=Capacitance, F, 1e-7
Real power (one phase)|P=V*I*cos(phi*pi/180)|P=Real power, W, 1992;V=RMS voltage, V, 230;I=RMS current, A, 10;phi=Phase angle, °, 30
Three-phase power|P=sqrt(3)*V*I*cos(phi*pi/180)|P=Power, W, 11085;V=Line voltage, V, 400;I=Line current, A, 20;phi=Phase angle, °, 36.87
Power-factor correction|C=P*(tan(a*pi/180)-tan(b*pi/180))/(2*pi*f*V^2)|C=Capacitor needed, F, 2.02e-4;P=Real power, W, 5000;a=Angle before, °, 45;b=Angle after, °, 18.2;f=Frequency, Hz, 50;V=RMS voltage, V, 230
Energy in a capacitor|W=C*V^2/2|W=Energy, J, 0.72;C=Capacitance, F, 0.01;V=Voltage, V, 12
Energy in an inductor|W=L*I^2/2|W=Energy, J, 0.2;L=Inductance, H, 0.1;I=Current, A, 2`,
'Electronics and chips': `Diode equation|I=Is*(e^(V/(n*Vt))-1)|I=Current, A, 0.001;Is=Saturation current, A, 1e-14;V=Voltage, V, 0.655;n=Ideality factor, , 1;Vt=Thermal voltage, V, 0.02585
LED resistor|R=(Vs-Vf)/I|R=Resistor, Ω, 150;Vs=Supply, V, 5;Vf=LED voltage, V, 2;I=LED current, A, 0.02
Transistor base resistor|Rb=(Vin-0.7)*b/Ic|Rb=Base resistor, Ω, 4300;Vin=Input, V, 5;b=Current gain, , 100;Ic=Collector current, A, 0.1
BJT transconductance|gm=Ic/Vt|gm=Transconductance, S, 0.0387;Ic=Collector current, A, 0.001;Vt=Thermal voltage, V, 0.02585
MOSFET saturation current|I=K/2*(Vgs-Vt)^2|I=Drain current, A, 0.04;K=Device constant, A/V², 0.02;Vgs=Gate voltage, V, 4;Vt=Threshold, V, 2
Inverting op-amp|Vo=-Rf/Rin*Vin|Vo=Output, V, -10;Rf=Feedback resistor, Ω, 10000;Rin=Input resistor, Ω, 1000;Vin=Input, V, 1
Non-inverting op-amp|Vo=(1+Rf/Rg)*Vin|Vo=Output, V, 5;Rf=Feedback resistor, Ω, 9000;Rg=Resistor to ground, Ω, 1000;Vin=Input, V, 0.5
Difference amplifier|Vo=Rf/Rin*(V2-V1)|Vo=Output, V, 5;Rf=Feedback resistor, Ω, 10000;Rin=Input resistor, Ω, 1000;V2=Plus input, V, 1.5;V1=Minus input, V, 1
Instrumentation amplifier gain|G=1+2*R/Rg|G=Gain, , 100;R=Internal resistor, Ω, 25000;Rg=Gain resistor, Ω, 505
555 astable frequency|f=1.44/((R1+2*R2)*C)|f=Frequency, Hz, 686;R1=R1, Ω, 1000;R2=R2, Ω, 10000;C=Capacitor, F, 1e-7
555 astable duty|d=100*(R1+R2)/(R1+2*R2)|d=High time, %, 52.4;R1=R1, Ω, 1000;R2=R2, Ω, 10000
555 monostable pulse|t=1.1*R*C|t=Pulse length, s, 1.1;R=Resistor, Ω, 1e5;C=Capacitor, F, 1e-5
LM317 output voltage|Vo=1.25*(1+R2/R1)|Vo=Output, V, 9;R1=R1, Ω, 240;R2=R2, Ω, 1488
Smoothing capacitor|C=I/(2*f*Vr)|C=Capacitor, F, 0.001;I=Load current, A, 0.1;f=Mains frequency, Hz, 50;Vr=Ripple, V, 1
ADC step size|q=Vref/2^n|q=Step, V, 0.0008;Vref=Reference, V, 3.3;n=Bits, , 12
ADC ideal signal-to-noise|S=6.02*n+1.76|S=SNR, dB, 74;n=Bits, , 12`,
'Machines and power': `Transformer turns|V1/V2=N1/N2|V1=Primary voltage, V, 230;V2=Secondary voltage, V, 12;N1=Primary turns, , 1150;N2=Secondary turns, , 60
Transformer EMF|E=4.44*f*N*phi|E=RMS EMF, V, 230;f=Frequency, Hz, 50;N=Turns, , 500;phi=Peak flux, Wb, 0.00207
Synchronous speed|Ns=120*f/p|Ns=Speed, rpm, 1500;f=Frequency, Hz, 50;p=Number of poles, , 4
Slip|s=(Ns-N)/Ns|s=Slip, , 0.04;Ns=Synchronous speed, rpm, 1500;N=Rotor speed, rpm, 1440
DC generator EMF|E=phi*Z*N*P/(60*A)|E=EMF, V, 220;phi=Flux per pole, Wb, 0.02;Z=Conductors, , 440;N=Speed, rpm, 1500;P=Poles, , 4;A=Parallel paths, , 4
DC motor voltage|V=Eb+Ia*Ra|V=Supply, V, 220;Eb=Back EMF, V, 210;Ia=Armature current, A, 20;Ra=Armature resistance, Ω, 0.5
Torque from power|T=P*60/(2*pi*N)|T=Torque, N·m, 31.8;P=Power, W, 5000;N=Speed, rpm, 1500
Efficiency|n=100*Po/(Po+Pl)|n=Efficiency, %, 95;Po=Output power, W, 9500;Pl=Losses, W, 500
Induced EMF (Faraday)|E=N*dQ/t|E=EMF, V, 20;N=Turns, , 200;dQ=Flux change, Wb, 0.01;t=Time, s, 0.1
Cable voltage drop|Vd=2*I*rho*l/A|Vd=Drop, V, 5.4;I=Current, A, 20;rho=Resistivity, Ω·m, 1.68e-8;l=One-way length, m, 20;A=Cross-section, m², 2.5e-6
Solar panel energy per day|E=P*H*n|E=Energy, Wh, 1500;P=Panel rating, W, 400;H=Peak sun hours, h, 5;n=System efficiency, , 0.75
Battery size|B=E*D/(V*d)|B=Capacity, Ah, 250;E=Daily energy, Wh, 1500;D=Days without sun, , 1;V=Battery voltage, V, 12;d=Depth of discharge, , 0.5`,
'Electromagnetics': `Electric field of a charge|E=q/(4*pi*eps*r^2)|E=Field, V/m, 8988;q=Charge, C, 1e-6;eps=Permittivity, F/m, 8.854e-12;r=Distance, m, 1
Parallel-plate capacitor|C=eps0*er*A/d|C=Capacitance, F, 8.85e-11;eps0=Vacuum permittivity, F/m, 8.854e-12;er=Relative permittivity, , 1;A=Plate area, m², 0.01;d=Gap, m, 0.001
Field of a long wire|H=I/(2*pi*r)|H=Magnetic field, A/m, 15.9;I=Current, A, 10;r=Distance, m, 0.1
Solenoid inductance|L=mu0*mr*N^2*A/l|L=Inductance, H, 0.0126;mu0=Vacuum permeability, H/m, 1.25664e-6;mr=Relative permeability, , 1;N=Turns, , 1000;A=Area, m², 0.001;l=Length, m, 0.1
Force on a wire|F=B*I*L*sin(a*pi/180)|F=Force, N, 1;B=Flux density, T, 0.5;I=Current, A, 10;L=Length, m, 0.2;a=Angle, °, 90
Wave speed in a material|v=299792458/sqrt(er*mr)|v=Speed, m/s, 2e8;er=Relative permittivity, , 2.25;mr=Relative permeability, , 1
Skin depth|d=1/sqrt(pi*f*mu*s)|d=Skin depth, m, 6.6e-5;f=Frequency, Hz, 1e6;mu=Permeability, H/m, 1.25664e-6;s=Conductivity, S/m, 5.8e7
Coaxial cable impedance|Z=60/sqrt(er)*ln(b/a)|Z=Impedance, Ω, 50;er=Relative permittivity, , 2.25;b=Outer radius, m, 0.0035;a=Inner radius, m, 0.001`,
'Telecommunications and signals': `Wavelength|l=299792458/f|l=Wavelength, m, 3;f=Frequency, Hz, 1e8
Decibels (power)|G=10*log(P2/P1)|G=Gain, dB, 20;P2=Output power, W, 1;P1=Input power, W, 0.01
Decibels (voltage)|G=20*log(V2/V1)|G=Gain, dB, 20;V2=Output voltage, V, 10;V1=Input voltage, V, 1
Shannon capacity|C=B*log2(1+S)|C=Capacity, bit/s, 1e7;B=Bandwidth, Hz, 1e6;S=Signal-to-noise ratio, , 1000
Free-space path loss|L=20*log(d)+20*log(f)-147.55|L=Loss, dB, 100;d=Distance, m, 1000;f=Frequency, Hz, 2.4e9
Friis received power|Pr=Pt*Gt*Gr*(l/(4*pi*d))^2|Pr=Received, W, 4e-10;Pt=Transmitted, W, 1;Gt=Transmit gain, , 2;Gr=Receive gain, , 2;l=Wavelength, m, 0.125;d=Distance, m, 1000
Reflection coefficient|g=(Zl-Zo)/(Zl+Zo)|g=Reflection coefficient, , 0.2;Zl=Load, Ω, 75;Zo=Line impedance, Ω, 50
Standing-wave ratio|S=(1+g)/(1-g)|S=SWR, , 1.5;g=Reflection magnitude, , 0.2
Thermal noise power|P=k*T*B|P=Noise, W, 4e-15;k=Boltzmann constant, J/K, 1.380649e-23;T=Temperature, K, 290;B=Bandwidth, Hz, 1e6
FM bandwidth (Carson)|B=2*(d+f)|B=Bandwidth, Hz, 180000;d=Peak deviation, Hz, 75000;f=Highest audio frequency, Hz, 15000
AM total power|Pt=Pc*(1+m^2/2)|Pt=Total power, W, 1500;Pc=Carrier power, W, 1000;m=Modulation index, , 1
Nyquist sampling rate|fs=2*f|fs=Sampling rate, Hz, 40000;f=Highest frequency, Hz, 20000`,
'Mechanics': `Speed after acceleration|v=v0+a*t|v=Final speed, m/s, 30;v0=Starting speed, m/s, 10;a=Acceleration, m/s², 2;t=Time, s, 10
Distance with acceleration|s=v0*t+a*t^2/2|s=Distance, m, 200;v0=Starting speed, m/s, 10;t=Time, s, 10;a=Acceleration, m/s², 2
Newton's second law|F=m*a|F=Force, N, 100;m=Mass, kg, 50;a=Acceleration, m/s², 2
Kinetic energy|W=m*v^2/2|W=Energy, J, 1000;m=Mass, kg, 80;v=Speed, m/s, 5
Potential energy|W=m*g*h|W=Energy, J, 981;m=Mass, kg, 10;g=Gravity, m/s², 9.81;h=Height, m, 10
Projectile range|R=v^2*sin(2*a*pi/180)/g|R=Range, m, 40.8;v=Launch speed, m/s, 20;a=Angle, °, 45;g=Gravity, m/s², 9.81
Pendulum period|T=2*pi*sqrt(L/g)|T=Period, s, 2;L=Length, m, 1;g=Gravity, m/s², 9.81
Spring–mass frequency|f=1/(2*pi)*sqrt(k/m)|f=Frequency, Hz, 1.6;k=Stiffness, N/m, 100;m=Mass, kg, 1
Centripetal force|F=m*v^2/r|F=Force, N, 200;m=Mass, kg, 1;v=Speed, m/s, 10;r=Radius, m, 0.5`,
'Structures and materials': `Stress|s=F/A|s=Stress, Pa, 1e8;F=Force, N, 10000;A=Area, m², 0.0001
Extension of a bar|d=F*L/(A*Y)|d=Extension, m, 0.001;F=Force, N, 10000;L=Length, m, 2;A=Area, m², 0.0001;Y=Young's modulus, Pa, 2e11
Simple beam, centre load: deflection|d=F*L^3/(48*Y*Iz)|d=Deflection, m, 0.0025;F=Load, N, 5000;L=Span, m, 4;Y=Young's modulus, Pa, 2e11;Iz=Second moment of area, m⁴, 1.33e-5
Cantilever, end load: deflection|d=F*L^3/(3*Y*Iz)|d=Deflection, m, 0.01;F=Load, N, 1000;L=Length, m, 2;Y=Young's modulus, Pa, 2e11;Iz=Second moment of area, m⁴, 1.33e-6
Rectangle: second moment of area|Iz=b*h^3/12|Iz=Second moment, m⁴, 1.3e-5;b=Width, m, 0.02;h=Height, m, 0.2
Bending stress|s=M*y/Iz|s=Stress, Pa, 3.75e7;M=Bending moment, N·m, 5000;y=Distance from centre, m, 0.1;Iz=Second moment, m⁴, 1.33e-5
Euler buckling load|F=pi^2*Y*Iz/(K*L)^2|F=Critical load, N, 2.9e5;Y=Young's modulus, Pa, 2e11;Iz=Second moment, m⁴, 1.33e-6;K=End factor, , 1;L=Length, m, 3
Rankine active earth pressure|Ka=tan((45-p/2)*pi/180)^2|Ka=Coefficient, , 0.333;p=Soil friction angle, °, 30
Retaining-wall thrust|F=Ka*g*H^2/2|F=Thrust per metre, kN/m, 27;Ka=Active coefficient, , 0.333;g=Soil unit weight, kN/m³, 18;H=Wall height, m, 3
Infinite slope safety factor|n=tan(p*pi/180)/tan(b*pi/180)|n=Safety factor, , 1.37;p=Friction angle, °, 32;b=Slope angle, °, 24.5`,
'Fluids and heat': `Flow rate|Q=A*v|Q=Flow, m³/s, 0.01;A=Pipe area, m², 0.005;v=Speed, m/s, 2
Hydrostatic pressure|p=rho*g*h|p=Pressure, Pa, 98100;rho=Density, kg/m³, 1000;g=Gravity, m/s², 9.81;h=Depth, m, 10
Bernoulli|p1+rho*v1^2/2+rho*g*h1=p2+rho*v2^2/2+rho*g*h2|p1=Pressure 1, Pa, 200000;rho=Density, kg/m³, 1000;v1=Speed 1, m/s, 1;g=Gravity, m/s², 9.81;h1=Height 1, m, 0;p2=Pressure 2, Pa, 150000;v2=Speed 2, m/s, 2;h2=Height 2, m, 4.9
Reynolds number|Re=rho*v*D/mu|Re=Reynolds number, , 1e5;rho=Density, kg/m³, 1000;v=Speed, m/s, 1;D=Diameter, m, 0.1;mu=Viscosity, Pa·s, 0.001
Pipe friction loss (Darcy)|h=f*L*v^2/(D*2*g)|h=Head loss, m, 2;f=Friction factor, , 0.02;L=Length, m, 100;v=Speed, m/s, 1.4;D=Diameter, m, 0.1;g=Gravity, m/s², 9.81
Pipe friction factor (Colebrook)|1/sqrt(f)=-2*log(k/(3.7*D)+2.51/(Re*sqrt(f)))|f=Friction factor, , 0.02;k=Roughness, m, 4.5e-5;D=Diameter, m, 0.1;Re=Reynolds number, , 1e5
Open channel (Manning)|Q=A*r^(2/3)*sqrt(S)/n|Q=Flow, m³/s, 1.16;A=Flow area, m², 1;r=Hydraulic radius, m, 0.33;S=Channel slope, , 0.001;n=Roughness, , 0.013
Pump power|P=rho*g*Q*h/n|P=Power, W, 280;rho=Density, kg/m³, 1000;g=Gravity, m/s², 9.81;Q=Flow, m³/s, 0.002;h=Head, m, 10;n=Efficiency, , 0.7
Heat to warm something|Q=m*c*T|Q=Heat, J, 420000;m=Mass, kg, 10;c=Specific heat, J/(kg·K), 4186;T=Temperature change, K, 10
Conduction through a wall|Q=k*A*T/d|Q=Heat flow, W, 160;k=Conductivity, W/(m·K), 0.8;A=Area, m², 10;T=Temperature difference, K, 4;d=Thickness, m, 0.2
Ideal gas law|p*V=n*8.314462618*T|p=Pressure, Pa, 101325;V=Volume, m³, 0.0248;n=Amount, mol, 1;T=Temperature, K, 298
Carnot efficiency|n=1-Tc/Th|n=Efficiency, , 0.4;Tc=Cold temperature, K, 300;Th=Hot temperature, K, 500
Heat radiation|P=5.670374e-8*q*A*T^4|P=Power, W, 459;q=Emissivity, , 1;A=Area, m², 1;T=Temperature, K, 300`,
'Money': `Compound growth|F=P*(1+r/100)^n|F=Final amount, RWF, 161051;P=Starting amount, RWF, 100000;r=Rate per period, %, 10;n=Number of periods, , 5
Loan payment|A=P*(r/100)/(1-(1+r/100)^(-n))|A=Payment per period, RWF, 47073;P=Loan, RWF, 1000000;r=Rate per period, %, 1.5;n=Number of payments, , 24
Saving regularly|F=A*((1+r/100)^n-1)/(r/100)|F=Final amount, RWF, 268242;A=Deposit per period, RWF, 20000;r=Rate per period, %, 1;n=Number of deposits, , 12`
};
const FORMS = Object.entries(LIB).flatMap(([c, t]) => t.split('\n').map(l => { const [n, eq, v] = l.split('|'); return { c, n, eq, v: v.split(';').map(q => { const [k, r] = [q.slice(0, q.indexOf('=')), q.slice(q.indexOf('=') + 1)], p = r.split(', '); return { k, d: p[0], u: p[1] || '', v: p[2] || '' }; }) }; }));
const sciml = v => { const s = num(v, 7), m = /^(-?)([\d.]+)e(-?\d+)$/.exec(s); return m ? mn(v) : Math.abs(v) >= 1e6 || Math.abs(v) < 1e-3 && v ? mn_(v) : mn(v); };
const mn_ = v => { const e = Math.floor(Math.log10(Math.abs(v))); return mn(+(v / 10 ** e).toPrecision(7)) + mo('×') + `<msup><mn>10</mn><mn>${String(e).replace('-', '−')}</mn></msup>`; };
function subNum(e, vals) { return mml((function g(k) { if (k.t === 's' && k.n in vals) { const v = vals[k.n]; return { t: 's', n: k.n, raw: v }; } return k.a ? { ...k, _k: undefined, _s: 0, a: k.a.map(g) } : k; })(e)); }
function solveFormula(f, un, vals) {
  const [l, r] = parseEq(f.eq), L = [], U = f.v.find(q => q.k === un), o = { given: f.v.filter(q => q.k !== un).map(q => { const v = vals[q.k]; if (!isFinite(v)) throw Error(`Type a number for ${q.k} (${q.d})`); return math(mi(q.k), '=', sciml(v)) + ' ' + esc(q.u) + ` <small>${esc(q.d)}</small>`; }), find: `${un}: ${U.d}`, steps: L, answer: [], check: [] }; L.push(['Formula', math(l, '=', r)]);
  const env = {}; f.v.forEach(q => { if (q.k !== un) env[q.k] = vals[q.k]; }); const s2 = [], cand = count(A(l, r), un) === 1 ? isolate(l, r, un, s2) : null; let xs = [], F_ = simp(A(l, NEG(r))); const res = x => { const a = evalN(l, { ...env, [un]: x }), b = evalN(r, { ...env, [un]: x }); return C.abs(C.sub(a, b)) / (C.abs(a) + C.abs(b) + 1e-300); };
  if (cand) { s2.forEach(k => { if (k[1]) L.push(k); }); const ok = cand.map(c => [c, safe(() => evalN(c, env))]).filter(([, v]) => isR(v) && isFinite(v) && (res(v) < 1e-6)); if (ok.length) { const [c, v] = ok[0]; L.push(['Put in the numbers', math(mi(un), '=', numText(c, env))]); xs = ok.map(k => k[1]); } }
  if (!xs.length) { const g = x => { const v = safe(() => evalN(F_, { ...env, [un]: x })); return isR(v) ? v : NaN; }; L.push([cand ? 'No real value comes out of that formula, so search numerically' : `${un} appears more than once, so search numerically for the value that makes both sides equal`, '']); const at = [-15, 15]; let last = null; for (const sg of [1, -1]) { last = null; for (let i = 0; i <= 3000; i++) { const x = sg * 10 ** (at[0] + (at[1] - at[0]) * i / 3000), y = g(x); if (!isFinite(y)) { last = null; continue; } if (last && last[1] * y <= 0) { let [a, fa] = last, b = x; for (let k = 0; k < 200; k++) { const m = (a + b) / 2, fm = g(m); if (fa * fm <= 0) b = m; else { a = m; fa = fm; } } if (res((a + b) / 2) < 1e-6 && !xs.some(q => Math.abs(q - a) < 1e-6 * Math.abs(a))) xs.push((a + b) / 2); } last = [x, y]; } if (xs.length) break; } }
  if (!xs.length) { o.answer.push('No real value fits these numbers. Check the inputs and their signs'); return o; } xs = [...new Set(xs.map(v => +v.toPrecision(12)))]; const show = v => math(mi(un), '=', sciml(+v.toPrecision(7))) + ' ' + esc(U.u) + (/^(V|A|Ω|F|H|Hz|W|s|J|N|Pa|m|S|Wb|bit\/s)$/.test(U.u) && (Math.abs(v) >= 1e4 || Math.abs(v) < .1) && v ? ` &nbsp;= ${engf(v, U.u, 5)}` : ''); o.answer = xs.slice(0, 3).map(show); o.val = xs[0]; o.check.push([`Putting ${un} back in makes both sides equal`, xs.every(v => res(v) < 1e-6)]); return o;
}
function numText(c, env) { const g = e => { if (e.t === 's' && e.n in env) return { t: 'n', p: env[e.n], q: 1, lit: 1 }; return e.a ? { ...e, _k: undefined, _s: 0, a: e.a.map(g) } : e; }; return mml(g(c)); }

/* ---------- program language ---------- */
function progInputs(src) { const r = []; src.split('\n').forEach(l => { const m = /^\s*input\s+([A-Za-z_]\w*)\s*(?:=\s*([^"]+?))?\s*(?:"([^"]*)")?\s*$/.exec(l.replace(/#.*$/, '')); if (m) r.push({ k: m[1], v: m[2] || '1', d: m[3] || m[1] }); }); return r; }
function runProg(src, given = {}, limit = 4000) {
  const out = [], plots = [], G = Object.assign({}, KONST), fns = {}, names = new Set(), t0 = Date.now(); let steps = 0; const lines = src.split('\n').map((s, i) => ({ s: s.replace(/#(?=(?:[^"]*"[^"]*")*[^"]*$).*$/, '').trim(), i: i + 1 })).filter(l => l.s);
  lines.forEach(l => { const m = /^def\s+([A-Za-z_]\w*)\s*\(/.exec(l.s) || /^([A-Za-z_]\w*)\s*\(\s*[A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*\s*\)\s*=[^=]/.exec(l.s); if (m) names.add(m[1]); }); const err = (l, m) => { const e = Error(`Line ${l.i}: ${m}`); e.line = l.i; e.done = 1; return e; }, P_ = (s, l) => { try { return parse(s, names); } catch (e) { throw err(l, e.message); } };
  const splitTop = s => { const r = []; let d = 0, q = 0, c = ''; for (const ch of s) { if (ch === '"') q ^= 1; if (!q && '([{'.includes(ch)) d++; if (!q && ')]}'.includes(ch)) d--; if (ch === ',' && !d && !q) { r.push(c.trim()); c = ''; } else c += ch; } if (c.trim()) r.push(c.trim()); return r; };
  let p = 0; const block = ends => { const r = []; while (p < lines.length) { const l = lines[p], w = l.s.split(/[\s(]/)[0].replace(/:$/, ''); if (ends.includes(w)) return r; p++; r.push(stmt(l, w)); } if (ends.length) throw err(lines[lines.length - 1] || { i: 1 }, `Missing "${ends[ends.length - 1]}"`); return r; };
  const stmt = (l, w) => {
    const rest = l.s.slice(w.length).trim().replace(/:$/, ''); let m;
    if (w === 'if') { const c = [[P_(rest.replace(/\s+then$/, ''), l), null]]; c[0][1] = block(['elif', 'else', 'end']); let el = null; while (lines[p] && /^(elif|else)/.test(lines[p].s)) { const q = lines[p++]; if (/^elif/.test(q.s)) c.push([P_(q.s.slice(4).replace(/\s+then$|:$/, ''), q), block(['elif', 'else', 'end'])]); else el = block(['end']); } if (!lines[p]) throw err(l, 'This "if" has no "end"'); p++; return { l, k: 'if', c, el }; }
    if (w === 'while') { const c = P_(rest.replace(/\s+do$/, ''), l), b = block(['end']); p++; return { l, k: 'while', c, b }; }
    if (w === 'for') { m = /^([A-Za-z_]\w*)\s*(?:=\s*(.+?)\s+to\s+(.+?)(?:\s+step\s+(.+))?|in\s+(.+))$/.exec(rest); if (!m) throw err(l, 'Write: for k = 1 to 10'); const o = { l, k: 'for', v: m[1] }; if (m[5]) o.list = P_(m[5], l); else { o.a = P_(m[2], l); o.z = P_(m[3], l); o.st = m[4] ? P_(m[4], l) : N(1); } o.b = block(['end']); p++; return o; }
    if (w === 'def') { m = /^([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:=\s*(.+))?$/.exec(rest); if (!m) throw err(l, 'Write: def f(x) = x^2'); const ar = m[2].split(',').map(s => s.trim()).filter(Boolean); if (m[3]) return { l, k: 'fn', n: m[1], ar, e: P_(m[3], l) }; const b = block(['end']); p++; return { l, k: 'fn', n: m[1], ar, b }; }
    if (w === 'return') return { l, k: 'ret', e: rest ? P_(rest, l) : N(0) }; if (w === 'break' || w === 'continue') return { l, k: w };
    if (w === 'print') return { l, k: 'print', a: splitTop(rest).map(s => s[0] === '"' ? s.slice(1, -1) : P_(s, l)) };
    if (w === 'input') { m = progInputs(l.s)[0]; if (!m) throw err(l, 'Write: input R = 100 "Resistance"'); return { l, k: 'in', m }; }
    if (w === 'plot') { const a = splitTop(rest); if (a.length !== 4) throw err(l, 'Write: plot sin(x), x, 0, 10'); return { l, k: 'plot', e: P_(a[0], l), v: a[1], a: P_(a[2], l), z: P_(a[3], l), s: a[0] }; }
    if (w === 'solve') { m = /^(.+?)\s+for\s+([A-Za-z_]\w*)$/.exec(rest); if (!m) throw err(l, 'Write: solve x^2 = 2 for x'); let q; try { q = parseEq(m[1]); } catch (e) { throw err(l, e.message); } return { l, k: 'solve', q, v: m[2], s: m[1] }; }
    if ((m = /^([A-Za-z_]\w*)\s*\(([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\)\s*=([^=].*)$/.exec(l.s))) return { l, k: 'fn', n: m[1], ar: m[2].split(',').map(s => s.trim()), e: P_(m[3], l) };
    if ((m = /^([A-Za-z_]\w*)\s*(\[.+\])?\s*([-+*/])?=(?!=)\s*(.+)$/.exec(l.s))) { if (['pi', 'e', 'i'].includes(m[1])) throw err(l, `"${m[1]}" is a constant. Choose another name`); if (FNS.has(m[1]) && m[1] !== 'u') throw err(l, `"${m[1]}" is a built-in function. Choose another name`); let e = P_(m[4], l); if (m[3]) { const cur = m[2] ? P_(m[1] + m[2], l) : S(m[1]); e = m[3] === '+' ? A(cur, e) : m[3] === '-' ? A(cur, NEG(e)) : m[3] === '*' ? M(cur, e) : { t: '/', a: [cur, e] }; } const ix = m[2] ? [...m[2].matchAll(/\[([^\[\]]+)\]/g)].map(q => P_(q[1], l)) : null; return { l, k: 'set', v: m[1], ix, e }; }
    if (['end', 'else', 'elif'].includes(w)) throw err(l, `"${w}" has no matching "if", "for" or "while"`); return { l, k: 'expr', e: P_(l.s, l) };
  };
  const BR = {}, CO = {}; const env = () => G; let depth = 0;
  const call = (f, a, sc) => { if (++depth > 400) { depth = 0; throw Error('Too many nested calls'); } const loc = Object.create(sc); f.ar.forEach((k, i) => loc[k] = a[i] ?? 0); const E_ = flat(loc); let r; if (f.e) r = evalN(f.e, E_); else { const q = run(f.b, loc); r = q && q.ret !== undefined ? q.ret : 0; } depth--; return r; };
  const flat = sc => { const o = {}; let ch = []; for (let k = sc; k && k !== Object.prototype; k = Object.getPrototypeOf(k)) ch.push(k); ch.reverse().forEach(k => Object.assign(o, k)); o.$fn = {}; for (const n in fns) o.$fn[n] = (...a) => call(fns[n], a, G); return o; };
  const ev = (e, sc, l) => { if (++steps % 200 === 0 && Date.now() - t0 > limit) throw err(l, 'The program ran too long and was stopped. Look for a loop that never ends'); try { return evalN(e, flat(sc)); } catch (x) { if (x.done) throw x; throw err(l, x.message); } };
  const run = (b, sc) => {
    for (const s of b) { let r;
      switch (s.k) {
        case 'set': { const v = ev(s.e, sc, s.l); if (s.ix) { let t = sc[s.v]; if (!Array.isArray(t)) throw err(s.l, `${s.v} is not a list`); const ii = s.ix.map(q => ev(q, sc, s.l)); for (let j = 0; j < ii.length - 1; j++) t = t[ii[j] - 1]; const j = ii[ii.length - 1]; if (!(Number.isInteger(j) && j >= 1 && j <= t.length + 1)) throw err(s.l, `Position ${num(j)} is outside the list`); t[j - 1] = v; } else sc[s.v] = Array.isArray(v) ? structuredClone(v) : v; break; }
        case 'expr': out.push(num(ev(s.e, sc, s.l), 10)); break; case 'in': sc[s.m.k] = given[s.m.k] !== undefined && given[s.m.k] !== '' ? ev(P_(String(given[s.m.k]), s.l), sc, s.l) : ev(P_(s.m.v, s.l), sc, s.l); break;
        case 'print': out.push(s.a.map(k => typeof k === 'string' ? k : num(ev(k, sc, s.l), 10)).join(' ')); if (out.length > 3000) throw err(s.l, 'More than 3000 printed lines, stopped'); break;
        case 'if': { const c = s.c.find(q => !!ev(q[0], sc, s.l)); r = run(c ? c[1] : s.el || [], sc); if (r) return r; break; }
        case 'while': while (ev(s.c, sc, s.l)) { r = run(s.b, sc); if (r === BR) break; if (r && r !== CO) return r; } break;
        case 'for': { const go = v => { sc[s.v] = v; const q = run(s.b, sc); return q === BR ? BR : q === CO ? null : q; }; if (s.list) { for (const v of [].concat(ev(s.list, sc, s.l))) { r = go(v); if (r === BR) break; if (r) return r; } } else { const a = ev(s.a, sc, s.l), z = ev(s.z, sc, s.l), d = ev(s.st, sc, s.l); if (!d) throw err(s.l, 'The step cannot be 0'); for (let j = 0; d > 0 ? a + j * d <= z + 1e-9 * Math.abs(d) : a + j * d >= z - 1e-9 * Math.abs(d); j++) { r = go(+(a + j * d).toPrecision(14)); if (r === BR) break; if (r) return r; } } break; }
        case 'fn': fns[s.n] = s; break; case 'ret': return { ret: ev(s.e, sc, s.l) }; case 'break': return BR; case 'continue': return CO;
        case 'plot': { const a = ev(s.a, sc, s.l), z = ev(s.z, sc, s.l), E_ = flat(sc); plots.push({ title: s.s, x: s.v, s: [{ p: plotOf(x => { E_[s.v] = x; const v = evalN(s.e, E_); return isR(v) ? v : NaN; }, a, z, 300) }] }); break; }
        case 'solve': { const E_ = flat(sc), f = A(s.q[0], NEG(s.q[1])), g = x => { E_[s.v] = x; const v = safe(() => evalN(f, E_)); return isR(v) ? v : NaN; }; let rs = findRoots(g, -100, 100, 6000); if (!rs.length) for (let j = -12; j < 12 && !rs.length; j++) rs = findRoots(g, 10 ** j, 10 ** (j + 1), 400); if (!rs.length) throw err(s.l, 'No real solution found'); sc[s.v] = rs.reduce((a, b) => Math.abs(b) < Math.abs(a) && b > 0 || a <= 0 && b > 0 ? b : a); sc.ans = rs; out.push(`${s.v} = ${rs.map(v => num(v, 10)).join(', ')}`); break; }
      }
    } return null;
  };
  const prog = block([]); run(prog, G); return { out, plots };
}
const KONST = { c0: 299792458, qe: 1.602176634e-19, kB: 1.380649e-23, hP: 6.62607015e-34, eps0: 8.8541878128e-12, mu0: 1.25663706212e-6, g0: 9.80665, NA: 6.02214076e23, Rg: 8.314462618, me: 9.1093837015e-31, mp: 1.67262192369e-27, sSB: 5.670374419e-8 };
const PROGS = [
  ['Quadratic equation solver', '# Solves a x^2 + b x + c = 0\ninput a = 1 "a"\ninput b = -3 "b"\ninput c = 2 "c"\nD = b^2 - 4 a c\nprint "Discriminant =", D\nif D >= 0\n  print "x1 =", (-b + sqrt(D)) / (2 a)\n  print "x2 =", (-b - sqrt(D)) / (2 a)\nelse\n  print "x1 =", (-b + sqrt(D)) / (2 a)\n  print "The roots are complex"\nend'],
  ['RC charging table', 'input V = 5 "Supply voltage (V)"\ninput R = 10e3 "Resistance (ohm)"\ninput C = 100e-6 "Capacitance (F)"\ntau = R*C\nprint "Time constant =", tau, "s"\nfor k = 0 to 5\n  t = k*tau\n  print "t =", t, " v =", round(V*(1 - e^(-t/tau)), 4)\nend\nplot V*(1 - e^(-x/tau)), x, 0, 5*tau'],
  ['Newton’s method', 'def f(x) = x^3 - 2x - 5\ninput x = 2 "First guess"\nh = 1e-6\nfor k = 1 to 20\n  slope = (f(x + h) - f(x - h)) / (2h)\n  new = x - f(x)/slope\n  print k, new\n  if abs(new - x) < 1e-12\n    break\n  end\n  x = new\nend'],
  ['Nearest E12 resistor', 'input R = 1488 "Resistance you need (ohm)"\nE12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82, 100]\np = 10^(floor(log(R)) - 1)\nbest = 10 p\nfor v in E12\n  if abs(v*p - R) < abs(best - R)\n    best = v*p\n  end\nend\nprint "Use", best, "ohm"\nprint "Error =", round(100(best - R)/R, 2), "%"'],
  ['Prime numbers', 'input n = 50 "Primes up to"\nfor k = 2 to n\n  prime = 1\n  j = 2\n  while j*j <= k and prime == 1\n    if mod(k, j) == 0\n      prime = 0\n    end\n    j += 1\n  end\n  if prime == 1\n    print k\n  end\nend'],
  ['Solve any equation', 'input m = 2 "Mass (kg)"\ng = 9.81\n# terminal speed with drag 0.5 v + 0.1 v^2\nsolve 0.5v + 0.1v^2 = m*g for v\nprint "Terminal speed =", v, "m/s"']
];

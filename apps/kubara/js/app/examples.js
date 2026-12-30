// Example scripts. Each opens as a new file.
const EXAMPLES = [
['diode_dc.m', 'Nonlinear diode DC operating point', 'Modified nodal analysis with a Shockley diode and Newton–Raphson iteration', `% A 5 V source feeds a silicon diode through a 1 kOhm resistor.
% Component rows: [type, node1, node2, value, extra]
% 1=R, 2=current source, 3=voltage source, 4=diode.
% Node 0 is ground. Diode extra is n*Vt in volts.
components = [
    3 1 0 5 0;          % ideal 5 V source, node 1 to ground
    1 1 2 1000 0;       % 1 kOhm resistor, node 1 to node 2
    4 2 0 1e-12 0.02585 % diode: Is and n*Vt
];
solution = kubara_spice_dc(2, components);

fprintf('Converged: %d\\n', solution.converged)
fprintf('Newton iterations: %d\\n', solution.iterations)
fprintf('Supply node: %.6f V\\n', solution.V(2))
fprintf('Diode voltage: %.6f V\\n', solution.V(3))
fprintf('Diode current: %.6f mA\\n', solution.I(3)*1000)
fprintf('Supply current: %.6f mA\\n', -solution.I(1)*1000)

bar([solution.V(2), solution.V(3)])
ylabel('Voltage (V)')
title('Nonlinear DC operating point')
grid on
`],
['kubara_bjt_amplifier.m', 'NPN common-emitter bias and small-signal amplifier', 'Voltage-divider bias estimate followed by hybrid-pi gain and resistance estimates', `% NPN common-emitter amplifier: first estimate its DC bias.
% Values are illustrative, not a manufacturer-qualified transistor model.
Vcc = 12; R1 = 100e3; R2 = 20e3;
Rc = 2.2e3; Re = 1e3; beta = 100; Vbe = 0.70;
bias = kubara_bjt_bias(Vcc,R1,R2,Rc,Re,beta,Vbe,100,0.02585);
fprintf('Operating region code (0=cutoff, 1=active, 2=saturation): %.0f\\n', bias.region_code)
fprintf('Base current: %.3f uA\\n', bias.Ib*1e6)
fprintf('Collector current: %.3f mA\\n', bias.Ic*1e3)
fprintf('Collector-emitter voltage: %.3f V\\n', bias.Vce)
fprintf('Small-signal gm: %.3f mS\\n', bias.gm*1e3)
fprintf('Approximate voltage gain: %.2f\\n', bias.Av_common_emitter)
`],
['kubara_mosfet_bias.m', 'NMOS operating-point laboratory', 'Self-consistent square-law MOSFET bias with source degeneration', `% Enhancement NMOS voltage-divider bias.
% Kp is the long-channel square-law coefficient in A/V^2.
Vdd = 12; Rg1 = 100e3; Rg2 = 100e3;
Rd = 2.2e3; Rs = 1e3; Kp = 2e-3; Vth = 2.5;
mos = kubara_mosfet_bias(Vdd,Rg1,Rg2,Rd,Rs,Kp,Vth,0.01);
fprintf('Operating region code (0=cutoff, 1=triode, 2=saturation): %.0f\\n', mos.region_code)
fprintf('Gate voltage: %.3f V\\n', mos.Vg)
fprintf('Source voltage: %.3f V\\n', mos.Vs)
fprintf('Drain voltage: %.3f V\\n', mos.Vd)
fprintf('Drain current: %.3f mA\\n', mos.Id*1e3)
fprintf('Transconductance: %.3f mS\\n', mos.gm*1e3)
fprintf('VDS: %.3f V; VOV: %.3f V\\n', mos.Vds, mos.Vov)
`],
['kubara_ac_filter.m', 'AC frequency response (RLC MNA)', 'Complex-frequency modified nodal analysis of a passive RC low-pass filter', `% AC sweep of a 1 kOhm / 1 uF RC low-pass network.
% Rows: [type,node1,node2,value,phaseDeg]
% 1=R, 2=AC current source, 3=AC voltage source, 5=C, 6=L.
% Node 0 is ground. The source is 1 V at 0 degrees.
components = [
    3 1 0 1 0;
    1 1 2 1000 0;
    5 2 0 1e-6 0
];
f = logspace(0, 4, 160);
result = kubara_spice_ac(2, components, f);
H = result.node_voltage(:,3);
mag_db = 20*log10(abs(H));
phase_deg = angle(H)*180/pi;
subplot(2,1,1)
semilogx(f, mag_db, 'LineWidth', 2)
grid on
ylabel('Magnitude (dB)')
title('RC low-pass AC response')
subplot(2,1,2)
semilogx(f, phase_deg, 'LineWidth', 2)
grid on
xlabel('Frequency (Hz)')
ylabel('Phase (degrees)')
fprintf('Cutoff estimate: %.2f Hz\\n', 1/(2*pi*1000*1e-6))
`],
['kubara_transient.m', 'Transient circuit analysis (RC/RL)', 'General circuit transient analysis with resistors, independent sources, capacitors, inductors and Shockley diodes using backward Euler integration', `% Series RC step response using the transient MNA engine.
% Rows: [type, node1, node2, value, extra]
% 1=R, 2=current source, 3=voltage source, 4=diode,
% 5=capacitor (F, initial voltage), 6=inductor (H, initial current).
% Node 0 is ground. Here a 1 V source drives 1 kOhm and 1 uF.
components = [
    3 1 0 1 0;
    1 1 2 1000 0;
    5 2 0 1e-6 0
];
result = kubara_spice_tran(2, components, 0.005, 500);
fprintf('Converged: %d\\n', result.converged)
fprintf('Time step: %.3g s\\n', result.time_step)
fprintf('Final capacitor voltage: %.6f V\\n', result.node_voltage(end,3))
fprintf('Final capacitor current: %.6f mA\\n', result.branch_current(end,3)*1000)
plot(result.time, result.node_voltage(:,3), 'LineWidth', 2)
grid on
title('RC step response — backward Euler')
xlabel('Time (s)')
ylabel('Capacitor voltage (V)')
`],
['start.m', 'Start here', 'Vectors, printing and a plot', `% Two waves and where they cross
f = 2;                    % frequency in Hz
t = linspace(0, 1, 400);  % time in seconds
x = sin(2*pi*f*t);
y = cos(2*pi*f*t);

k = find(diff(sign(x - y)) ~= 0);
fprintf('The waves cross %d times:\\n', numel(k))
fprintf('  t = %.3f s\\n', t(k))

plot(t, x, 'b', t, y, 'r--', 'LineWidth', 2)
hold on
plot(t(k), x(k), 'ko', 'MarkerFaceColor', 'orange')
grid on
title('Sine and cosine at 2 Hz')
xlabel('Time (s)')
ylabel('Amplitude')
legend('sin(2{\\pi}ft)', 'cos(2{\\pi}ft)', 'crossing')
`],
['convolution.m', 'Convolution', 'Signals: y = x * h, step by step', `% A pulse through an RC-like system
dt = 0.01;
t = 0:dt:6;
x = heaviside(t) - heaviside(t - 2);   % 2-second pulse
h = exp(-t);                           % impulse response

y = conv(x, h) * dt;     % dt turns the sum into an integral
y = y(1:numel(t));

subplot(3,1,1); area(t, x); title('Input x(t)'); ylim([0 1.2])
subplot(3,1,2); area(t, h, 'r'); title('Impulse response h(t)')
subplot(3,1,3); plot(t, y, 'g', 'LineWidth', 2); grid on
title('Output y(t) = x(t) * h(t)'); xlabel('t (s)')

[peak, k] = max(y);
fprintf('Peak: %.4f at t = %.2f s\\n', peak, t(k))
fprintf('Theory: 1 - exp(-2) = %.4f\\n', 1 - exp(-2))
`],
['fourier.m', 'Fourier series', 'Build a square wave from sines', `% Partial sums of the square wave series
t = linspace(-1, 1, 1000);
sq = square(2*pi*t);
N = [1 3 9 49];

for p = 1:4
    s = zeros(size(t));
    for n = 1:2:N(p)
        s = s + 4/(pi*n) * sin(2*pi*n*t);
    end
    subplot(2, 2, p)
    plot(t, sq, 'k:', t, s, 'b')
    title(sprintf('Up to harmonic %d', N(p)))
    ylim([-1.5 1.5])
    err = sqrt(mean((sq - s).^2));
    fprintf('N = %2d   rms error = %.4f\\n', N(p), err)
end
`],
['spectrum.m', 'Spectrum and filter', 'FFT, noise and a low-pass filter', `% Find a hidden tone, then remove the noise
rng(1)
fs = 1000;                       % samples per second
t = 0:1/fs:1-1/fs;
clean = sin(2*pi*12*t) + 0.5*sin(2*pi*30*t);
x = clean + 0.8*randn(size(t));

X = abs(fft(x)) / numel(x) * 2;
f = (0:numel(x)-1) * fs / numel(x);

[b, a] = butter(4, 45/(fs/2));   % keep below 45 Hz
y = filtfilt(b, a, x);

subplot(2,1,1); stem(f(1:81), X(1:81), 'r'); grid on
title('Spectrum: tones at 12 and 30 Hz'); xlabel('Frequency (Hz)')
subplot(2,1,2); plot(t, x, 'c', t, y, 'b', 'LineWidth', 1.5)
xlim([0 0.5]); title('Noisy and filtered signal'); xlabel('t (s)')
legend('noisy', 'filtered')
`],
['rlc.m', 'RLC circuit', 'Differential equation and step response', `% Series RLC: compare ode45 with the transfer function
R = 20; L = 0.1; C = 100e-6;     % ohm, henry, farad

% State: y(1) = capacitor voltage, y(2) = current
f = @(t, y) [y(2)/C; (1 - R*y(2) - y(1))/L];
[t, y] = ode45(f, [0 0.08], [0; 0]);

H = tf(1, [L*C R*C 1])
[v, tv] = step(H, 0.08);

w0 = 1/sqrt(L*C);
zeta = R/2 * sqrt(C/L);
fprintf('w0 = %.1f rad/s, damping = %.3f\\n', w0, zeta)
fprintf('Highest voltage: %.3f V\\n', max(v))

plot(tv*1000, v, 'b', t*1000, y(:,1), 'ro', 'MarkerSize', 4)
yline(1, '--'); grid on
title('Capacitor voltage after a 1 V step')
xlabel('Time (ms)'); ylabel('Voltage (V)')
legend('transfer function', 'ode45', 'Location', 'southeast')
`],
['bode_rc.m', 'Bode plot', 'RC low-pass filter', `% Cut-off frequency of an RC filter
R = 1e3; C = 1e-6;
H = tf(1, [R*C 1])
wc = 1/(R*C);
fprintf('Cut-off: %.0f rad/s = %.1f Hz\\n', wc, wc/(2*pi))
bode(H)
`],
['dipole.m', 'Electric dipole', 'Potential lines and field arrows', `% Potential and field of two opposite charges
k = 8.99e9; q = 1e-9;
[X, Y] = meshgrid(linspace(-2, 2, 81));
r1 = sqrt((X - 0.5).^2 + Y.^2) + 0.05;
r2 = sqrt((X + 0.5).^2 + Y.^2) + 0.05;
V = k*q*(1./r1 - 1./r2);

h = X(1,2) - X(1,1);
[Vx, Vy] = gradient(V, h);
Ex = -Vx; Ey = -Vy;              % E = -grad V

contour(X, Y, V, -40:4:40)
hold on
s = 5:7:77;                      % fewer arrows
E = sqrt(Ex.^2 + Ey.^2);
quiver(X(s,s), Y(s,s), Ex(s,s)./E(s,s), Ey(s,s)./E(s,s), 'k')
plot(0.5, 0, 'ro', -0.5, 0, 'bo', 'MarkerSize', 12, 'LineWidth', 3)
axis equal
title('Electric dipole'); xlabel('x (m)'); ylabel('y (m)')
fprintf('V at (1, 1) = %.3f V\\n', interp1(Y(:,1), V(:,61), 1))
`],
['motor.m', 'Induction motor', 'Torque against speed', `% Three-phase induction motor, 4 poles, 50 Hz
V = 400/sqrt(3); f = 50; p = 4;
R1 = 0.5; X1 = 1.2; R2 = 0.4; X2 = 1.2;

ns = 120*f/p;                    % synchronous speed, rpm
ws = 2*pi*ns/60;
s = linspace(1, 0.001, 500);     % slip
T = 3/ws * V^2 .* (R2./s) ./ ((R1 + R2./s).^2 + (X1 + X2)^2);
n = ns*(1 - s);

[Tmax, k] = max(T);
fprintf('Synchronous speed: %d rpm\\n', ns)
fprintf('Starting torque:   %.1f N.m\\n', T(1))
fprintf('Maximum torque:    %.1f N.m at %.0f rpm\\n', Tmax, n(k))

plot(n, T, 'b', 'LineWidth', 2.5); hold on
plot(n(k), Tmax, 'ro', 'MarkerFaceColor', 'r')
text(n(k) - 60, Tmax, 'T_{max}', 'HorizontalAlignment', 'right')
grid on; title('Torque-speed curve')
xlabel('Speed (rpm)'); ylabel('Torque (N.m)')
`],
['mesh_currents.m', 'Mesh currents', 'Solve a circuit with A \\ b', `% Three loops: R * I = V
R = [ 15  -5   0
      -5  20 -10
       0 -10  25];
V = [10; 0; -5];

I = R \\ V

fprintf('Check, R*I - V = %.1e\\n', norm(R*I - V))
fprintf('Power from the first source: %.3f W\\n', V(1)*I(1))
bar(I*1000); grid on
title('Loop currents'); xlabel('Loop'); ylabel('Current (mA)')
`],
['surface.m', '3D surface', 'Drag the figure to turn it', `% Ripples on water
[X, Y] = meshgrid(-8:0.4:8);
R = sqrt(X.^2 + Y.^2) + eps;
Z = sin(R) ./ R;
surf(X, Y, Z)
colormap turbo
title('sin(r) / r')
xlabel('x'); ylabel('y'); zlabel('height')
`],
['melody.m', 'Play a melody', 'Sound from sine waves', `% Notes as numbers: 0 is C, 12 is one octave higher
notes = [0 4 7 12 9 7 4 5 2 7 0];
beats = [1 1 1 2 1 1 2 1 1 2 3];
fs = 16000;                      % samples per second
tempo = 0.22;                    % seconds per beat

song = [];
for k = 1:numel(notes)
    f = 261.63 * 2^(notes(k)/12);
    t = 0:1/fs:beats(k)*tempo;
    tone = sin(2*pi*f*t) + 0.4*sin(4*pi*f*t) + 0.15*sin(6*pi*f*t);
    song = [song, tone .* exp(-4*t)];   % fades like a string
end
soundsc(song, fs)

t = (0:numel(song)-1) / fs;
subplot(2,1,1); plot(t, song); title('The whole melody'); xlabel('t (s)')
subplot(2,1,2); plot(t(1:400), song(1:400), 'r'); title('First 25 ms'); xlabel('t (s)')
`],
['wave_animation.m', 'Moving wave', 'Animation with drawnow', `% Two waves that travel in opposite directions
x = linspace(0, 4*pi, 300);
for k = 1:120
    t = k * 0.08;
    a = sin(x - t);
    b = sin(x + t);
    plot(x, a, 'c--', x, b, 'g--', x, a + b, 'r', 'LineWidth', 2)
    axis([0 4*pi -2.2 2.2])
    title('Together they make a standing wave')
    pause(0.03)
end
`],
['kubara_rf.m', 'Transmission line toolbox', 'Reflection coefficient, SWR and input impedance', `% A 50-ohm line terminated by 100 ohms at 100 MHz
line = kubara_tline(50, 100, 100e6, 0.75, 2.25)
fprintf('Wavelength: %.4f m\\n', line.wavelength)
fprintf('Velocity: %.3e m/s\\n', line.phase_velocity)
fprintf('Reflection coefficient: %.4f\\n', line.Gamma)
fprintf('SWR: %.4f\\n', line.SWR)
fprintf('Input impedance: %.3f + j%.3f ohm\\n', real(line.Zin), imag(line.Zin))
`],
['kubara_rlc.m', 'Native RLC solver', 'RK4 time-domain simulation', `% Native Kubara Runge-Kutta simulation
R = 20; L = 0.1; C = 100e-6; V = 1;
[t, vc, current] = kubara_rlc(R, L, C, V, 0.08, 1600);
subplot(2,1,1); plot(t*1000, vc); grid on
title('Capacitor voltage'); xlabel('Time (ms)'); ylabel('Voltage (V)')
subplot(2,1,2); plot(t*1000, current, 'r'); grid on
title('Series current'); xlabel('Time (ms)'); ylabel('Current (A)')
fprintf('Final capacitor voltage: %.5f V\\n', vc(end))
`],
['kubara_spectrum.m', 'Spectrum analysis toolbox', 'Single-sided amplitude spectrum', `% Recover the two tones in a sampled signal
fs = 1000; t = 0:1/fs:1-1/fs;
x = 0.8*sin(2*pi*50*t) + 0.3*sin(2*pi*125*t);
s = kubara_spectrum(x, fs);
plot(s.frequency, s.amplitude); grid on
xlim([0 250]); title('Kubara single-sided amplitude spectrum')
xlabel('Frequency (Hz)'); ylabel('Amplitude')
[pk, ix] = max(s.amplitude(2:end));
fprintf('Largest non-DC bin: %.1f Hz, amplitude %.3f\\n', s.frequency(ix+1), pk)
`],
['kubara_pid.m', 'PID control laboratory', 'Closed-loop response of a simple plant', `% Explore proportional-integral-derivative control
[t, y, u, e] = kubara_pid(2, 1.5, 0.03, 1, 1, 5, 0.005);
plot(t, y, 'b', t, ones(size(t)), 'k--'); grid on
xlabel('Time (s)'); ylabel('Output'); title('PID setpoint tracking')
fprintf('Final output: %.4f\\n', y(end))
`]
];

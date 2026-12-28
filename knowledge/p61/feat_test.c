#include <stdio.h>
#include <math.h>
#include "engine.h"
void metronome_start(void); void metronome_block(float*,int);
void recorder_start(int); void recorder_stop(void); void recorder_play(int);
void recorder_event(int,int,float); void recorder_block(int); int recorder_events(int);
extern struct { int on, bpm, beats, beat; unsigned count, period; float click; } met;
int main(void){
  engine_init();
  /* metronome drift over 10 minutes at 96 bpm */
  metronome_start(); float buf[128]; long samples=0; int beats=0, lastbeat=0;
  while (samples < 600L*SR) { metronome_block(buf,128); samples+=128; }
  printf("period %u samples = %.4f bpm\n", met.period, 60.0*SR/met.period);
  /* recorder round trip */
  recorder_start(0);
  for (int k=0;k<10;k++){ recorder_event(1,60+k,0.5f); recorder_block(128*10); recorder_event(0,60+k,0); recorder_block(128*5);}
  recorder_stop(); printf("recorded %d events\n", recorder_events(0));
  recorder_play(0); int16_t o[256]; int act=0;
  for(int b=0;b<200;b++){ recorder_block(128); engine_render(o,128); if(voices_active()>act)act=voices_active();}
  printf("max voices during playback %d\n",act);
  /* temperaments */
  cfg.temperament=1; cfg.key=0; printf("pure E4 %.2f Hz (equal 329.63)\n", midi_to_hz(64));
  printf("pure G4 %.2f Hz (equal 392.00)\n", midi_to_hz(67));
  return 0;}

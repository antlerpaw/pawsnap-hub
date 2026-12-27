// Aura Monster - original Antler & Paw Labs logic. No copied assets.
export function seeded(seed){let s=seed>>>0||1;return()=>{s=(s*1664525+1013904223)>>>0;return s/4294967296}}
export function makeStairs(count=200,seed=67){
  const rnd=seeded(seed), stairs=[];
  let lane=1;
  for(let i=0;i<count;i++){
    if(i>4 && rnd()<0.62) lane=Math.max(0,Math.min(2,lane+(rnd()<0.5?-1:1)));
    const roll=rnd();
    stairs.push({step:i,lane,
      kind:i<5?'plain':roll<0.10?'cracked':roll<0.19?'aura':roll<0.26?'banana':roll<0.32?'spike':'plain',
      rivalLane:Math.max(0,Math.min(2,lane+(rnd()<0.5?-1:1)))});
  }
  return stairs;
}
export function newGame(seed=67){
  return {seed,step:0,lane:1,aura:50,score:0,combo:0,bestCombo:0,alive:true,
    rivalStep:0,time:0,lastMoveAt:0,message:'Climb. Do not lose the aura.'};
}
// dir -1 left, +1 right, 0 straight up. Correct lane = next stair lane.
export function move(state,stairs,dir,now=0){
  if(!state.alive) return state;
  const next=stairs[state.step+1];
  if(!next){state.alive=false;state.message='Top of the stairs. Aura maxed.';return state}
  const target=Math.max(0,Math.min(2,state.lane+dir));
  const dt=now-state.lastMoveAt;
  state.lastMoveAt=now; state.time=now;
  if(target!==next.lane){
    state.alive=false;state.lane=target;
    state.message='Wrong step. The aura left the chat.';
    return state;
  }
  state.lane=target; state.step++;
  state.combo++; state.bestCombo=Math.max(state.bestCombo,state.combo);
  let gain=10+Math.min(40,state.combo);
  if(dt>0&&dt<420) gain+=8; // fast rhythm bonus
  if(next.kind==='aura'){state.aura=Math.min(100,state.aura+18);gain+=25;state.message='Aura orb. +1000 aura.'}
  else if(next.kind==='cracked'){state.aura-=9;state.message='Cracked step. Aura leaking.'}
  else if(next.kind==='banana'){state.aura-=13;state.combo=0;state.message='Banana. Daniel is laughing.'}
  else if(next.kind==='spike'){state.aura-=16;state.message='Spikes. Aura dented.'}
  else {state.aura=Math.min(100,state.aura+1);state.message=state.combo%20===0?'Aura farming.':state.message}
  state.score+=gain;
  // Rival Daniel climbs at a steady, slightly wobbly pace.
  state.rivalStep=Math.max(0,Math.floor(state.step*0.92+Math.sin(state.step/7)*2));
  if(state.aura<=0){state.aura=0;state.alive=false;state.message='Aura zero. Daniel wins this one.'}
  return state;
}
export function auraRank(score,step){
  if(step>=150) return 'AURA MONSTER';
  if(step>=100) return 'Aura Legend';
  if(step>=60) return 'Aura Farmer';
  if(step>=30) return 'Aura Rising';
  if(step>=10) return 'Warm Aura';
  return 'No Aura Yet';
}
export function aheadOfRival(state){return state.step-state.rivalStep}

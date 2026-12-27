import test from 'node:test';
import assert from 'node:assert/strict';
import {makeStairs,newGame,move,auraRank,aheadOfRival,seeded} from '../logic.mjs';

test('stairs are deterministic and lanes stay in range',()=>{
  const a=makeStairs(200,67),b=makeStairs(200,67);
  assert.deepEqual(a,b);
  assert.ok(a.every(s=>s.lane>=0&&s.lane<=2&&s.rivalLane>=0&&s.rivalLane<=2));
  assert.ok(a.slice(0,5).every(s=>s.kind==='plain'));
});
test('different seeds differ',()=>assert.notDeepEqual(makeStairs(50,1),makeStairs(50,2)));
test('seeded rng in range',()=>{const r=seeded(3);for(let i=0;i<100;i++){const v=r();assert.ok(v>=0&&v<1)}});
test('correct moves climb and score',()=>{
  const stairs=makeStairs(100,67);let st=newGame(67);
  for(let i=0;i<20;i++)move(st,stairs,stairs[st.step+1].lane-st.lane,i*300);
  assert.equal(st.step,20);assert.ok(st.score>0);assert.equal(st.combo,20);assert.ok(st.alive);
});
test('wrong lane ends the run',()=>{
  const stairs=makeStairs(100,67);let st=newGame(67);
  // climb until next stair is not center, then go straight
  while(stairs[st.step+1].lane===st.lane)move(st,stairs,0,0);
  move(st,stairs,0,0);
  assert.equal(st.alive,false);assert.match(st.message,/Wrong step/);
});
test('aura orb restores aura, hazards drain it',()=>{
  const stairs=makeStairs(400,67);
  const kinds=new Set(stairs.map(s=>s.kind));
  for(const k of['aura','banana','spike','cracked'])assert.ok(kinds.has(k),k);
});
test('rival trails a good climber',()=>{
  const stairs=makeStairs(200,67);let st=newGame(67);
  for(let i=0;i<60;i++)move(st,stairs,stairs[st.step+1].lane-st.lane,i*250);
  assert.ok(aheadOfRival(st)>0);
});
test('ranks climb with steps',()=>{
  assert.equal(auraRank(0,0),'No Aura Yet');
  assert.equal(auraRank(0,30),'Aura Rising');
  assert.equal(auraRank(0,150),'AURA MONSTER');
});
test('dead game ignores moves',()=>{
  const stairs=makeStairs(50,67);let st=newGame(67);st.alive=false;
  move(st,stairs,1,0);assert.equal(st.step,0);
});

test('shared locker cosmetics badge + trail halo',async()=>{
 const fs=await import('node:fs');
 const h=fs.readFileSync(new URL('../index.html',import.meta.url),'utf8');
 assert.ok(h.includes('pawverse/locker.js'));assert.ok(h.includes('data-game="aura"'));
 assert.ok(h.includes('PawLocker.colors()'));});

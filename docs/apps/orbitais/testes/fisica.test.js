// Confere os 55 orbitais contra os valores exatos.
// Rode nesta pasta com: node --test testes/fisica.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const { orbital, sample, psi, NMAX } = require('../js/fisica.js');

const todos = [];
for (let n = 1; n <= NMAX; n++)
  for (let l = 0; l < n; l++)
    for (let m = -l; m <= l; m++) todos.push(orbital(n, l, m));

// gerador com semente fixa, para o teste dar sempre o mesmo resultado
function semente(s) {
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

test('são 55 orbitais até n = 5', () => assert.equal(todos.length, 55));

test('normalização: ∫ r²R² dr = 1', () => {
  for (const o of todos) assert.ok(Math.abs(o.norm - 1) < 1e-6, o.id);
});

test('raio médio = [3n² − l(l+1)] / 2', () => {
  for (const o of todos) assert.ok(Math.abs(o.mean - (3 * o.n ** 2 - o.l * (o.l + 1)) / 2) < 1e-5, o.id);
});

test('nós radiais = n − l − 1', () => {
  for (const o of todos) assert.equal(o.nodes.length, o.n - o.l - 1, o.id);
});

test('raio mais provável = n² quando l = n − 1', () => {
  for (const o of todos.filter((o) => o.l === o.n - 1)) assert.ok(Math.abs(o.rmp - o.n ** 2) < 1e-3, o.id);
});

test('a superfície de p% guarda p% das posições sorteadas', () => {
  const N = 20000;
  todos.forEach((o, i) => {
    const rnd = semente(i + 1);
    const cortes = [0.5, 0.9].map((p) => ({ p, d: o.level(p).d, dentro: 0 }));
    for (let k = 0; k < N; k++) {
      const d = psi(o, ...sample(o, rnd)) ** 2;
      for (const c of cortes) if (d >= c.d) c.dentro++;
    }
    for (const c of cortes) assert.ok(Math.abs(c.dentro / N - c.p) < 0.02, `${o.id}: ${c.dentro / N}, esperado ${c.p}`);
  });
});

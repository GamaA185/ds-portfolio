# Orbitais do hidrogênio

Laboratório 3D dos orbitais do átomo de hidrogênio, de n = 1 a 5 (55 orbitais), calculados pela solução exata da equação de Schrödinger. Roda no navegador, sem instalação e sem engine: a placa de vídeo avalia a função de onda em cada pixel.

**Abrir:** https://gamaa185.github.io/ds-portfolio/apps/orbitais/

## O que tem

- **Explorar:** superfície de 10 a 95% de probabilidade, nuvem de |ψ|² e medições ponto a ponto; corte, nós, escala fixa e foto em 4K.
- **Roteiro:** seis paradas, de "o elétron não orbita" até por que o tamanho cresce com n².
- **Jogo:** adivinhar o orbital com o menor número de medições.

## Como funciona

Em unidades atômicas, com o núcleo fixo e sem spin:

$$\psi_{nlm}(r,\theta,\varphi) = R_{nl}(r)\,Y_{lm}(\theta,\varphi), \qquad E_n = -\frac{1}{2n^2}$$

R usa os polinômios de Laguerre associados, e Y são os harmônicos esféricos reais. A superfície é o conjunto de pontos em que |ψ|² vale o corte que guarda a probabilidade escolhida.

| Arquivo | Conteúdo |
| :-- | :-- |
| `js/fisica.js` | função de onda, níveis de probabilidade e sorteio de posições |
| `js/shaders.js` | traçado de raios em GLSL (WebGL 2) |
| `js/app.js` | cena, controles, roteiro e jogo |
| `testes/fisica.test.js` | conferência contra os valores exatos |

## Rodar e testar

Abra `index.html` no navegador. Para os testes, com Node 20 ou mais novo, nesta pasta:

```bash
node --test testes/fisica.test.js
```

Os testes conferem, nos 55 orbitais, normalização, raio médio, número de nós radiais, raio mais provável (quando l = n − 1) e a probabilidade guardada pelas superfícies de 50% e 90%.

Precisa de um navegador com WebGL 2 e aceleração por hardware ligada.

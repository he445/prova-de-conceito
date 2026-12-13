# Implantação

| Ambiente | Onde | Dados |
| --- | --- | --- |
| PoC / demonstração | Um contêiner num serviço de nuvem (Render, Fly.io, Railway ou Cloud Run) | Só sintéticos ou públicos; apagados em 24 h |
| Piloto | O mesmo contêiner num servidor ou VM da rede interna, aprovado pela TI | Lotes reais, sem sair da empresa |

A imagem tem **o motor e a interface na mesma origem** e um **lote de demonstração**
pronto (ADR-0010): um endereço só, que abre no celular sem CORS nem configuração da
interface.

```bash
docker build -f deploy/Dockerfile -t qa-digitalizacao .
docker run -p 8000:8000 -v qa-data:/data qa-digitalizacao
# http://localhost:8000
```

## Render (um serviço só)

A configuração está em `render.yaml` (Blueprint: **New → Blueprint** cria o serviço com
ela). Criado à mão, os mesmos valores:

1. **New → Web Service**, repositório deste projeto, runtime **Docker**.
2. **Dockerfile Path:** `./deploy/Dockerfile` · **Docker Build Context:** `.` (a raiz).
3. **Health Check Path:** `/health`.
4. Variáveis de ambiente: nenhuma é obrigatória para a demonstração. A porta vem de
   `PORT` (o Render define) e a imagem já traz `QA_WORKERS=1`, `QA_UI_DIR` e `QA_DEMO_DIR`.
5. Abra o endereço do serviço no celular. Na primeira abertura depois de um tempo parado,
   o plano gratuito acorda o motor (até ~1 minuto): a tela mostra "Acordando o motor de
   análise…" e segue sozinha.

Para exigir token (app definitivo ou piloto), defina `QA_API_TOKEN`: a interface passa a
pedir o token além do nome.

A imagem leva os modelos (orientação e leitura da numeração). Analisando o lote de
demonstração com `QA_WORKERS=1`, o motor fica em cerca de 190 MB no pico (123 MB sem
modelos): cabe no plano gratuito.

### Site pronto ao abrir (sem esperar o motor acordar)

O plano gratuito dorme depois de 15 minutos sem pedido. O workflow
`.github/workflows/manter-acordado.yml` chama `/health` a cada 10 minutos para ele não
dormir. Para ligar, crie a variável do repositório **`RENDER_URL`** (Settings > Secrets
and variables > Actions > Variables) com o endereço do serviço, por exemplo
`https://qa-motor.onrender.com`. Observações:

- o GitHub roda agendamentos só no branch padrão e pode atrasar alguns minutos;
- ligado o tempo todo, o serviço usa cerca de 744 das 750 horas gratuitas do mês do
  Render: outro serviço gratuito na mesma conta faz faltar horas;
- sem atividade no repositório por 60 dias, o GitHub pausa o agendamento.

### Qual branch é publicado

O Render e a Vercel publicam o branch que foi escolhido em cada painel (no Render,
**Settings → Build & Deploy → Branch**; na Vercel, **Settings → Git → Production
Branch**). Os dois devem apontar para o branch principal do repositório.

### Erros comuns que davam "Failed to fetch"

| Sintoma | Causa | Como fica agora |
| --- | --- | --- |
| Nada carrega em outro aparelho | `QA_CORS_ORIGINS` com barra no fim | Origem normalizada; e com a interface na mesma origem não há CORS |
| Token errado vira "falha de rede" | 401 sem cabeçalho CORS | CORS em toda resposta, inclusive 401 e 500 |
| Primeira chamada do dia falha | Motor dormindo no plano gratuito | A interface espera o motor acordar |
| Motor cai no meio da análise | Um processo por núcleo da máquina estoura 512 MB | `QA_WORKERS=1` na imagem |
| Um celular específico não conecta | Endereço antigo gravado no aparelho | Endereço da publicação sempre vale; botão "Usar o endereço padrão" |

## Interface na Vercel e motor no Render

Para publicar a interface noutro lugar (Vercel, Netlify, Render Static Site). Na Vercel:
**Root Directory** `ui`, framework Vite, comando `npm run build`, saída `dist`, e a
variável `VITE_API_URL` com o endereço do motor no Render. Em linha de comando:

```bash
cd ui && VITE_API_URL=https://qa-motor.onrender.com npm run build   # publique ui/dist/
```

e no motor `QA_CORS_ORIGINS=https://endereco-da-interface` (a barra no fim é tolerada).
Variáveis em [Instalar e rodar](../tutoriais/instalar.md).

## Plano

O plano gratuito (512 MB, CPU compartilhada) roda a demonstração de 33 páginas A5. Para
lotes A4 de 300 dpi ou análise mais rápida, use 2 a 4 GB de RAM e suba
`QA_WORKERS` para o número de núcleos dedicados.

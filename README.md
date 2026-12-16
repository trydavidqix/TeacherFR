# 🇨🇭 Romandie

Aulas particulares de francês da Suíça romanda para David, com explicações em português do Brasil. O próprio Codex conduz a conversa. Um servidor MCP deste projeto cuida da voz, da memória e das revisões.

## Primeira aula no Nitro

No Windows 10 ou 11 x64, use o PowerShell com Git, acesso ao repositório privado e o Codex local. Se o computador já tem Python 3 ou [uv](https://docs.astral.sh/uv/), basta executar estes três comandos na pasta onde quer guardar o projeto.

```powershell
git clone https://github.com/trydavidqix/TeacherFR-.git
cd TeacherFR-
.\Instalar.cmd
```

Se faltar tanto Python quanto uv, execute `winget install --id astral-sh.uv --exact` uma vez e reabra o PowerShell.

O instalador usa o uv existente ou instala uma cópia local com pip e verificação SHA-256. Ele prepara Python 3.12, sincroniza as dependências de `uv.lock` na pasta `.venv`, roda os testes com dados temporários e configura o MCP deste projeto. A primeira instalação precisa de internet para baixar as dependências e o Whisper multilíngue. Para estudar por texto sem baixar o modelo, use `.\Instalar.cmd --sem-modelo`.

1. Para conferir o áudio, rode `.\Testar-voz.cmd`. Enter testa as três vozes com frases de exemplo. Digite LOCAL para usar somente o sintetizador do Windows. Para testar o microfone, digite S e fale após o sinal.
2. Abra a pasta `TeacherFR-` no **Codex local para Windows** e confirme a confiança no projeto após revisar os arquivos. Se a pasta já estava aberta, reabra e crie uma nova conversa. Use execução nativa do Windows para acessar o microfone.
3. Envie **“Começar aula por voz com Ariane. Sou iniciante. Vamos de Genebra a Lausanne.”** Responda em francês depois do sinal. Para estudar digitando, envie **“Começar aula por texto”**.

Na primeira aula, você chega ao guichê de Genève-Cornavin. Tente pedir uma passagem, confirmar o destino e descobrir de onde sai o trem. O professor ajusta a dificuldade pela sua resposta. Sem histórico, A1 é apenas o ponto de partida.

| O que você quer | O que escrever no Codex |
|---|---|
| Treinar uma entrevista | Começar aula de entrevista em Genebra com Fabrice. |
| Praticar tecnologia | Faça uma simulação de reunião sobre um bug em produção. |
| Evitar o Edge | Começar aula por voz local, sem Edge. |
| Treinar compreensão | Faça um ditado com Ariane. Espere minha resposta antes de mostrar o texto. |
| Parar e voltar depois | Pausar aula. / Continuar aula. |
| Finalizar e salvar | Encerrar aula e montar o plano de amanhã. |
| Consultar a memória | Meu progresso. Quais palavras esqueci e o que vence hoje? |

## Atualizar sem perder as aulas

Feche a sessão do projeto no Codex. Dentro de `TeacherFR-`, rode `.\Atualizar.cmd` no PowerShell. O script faz `git pull --ff-only` e executa novamente o instalador. Se o Git detectar históricos divergentes, a atualização para sem forçar a troca de branch. A memória e os backups ficam fora do Git em `data/`. Continue usando o mesmo clone.

## Especialista em francês suíço

O agente de projeto [teacher_fr](.codex/agents/teacher_fr.toml) usa `gpt-6.3-astra` com esforço `high`. O [perfil](teacher_fr.json) traz quatro situações de prática. A configuração do agente não muda o modelo da conversa principal. Para usar o mesmo modelo na aula, selecione GPT-6.3 Astra e High no Codex.

Abra uma nova conversa no projeto confiável e experimente “Use o subagente teacher_fr para preparar um exercício de compra de passagem em Genebra, sem microfone nem gravação de progresso”. Para praticar, peça “Começar aula por voz local”. O professor usa a memória e o áudio do Romandie já instalado.

## Como a aula funciona

```mermaid
flowchart TD
    A["David"] -->|fala após o sinal| M["MCP local · ouvir"]
    M --> W["Whisper base · CPU"]
    W -->|transcrição| C["Codex · AGENTS.md"]
    A -->|texto| C
    C --> P["Cenários da Romandie · A1 a C2"]
    P --> C
    C <-->|ferramentas MCP| D["SQLite · FSRS · backups"]
    C -->|frase a ler| F["MCP local · falar"]
    F -->|online| E["Edge-TTS · Ariane, Fabrice ou Francisca"]
    F -->|modo local ou falha| S["Vozes instaladas no Windows"]
    E --> A
    S --> A
    C -->|resposta escrita| A
```

| Minutos previstos | Prática |
|---|---|
| 0–3 | Conversa espontânea e sondagem inicial |
| 3–8 | Recuperação de erros e cartões vencidos |
| 8–13 | Três expressões em contexto |
| 13–20 | Simulação com imprevisto |
| 20–25 | Escuta, repetição e articulação |
| 25–28 | Teste em situação nova, sem pistas |
| 28–30 | Balanço, agendamento e plano da próxima aula |

Os tempos orientam o professor. Não há cronômetro rígido. Os nove cenários de [curso.py](curso.py) cobrem trem, aluguel, entrevista, software, mercado, restaurante, academia, vlog e conversa entre amigos. São exercícios originais inspirados nas situações cotidianas do [fide](https://fide-info.ch/fr/) e nos níveis do [CEFR](https://www.coe.int/en/web/common-european-framework-reference-languages). A estimativa de nível não equivale a uma certificação.

### Memória e privacidade

- `data/romandie.sqlite3` guarda uma aula em andamento, histórico, nível, erros por categoria, vocabulário, notas e respostas de compreensão oral. O [FSRS](https://github.com/open-spaced-repetition/py-fsrs) calcula os intervalos com retenção alvo de 90%. Uma palavra apresentada só recebe nota depois de uma tentativa. As datas persistidas usam UTC. A fila aparece ao abrir a aula, sem notificações externas.
- Ao encerrar, uma cópia consistente vai para `data/backups/`. Para restaurar, feche o Codex, guarde uma cópia da pasta `data` em outro local, renomeie o banco atual e copie o backup desejado como `data/romandie.sqlite3`. Preserve essa pasta ao atualizar ou trocar de máquina. Os backups locais não protegem contra perda do disco.
- O Git ignora banco, backups, áudios, ambiente e configuração local. Os arquivos de memória não são criptografados pelo projeto. Proteja a conta do Windows e evite pastas compartilhadas.
- O áudio captado fica em memória e o Whisper roda no computador. A transcrição e os dados consultados pelas ferramentas entram na conversa do Codex. O Edge recebe o texto a sintetizar. Use voz local para evitar esse envio. O Codex ainda precisa de conexão e está sujeito aos limites da sua conta.
- A voz local pode ter outra variedade de francês ou português. Se não houver voz disponível, a aula continua por texto. Uma transcrição correta não prova pronúncia correta. Não há análise acústica de fonemas.

### Se algo falhar

| Sintoma | Como resolver |
|---|---|
| MCP ausente | Verifique se abriu a pasta que contém AGENTS.md e confiou nela. Reexecute Instalar.cmd após mover a pasta. Abra outra conversa. Na CLI, confira `codex mcp list` dentro da pasta. |
| Áudio silencioso | Confira os dispositivos padrão em Sistema → Som e a permissão para aplicativos da área de trabalho em Privacidade e segurança → Microfone. Rode Testar-voz.cmd. |
| Edge indisponível | Tente o modo LOCAL. Instale vozes em francês e português compatíveis com SAPI no Windows. O diagnóstico mostra o motor que realmente tocou. |
| Whisper pendente | Confira a conexão com huggingface.co e execute o instalador novamente. Em caso de erro de DLL, verifique o Microsoft Visual C++ Redistributable x64. |
| Apenas texto | O professor pode usar a CLI abaixo se o MCP não carregar. Sem a instalação, é possível conversar pelo AGENTS.md, sem persistência automática. |

### Verificação e desenvolvimento

No PowerShell dentro da pasta, os dois primeiros comandos consultam o progresso e criam um backup. O último roda os testes em pastas temporárias.

```powershell
.\.venv\Scripts\python.exe aula.py progresso
.\.venv\Scripts\python.exe aula.py backup
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A CLI aceita os nomes e campos definidos em [memoria.py](memoria.py). Por exemplo, `aula.py iniciar cenario=trem` abre uma aula real e `aula.py marcar_etapa aula=1 etapa=3 "ponto=Praticar la voie"` salva uma etapa para a aula de ID 1. Use o ID devolvido na abertura.

Para desenvolvimento com [uv](https://docs.astral.sh/uv/), use `uv sync --locked`, depois `uv run python preparar.py --sem-modelo` e `uv run python -m unittest discover -s tests -v`. O instalador escreve apenas a seção gerenciada em `.codex/config.toml`, com caminhos absolutos locais. O servidor usa stdio, sem abrir porta. A integração de voz é própria, com [faster-whisper](https://github.com/SYSTRAN/faster-whisper) e [edge-tts](https://github.com/rany2/edge-tts). Em Linux o sounddevice também precisa de PortAudio. A voz de reserva usa o Windows PowerShell e System.Speech.

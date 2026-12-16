# 🇨🇭 Romandie

Aulas particulares de francês da Suíça romanda para David, com explicações em português do Brasil. O próprio Codex conduz a conversa. Um servidor MCP deste projeto cuida da voz, da memória e das revisões.

## Instalar no Nitro

No Windows 10 ou 11 x64, abra o PowerShell com Git, acesso ao repositório privado e o Codex local. Use Python 3 ou [uv](https://docs.astral.sh/uv/). Se faltarem ambos, rode `winget install --id astral-sh.uv --exact` uma vez e reabra o terminal.

### Primeira instalação

```powershell
git clone https://github.com/trydavidqix/TeacherFR-.git
cd TeacherFR-
.\Instalar.cmd --acustica --voz-local
.\Diagnostico.cmd
.\Testar-voz.cmd
```

### Se você já tem o repositório

Feche a sessão do projeto no Codex. Use o mesmo clone para preservar `data/`. Execute na pasta `TeacherFR-`.

```powershell
.\Atualizar.cmd --acustica --voz-local
.\Diagnostico.cmd --online
.\Testar-voz.cmd
```

O atualizador tenta criar um backup antes de `git pull --ff-only` quando encontra o ambiente e o banco. Se os históricos divergirem, o Git interrompe a atualização. A primeira abertura do esquema antigo também cria uma cópia antes de adicionar tabelas. Se estiver atualizando a partir do instalador antigo, a proteção antes do pull só está disponível a partir desta versão.

| Comando ou opção | Resultado |
|---|---|
| `.\Instalar.cmd` | Prepara Python 3.12, dependências de `uv.lock`, testes temporários, MCP do projeto e Whisper base multilíngue. |
| `--acustica` | Acrescenta PyTorch CPU, Praat e o modelo fonético francês. Uso pessoal não comercial. |
| `--voz-local` | Acrescenta vozes Piper em fr-FR e pt-BR. Pode ser combinado com a acústica. |
| `--sem-modelo` | Pula o download de modelos para estudar por texto. |
| `.\Diagnostico.cmd` | Verifica instalação, arquivos, perfil, SQLite, modelos e dispositivos. Não abre o microfone. `--online` consulta também o catálogo do Edge. |
| `.\Testar-voz.cmd` | Testa as três vozes com frases fixas. Digite LOCAL para evitar o Edge. Somente S autoriza a captura de oito segundos. |
| `.\Praticar.cmd` | Abre uma conversa por texto pela CLI do Codex. Também é possível abrir a pasta no aplicativo. |

A primeira instalação requer internet e espaço para as dependências e os modelos. Os computadores sem uv usam uma cópia local instalada com pip e verificação SHA-256. Os extras selecionados ficam em `.bootstrap/` para as próximas sincronizações. Para repetir um download que falhou, informe a opção de novo. O instalador escreve em `.codex/config.toml` dentro deste projeto. Se mover a pasta, execute-o novamente.

O diagnóstico mostra **OK** quando uma verificação passou, **AVISO** para recurso opcional ou pendente e **ERRO** para falha de configuração essencial. A detecção de um dispositivo ou voz não comprova gravação nem reprodução. No Nitro, confirme o microfone, o alto-falante e a autorização em Privacidade e segurança → Microfone.

## Primeira aula

Abra `TeacherFR-` no Codex local em Windows nativo, revise os arquivos e confirme a confiança no projeto. Reabra a pasta após a instalação e comece uma nova conversa. Experimente **“Faça um nivelamento de 15 minutos por voz com Ariane. Explique em português brasileiro.”** Para estudar digitando, envie **“Começar aula por texto”**. O microfone é usado por turnos autorizados, com sinal no Windows.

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

## Especialista e conversa principal

O [especialista teacher_fr](.codex/agents/teacher_fr.toml) está configurado com `gpt-6.3-astra` e esforço `high`. O [AGENTS.md](AGENTS.md) orienta a conversa principal a delegar o planejamento automaticamente na abertura e, se necessário, pedir uma adaptação após dificuldade persistente. O MCP reserva cada motivo uma vez por aula. A conversa principal guarda o parecer e controla microfone, reprodução, FSRS e histórico. A separação de papéis depende das instruções do Codex, pois [subagentes](https://developers.openai.com/codex/subagents/) herdam as permissões e os servidores MCP da conversa principal.

Somente o cliente Codex pode iniciar o subagente. A disponibilidade do modelo e da delegação depende da versão e da conta. O diagnóstico confere a configuração, sem confirmar o acesso. Na ausência do especialista, o plano local continua com o [perfil dos nove cenários](teacher_fr.json). A conversa principal deve informar quando utilizar essa alternativa.

## Aulas personalizadas

- Escolha 5, 15, 30, 45 ou 60 minutos. As sete etapas são proporcionais à duração. Peça nivelamento, conversação livre ou revisão dos últimos sete dias. A agenda orienta o ritmo, sem impor um cronômetro.
- A aula mantém a pergunta pendente, a variante, o turno, o placar e a orientação salvos. A retomada parte do último registro confirmado. Aulas anteriores à atualização só poderão recuperar os campos que já existiam.
- O professor registra tarefas de compreensão oral, expressão oral, pronúncia, gramática, vocabulário, fluência, leitura e escrita. O planejamento prioriza a menor taxa de acerto entre as habilidades observadas com dificuldade, nas últimas dez tarefas de cada uma. Considera também cartões vencidos e erros recorrentes. Ausência de observação não é nota zero. Acertos integrais em dois contextos podem motivar uma sondagem, sem promoção automática.
- Os cenários alternam exercícios de recuperação ativa, ditado, simulação, imitação simultânea, pares mínimos e conversa livre. Para David incluem entrevistas, desenvolvimento, IA, reuniões, patrocínios, análises de tecnologia, vlogs, academia, viagens, moradia, CS2 e Fortnite.
- Pratique septante e nonante. Para 80, huitante é comum em Vaud, Friburgo e Valais, enquanto quatre-vingts é corrente em Genebra e Neuchâtel. As duas variantes são aceitas. Compare déjeuner, dîner e souper com o uso francês e pratique régie e ça joue em contexto.

### Comandos naturais

“Repete”, “Mais devagar”, “Traduz”, “Explica em português”, “Fala apenas em francês”, “Corrige minha pronúncia”, “Sem legenda”, “Pausar”, “Continuar” e “Encerrar aula” podem ser digitados ou usados no turno de escuta. Em caso de dúvida sobre uma palavra curta, use texto. A ferramenta `interromper` solicita a parada do áudio no mesmo servidor. O sistema não mantém um microfone aberto durante a reprodução. Para retomar por voz em outra conversa, peça voz novamente.

### Pronúncia com evidência acústica

Peça **“Corrige minha pronúncia de la rue e la roue. Quero duas tentativas por voz.”** O áudio fica em memória. Ao salvar a análise, o projeto guarda a referência e métricas, incluindo a hipótese IPA, sem o sinal bruto. A comparação usa somente tentativas da mesma frase. Um ritmo maior ou uma entonação diferente não indicam melhora por si sós.

O VAD estima pausas e duração. O Praat mede frequência fundamental e variação final de entonação quando há trechos sonoros suficientes. O wav2vec2 francês gera uma hipótese fonética independente do Whisper. O alinhamento CTC por Viterbi compara essa hipótese com frases de referência revisadas em [pronuncia.py](pronuncia.py). Os instantes indicam picos aproximados, não fronteiras fonéticas exatas. Para frases livres, pode haver somente pistas descritivas. Com baixa evidência, a aula continua sem nota de fonema. Use blocos de até 12 segundos.

Pratique tu/tout e rue/roue, bon pain, un train, les amis, une erreur, le sport e le thé/le lait. Os exercícios abordam /y/ e /u/, nasais, /ʁ/, liaison, enchaînement, finais e /e/–/ɛ/. O modelo é de francês geral. Não identifica sotaques cantonais nem valida clinicamente a pronúncia.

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
    F -->|modo local ou falha| S["Vozes do Windows ou Piper"]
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
- O áudio captado fica em memória e o Whisper roda no computador. A transcrição e os dados consultados pelas ferramentas entram na conversa do Codex. No modo online o Edge recebe o texto a sintetizar. Use voz local para evitar esse envio. O Codex ainda precisa de conexão e está sujeito aos limites da sua conta.
- Ariane e Fabrice usam fr-CH. Francisca usa pt-BR. Após uma falha, o servidor espera 45 segundos antes de tentar a mesma voz do Edge novamente. Nesse intervalo usa a alternativa local. A voz local pode ter outra variedade de francês ou português. Se não houver voz disponível, a aula continua por texto. Uma transcrição correta não prova pronúncia correta. A análise acústica requer o extra opcional.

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

Para desenvolvimento com [uv](https://docs.astral.sh/uv/), use `uv sync --locked`, depois `uv run python preparar.py --sem-modelo` e `uv run python -m unittest discover -s tests -v`. O instalador usa caminhos absolutos locais e habilita agentes se a seção ainda não existir. O servidor usa stdio, sem abrir porta. A integração de voz é própria, com [faster-whisper](https://github.com/SYSTRAN/faster-whisper) e [edge-tts](https://github.com/rany2/edge-tts). Em Linux o sounddevice também precisa de PortAudio. A reserva usa System.Speech pelo Windows PowerShell e, se necessário, Piper. O modo local não envia frases ao Edge.


## Reprodução dos testes e referências

A suíte convencional usa dados temporários. Para repetir o ensaio de voz sem microfone, faça a preparação com internet e depois rode o teste. Este bloqueia conexões de socket durante a síntese, a transcrição e a análise. A sonda opcional do Edge usa apenas frases públicas fixas e verifica se houve áudio decodificável. Falhas externas geram aviso.

```powershell
uv sync --locked --extra acustica --extra voz-local
.\.venv\Scripts\python.exe -m tests.audio_real --baixar
.\.venv\Scripts\python.exe -m tests.audio_real
.\.venv\Scripts\python.exe -m tests.edge_online
```

- [Guia oficial fide de planejamento por cenários](https://fide-info.ch/doc/567/fideFR_GuidePlanificationCours.pdf) e [escala de controle fonológico do Conselho da Europa](https://rm.coe.int/the-new-scalefor-phonological-control-piccardo-/1680788b29). A avaliação prioriza a inteligibilidade e a realização da tarefa.
- [Cnam-LMSSC, wav2vec2-french-phonemizer-v2](https://huggingface.co/Cnam-LMSSC/wav2vec2-french-phonemizer-v2), licença CC BY-NC 4.0, revisão fixada no código. [Fundamentos do alinhamento CTC](https://docs.pytorch.org/audio/stable/tutorials/forced_alignment_tutorial.html).
- [Piper](https://github.com/OHF-Voice/piper1-gpl), [SIWIS francês](https://huggingface.co/rhasspy/piper-voices/blob/main/fr/fr_FR/siwis/medium/MODEL_CARD) e [Faber português do Brasil](https://huggingface.co/rhasspy/piper-voices/blob/main/pt/pt_BR/faber/medium/MODEL_CARD). As fichas citam os conjuntos SIWIS da Universidade de Edimburgo, CC BY 4.0, e OHF-Voice, CC0. Os pesos são baixados dos fornecedores.

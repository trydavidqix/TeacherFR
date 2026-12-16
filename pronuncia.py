"""Evidência acústica local, independente do texto reconhecido pelo Whisper."""

import json
import re
from functools import lru_cache
from itertools import groupby, pairwise
from pathlib import Path

import numpy as np

MODELO = "Cnam-LMSSC/wav2vec2-french-phonemizer-v2"
REVISAO = "3f8280323ae80391119991e4937b4503dc3f056d"
TAXA = 16000
# IPA amplo. Não é uma norma de sotaque. | é o separador do modelo.
BIBLIOTECA = json.loads(
    Path(__file__).with_name("fonetica.json").read_text(encoding="utf-8")
)
REFERENCIAS = {k: v["ipa"] for k, v in BIBLIOTECA.items()}


def exercicio(som: str, rodada: int = 0) -> dict[str, object]:
    """Selecione uma referência para shadowing ou um par mínimo sem ativar o microfone."""
    itens = [s for s, v in BIBLIOTECA.items() if v["som"] == som]
    if not itens:
        return {"sons": sorted({v["som"] for v in BIBLIOTECA.values()})}
    frase = itens[rodada % len(itens)]
    return {"referencia": frase, **BIBLIOTECA[frase]}


def chave(texto):
    return " ".join(re.sub(r"[^\w' ]", " ", texto.lower().replace("’", "'")).split())


def pasta_modelo(baixar=False):
    from huggingface_hub import snapshot_download

    return Path(
        snapshot_download(
            MODELO,
            revision=REVISAO,
            local_files_only=not baixar,
            allow_patterns=[
                "config.json",
                "vocab.json",
                "model.safetensors",
                "preprocessor_config.json",
            ],
        )
    )


@lru_cache(maxsize=1)
def modelo():
    import torch
    from transformers import Wav2Vec2ForCTC

    pasta = pasta_modelo()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    rede = Wav2Vec2ForCTC.from_pretrained(
        pasta, local_files_only=True, use_safetensors=True
    ).eval()
    vocab = json.loads((pasta / "vocab.json").read_text(encoding="utf-8"))
    if rede.config.pad_token_id != vocab["[PAD]"]:
        raise ValueError("Vocabulário diferente do modelo.")
    return rede, vocab


def emissoes(audio):
    import torch

    rede, vocab = modelo()
    with torch.inference_mode():
        sinal = torch.from_numpy(
            ((audio - audio.mean()) / max(float(audio.std()), 1e-6)).astype("float32")
        )
        logp = rede(sinal[None]).logits[0].log_softmax(-1).numpy()
    return logp, vocab


def alinhar(logp, alvo, branco):
    """Viterbi CTC. Rótulos repetidos exigem um branco intermediário."""
    if not alvo or len(logp) < len(alvo):
        return None
    ids = np.full(2 * len(alvo) + 1, branco, dtype=int)
    ids[1::2] = alvo
    salto = np.zeros(len(ids), bool)
    salto[3::2] = np.diff(alvo) != 0
    anterior = np.full(len(ids), -np.inf)
    anterior[0] = 0
    origem = np.zeros((len(logp), len(ids)), dtype=np.int8)
    for t, frame in enumerate(logp):
        opcoes = np.stack(
            (
                anterior,
                np.r_[-np.inf, anterior[:-1]],
                np.where(salto, np.roll(anterior, 2), -np.inf),
            )
        )
        origem[t] = opcoes.argmax(0)
        anterior = opcoes.max(0) + frame[ids]
    estado = len(ids) - 2 + int(anterior[-1] > anterior[-2])
    if not np.isfinite(anterior[estado]):
        return None
    trilha = np.empty(len(logp), int)
    for t in reversed(range(len(logp))):
        trilha[t] = estado
        estado -= int(origem[t, estado])
    return [np.flatnonzero(trilha == s) for s in range(1, len(ids), 2)]


def fonetica(audio, referencia):
    logp, vocab = emissoes(audio)
    branco = vocab["[PAD]"]
    inverso = {i: s for s, i in vocab.items() if not s.startswith("[")}
    livre = "".join(
        inverso.get(i, "?") for i, _ in groupby(logp.argmax(1)) if i != branco
    )
    opcoes = REFERENCIAS.get(chave(referencia), [])
    info = {
        "ipa_estimado": livre.replace("|", " "),
        "ipa_referencia": [s.replace("|", " ") for s in opcoes],
    }
    if not opcoes:
        return {
            **info,
            "aviso": "Sem referência IPA revisada para esta frase. Sem alinhamento.",
        }
    from difflib import SequenceMatcher

    def similaridade(ref):
        return SequenceMatcher(
            None, ref.replace("|", ""), livre.replace("|", ""), autojunk=False
        ).ratio()

    ref = max(opcoes, key=similaridade)
    alvo = [vocab[s] for s in ref]
    trilha = alinhar(logp, alvo, branco)
    if trilha is None or similaridade(ref) < 0.80:
        return {
            **info,
            "aviso": "Sinal e referência pouco compatíveis. Repita sem atribuir erro.",
        }
    # A marca de nasalização é um token separado, mas não um novo fonema.
    pontos = []
    for s, token, tempos in zip(ref, alvo, trilha):
        if s == "|":
            continue
        pico = round(float(np.exp(logp[tempos, token].max())), 3)
        fim = round(float(tempos[-1] + 1) * 0.02, 3)
        if s == "̃" and pontos:
            pontos[-1]["ipa"] += s
            pontos[-1]["fim_s"] = fim
            pontos[-1]["pico_ctc"] = min(pico, pontos[-1]["pico_ctc"])
        else:
            pontos.append(
                {
                    "ipa": s,
                    "inicio_s": round(float(tempos[0]) * 0.02, 3),
                    "fim_s": fim,
                    "pico_ctc": pico,
                }
            )
    if not pontos or sum(p["pico_ctc"] >= 0.5 for p in pontos) / len(pontos) < 0.8:
        return {**info, "aviso": "Evidência CTC insuficiente para alinhamento."}
    return {
        **info,
        "alinhamento": pontos,
        "nota": "Picos CTC aproximados. Não medem correção articulatória.",
    }


def prosodia(audio):
    import parselmouth

    som = parselmouth.Sound(audio, sampling_frequency=TAXA)
    f = som.to_pitch(time_step=0.01, pitch_floor=70, pitch_ceiling=500).selected_array[
        "frequency"
    ]
    bons = np.flatnonzero(f > 0)
    if len(bons) < 20:
        return {}
    trecho = f[max(0, bons[-1] - 39) : bons[-1] + 1]
    a, b = np.array_split(trecho, 2)
    saida = {"f0_mediana_hz": round(float(np.median(f[bons])), 1)}
    if min(np.count_nonzero(a), np.count_nonzero(b)) >= 6:
        saida["contorno_final_semitons"] = round(
            float(12 * np.log2(np.median(b[b > 0]) / np.median(a[a > 0]))), 1
        )
    return saida


def analisar(audio, referencia):
    """Áudio francês mono de 16 kHz. Não aceita transcrição como evidência."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    audio = np.asarray(audio, dtype="float32").reshape(-1)
    if (
        len(audio) < 4000
        or not np.isfinite(audio).all()
        or audio.std() < 0.001
        or np.mean(abs(audio) > 0.995) > 0.02
    ):
        return {"aviso": "Sinal curto, fraco ou saturado. Sem avaliação."}
    partes = get_speech_timestamps(
        audio,
        VadOptions(
            min_silence_duration_ms=350, speech_pad_ms=0, min_speech_duration_ms=150
        ),
    )
    if not partes:
        return {"aviso": "Não há fala suficiente para analisar."}
    inicio, fim = partes[0]["start"], partes[-1]["end"]
    pausas = [round((b["start"] - a["end"]) / TAXA, 2) for a, b in pairwise(partes)]
    duracao = (fim - inicio) / TAXA
    if duracao < 0.25:
        return {"aviso": "Fala curta demais."}
    info = {
        "duracao_s": round(duracao, 2),
        "pausas_s": pausas,
        "fracao_falada": round(1 - sum(pausas) / duracao, 3),
    }
    info["som"] = BIBLIOTECA.get(chave(referencia), {}).get("som")
    info["protocolo"] = "silero16k-ctc-" + REVISAO[:8]
    try:
        info.update(prosodia(audio[inicio:fim]))
    except (ImportError, RuntimeError, ValueError, OSError) as exc:
        info["aviso_tom"] = type(exc).__name__
    if duracao > 12:
        return {**info, "aviso": "Para fonemas, repita em blocos de até 12 s."}
    try:
        margem = max(inicio - 1600, 0)
        info.update(fonetica(audio[margem : fim + 1600], referencia))
        info["origem_ctc_s"] = round(margem / TAXA, 3)
        if duracao >= 2 and info.get("alinhamento"):
            info["fonemas_por_segundo"] = round(len(info["alinhamento"]) / duracao, 2)
            falado = sum(x["end"] - x["start"] for x in partes) / TAXA
            info["articulacao_fonemas_s"] = round(len(info["alinhamento"]) / falado, 2)
    except Exception as erro:
        info["aviso"] = (
            f"Fonemas indisponíveis ({type(erro).__name__}). Confira Instalar.cmd --acustica."
        )
    return info

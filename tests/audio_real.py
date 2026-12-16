"""Integração explicitamente solicitada, sem microfone. Use python -m tests.audio_real."""

import io
import wave
import sys
import unittest
from unittest.mock import patch

import numpy as np
from huggingface_hub import hf_hub_download
from piper_tts import PiperVoice, SynthesisConfig

import pronuncia
import voz

REVISAO = "58a8b9408e89ae616f72cdef2df05ebce43aa58d"
VOZES = {
    "fr": "fr/fr_FR/siwis/medium/fr_FR-siwis-medium",
    "pt": "pt/pt_BR/faber/medium/pt_BR-faber-medium",
}
FRASES = {
    "fr": "Bonjour, je voudrais un billet pour Lausanne, s'il vous plaît.",
    "pt": "Bom dia, eu gostaria de comprar uma passagem de trem para amanhã de manhã.",
}


def arquivos(id, baixar):
    return [
        hf_hub_download(
            "rhasspy/piper-voices",
            VOZES[id] + ext,
            revision=REVISAO,
            local_files_only=not baixar,
        )
        for ext in (".onnx", ".onnx.json")
    ]


def sintetico(id):
    sintetizador = PiperVoice.load(*arquivos(id, False))
    dados = io.BytesIO()
    with wave.open(dados, "wb") as w:
        sintetizador.synthesize_wav(
            FRASES[id], w, SynthesisConfig(noise_scale=0.1, noise_w_scale=0.1)
        )
    with wave.open(io.BytesIO(dados.getvalue()), "rb") as r:
        return voz.normalizar(
            np.frombuffer(r.readframes(r.getnframes()), dtype="<i2").astype("float32")
            / 32768,
            r.getframerate(),
        )


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audio = {i: sintetico(i) for i in VOZES}

    def test_sintese_e_whisper(self):
        for id, alvo in (("fr", "billet"), ("pt", "passagem")):
            for idioma in (id, "auto"):
                with self.subTest(id=id, idioma=idioma):
                    resposta = voz.transcrever(self.audio[id], 16000, idioma)
                    print(id, idioma, resposta, flush=True)
                    self.assertEqual(resposta["idioma"], id)
                    self.assertIn(alvo, resposta["texto"].lower())

    def test_fonemas_e_tom(self):
        resultado = pronuncia.analisar(self.audio["fr"], FRASES["fr"])
        print(resultado.get("ipa_estimado"), resultado.get("aviso"), flush=True)
        self.assertIn("ʒ", resultado["ipa_estimado"])
        self.assertGreater(len(resultado["alinhamento"]), 20)
        self.assertGreater(resultado["f0_mediana_hz"], 70)
        self.assertGreater(resultado["fonemas_por_segundo"], 0)

    def test_pausa(self):
        frase = self.audio["fr"]
        x = pronuncia.analisar(np.r_[frase, np.zeros(16000), frase], "")
        self.assertTrue(any(t > 0.5 for t in x["pausas_s"]))


if __name__ == "__main__":
    if "--baixar" in sys.argv:
        for id in VOZES:
            arquivos(id, True)
        voz.preparar_modelo()
        pronuncia.pasta_modelo(baixar=True)
    else:
        with patch(
            "socket.socket.connect", side_effect=AssertionError("Rede inesperada")
        ):
            unittest.main(verbosity=2)

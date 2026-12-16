"""Integração explicitamente solicitada, sem microfone. Use python -m tests.audio_real."""

import io
import sys
import unittest
import wave
from unittest.mock import Mock, patch

import numpy as np

import pronuncia
import voz
from voz_local import VOZES, arquivos, sintetizar

FRASES = {
    "fr": "Bonjour, je voudrais un billet pour Lausanne, s'il vous plaît.",
    "pt": "Bom dia, eu gostaria de comprar uma passagem de trem para amanhã de manhã.",
}


def sintetico(id):
    dados = sintetizar(FRASES[id], id)
    with wave.open(io.BytesIO(dados), "rb") as r:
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
        self.assertGreaterEqual(
            resultado["articulacao_fonemas_s"], resultado["fonemas_por_segundo"]
        )

    def test_reproducao_sem_hardware(self):
        # Apenas a saída física é substituída. O sinal passa por Piper e miniaudio.
        sd = Mock()
        sd.query_devices.return_value = {"default_samplerate": 48000}
        with (
            patch.dict("sys.modules", {"sounddevice": sd}),
            patch.object(voz, "falar_windows", side_effect=RuntimeError),
        ):
            resultado = voz.falar("Bonjour, bienvenue à Genève.", online=False)
        self.assertEqual(resultado["motor"], "Piper")
        sd.play.assert_called_once()
        self.assertEqual(sd.play.call_args.kwargs["samplerate"], 48000)
        sinal = sd.play.call_args.args[0]
        self.assertGreater(len(sinal), 24000)
        self.assertGreater(float(np.std(sinal)), 0.001)

    def test_silero_em_fluxo(self):
        import captura

        for idioma in VOZES:
            voz_original = self.audio[idioma]
            x = np.r_[np.zeros(16000), voz_original, np.zeros(64000)].astype("float32")
            n = captura.BLOCO
            partes = iter(x[: len(x) // n * n].reshape(-1, n))
            turno, fim = captura.segmentar(partes, "conversa", lambda: False)
            self.assertEqual(fim, "fim_da_fala")
            self.assertGreater(len(turno), len(voz_original) * 0.7)
            self.assertGreater(len(list(partes)), 10)
            print("Silero", idioma, round(len(turno) / 16000, 2), fim)

    def test_referencias_compativeis(self):
        _, vocab = pronuncia.modelo()
        self.assertGreaterEqual(len(pronuncia.BIBLIOTECA), 100)
        for chave, item in pronuncia.BIBLIOTECA.items():
            self.assertEqual(chave, pronuncia.chave(chave))
            self.assertTrue(item["som"] and item["dica"] and item["ipa"])
            for variante in item["ipa"]:
                self.assertFalse(set(variante) - vocab.keys(), chave)
            for palavra in item.get("par", []):
                self.assertIn(palavra, pronuncia.BIBLIOTECA)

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

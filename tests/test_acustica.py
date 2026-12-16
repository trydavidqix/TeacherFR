import unittest
from unittest.mock import AsyncMock, Mock, patch

import numpy as np

import pronuncia as p
import voz


class Fonemas(unittest.TestCase):
    def test_viterbi_repeticao(self):
        trilha = p.alinhar(
            np.log(np.array([[0.1, 0.9], [0.9, 0.1], [0.1, 0.9]])), [1, 1], 0
        )
        self.assertEqual([x.tolist() for x in trilha], [[0], [2]])
        self.assertIsNone(p.alinhar(np.ones((2, 2)), [1, 1], 0))

    def test_sem_fala(self):
        for sinal in (
            np.zeros(16000),
            np.ones(16000),
            np.full(16000, np.nan),
            np.ones(100),
        ):
            with patch.object(p, "emissoes") as rede:
                self.assertIn("aviso", p.analisar(sinal, "tu"))
                rede.assert_not_called()

    def test_incompativel(self):
        logp = np.log(np.array([[0.01, 0.97, 0.01, 0.01], [0.01, 0.01, 0.01, 0.97]]))
        with patch.object(
            p, "emissoes", return_value=(logp, {"[PAD]": 0, "t": 1, "y": 2, "u": 3})
        ):
            self.assertNotIn("alinhamento", p.fonetica(None, "tu"))
            self.assertIn("alinhamento", p.fonetica(None, "tout"))
            self.assertNotIn("alinhamento", p.fonetica(None, "texto desconhecido"))

    def test_falha_modelo(self):
        fala = np.sin(np.arange(16000) * 0.3) * 0.1
        with (
            patch(
                "faster_whisper.vad.get_speech_timestamps",
                return_value=[{"start": 0, "end": 16000}],
            ),
            patch.object(p, "emissoes", side_effect=ImportError),
        ):
            resultado = p.analisar(fala, "tu")
            self.assertNotIn("alinhamento", resultado)
            self.assertIn("indisponíveis", resultado["aviso"])


class Comandos(unittest.TestCase):
    def test_frases(self):
        for frase in (
            "Repete.",
            "Mais devagar",
            "Traduz",
            "Explica em português",
            "Fala apenas em francês",
            "Corrige minha pronúncia",
            "Sem legenda",
            "Pausar",
            "Continuar",
            "Encerrar aula",
        ):
            self.assertIsNotNone(voz.comando(frase))
        self.assertIsNone(voz.comando("Como se diz pausar em francês?"))

    def test_interromper_e_retornar(self):
        sd = Mock()
        with patch.dict("sys.modules", {"sounddevice": sd}), voz.exclusivo():
            with self.assertRaises(RuntimeError):
                with voz.exclusivo():
                    pass
            self.assertTrue(voz.interromper()["interrompido"])
            sd.stop.assert_called_once()
        with voz.exclusivo():
            self.assertFalse(voz.PARAR.is_set())

    def test_reenvio_sem_reproducao(self):
        with (
            patch.object(voz, "sintetizar", AsyncMock(return_value=b"mp3")),
            patch.object(voz, "reproduzir") as play,
            patch.dict(voz.ULTIMOS, clear=True),
        ):
            for _ in range(2):
                voz.falar("Salut", evento="aula1-t1")
            play.assert_called_once()

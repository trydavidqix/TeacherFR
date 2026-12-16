import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import numpy as np

import voz


class Audio(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(voz.REPETIR_EDGE_APOS, clear=True))

    def test_edge(self):
        with (
            patch.object(voz, "sintetizar", AsyncMock(return_value=b"mp3")) as online,
            patch.object(voz, "reproduzir") as som,
        ):
            self.assertEqual(
                voz.falar("Salut", "Fabrice")["voz"], "fr-CH-FabriceNeural"
            )
            online.assert_awaited_once_with("Salut", "Fabrice", False)
            som.assert_called_once_with(b"mp3")

    def test_alternativas(self):
        with (
            patch.object(
                voz, "sintetizar", AsyncMock(side_effect=TimeoutError)
            ) as online,
            patch.object(voz, "falar_windows", return_value="fr-FR") as local,
        ):
            self.assertEqual(voz.falar("Bonjour")["motor"], "Windows")
            local.side_effect = OSError()
            self.enterContext(patch("voz_local.sintetizar", side_effect=ImportError))
            self.assertEqual(
                voz.falar("Oi", "Francisca", online=False)["motor"], "texto"
            )
            online.assert_awaited_once()

    def test_sem_sinal(self):
        with patch.object(voz, "modelo") as modelo:
            self.assertFalse(
                voz.transcrever(np.zeros(48000, dtype="float32"), 48000, "fr")["texto"]
            )
            modelo.assert_not_called()

    def test_captura_limitada(self):
        sd = Mock()
        sd.query_devices.return_value = {"default_samplerate": 48000}
        sd.rec.return_value = np.ones((96000, 1), dtype="float32") * 0.1
        with (
            patch.dict("sys.modules", {"sounddevice": sd, "winsound": Mock()}),
            patch.object(voz, "modelo") as modelo,
        ):
            stt = modelo.return_value.transcribe
            stt.return_value = (
                [SimpleNamespace(text=" Bonjour", no_speech_prob=0.1)],
                SimpleNamespace(language="fr"),
            )
            self.assertEqual(voz.ouvir("fr", 2)["texto"], "Bonjour")
            sd.rec.assert_called_once_with(
                96000, samplerate=48000, channels=1, dtype="float32", blocking=True
            )
            self.assertAlmostEqual(len(stt.call_args.args[0]), 32000, delta=5)
            self.assertIn("Lausanne", stt.call_args.kwargs["initial_prompt"])

    def test_piper_sem_envio(self):
        with (
            patch.object(voz, "falar_windows", side_effect=OSError),
            patch.object(voz, "sintetizar") as online,
            patch("voz_local.sintetizar", return_value=b"wav") as local,
            patch.object(voz, "reproduzir"),
        ):
            self.assertEqual(
                voz.falar("Salut", devagar=True, online=False)["motor"], "Piper"
            )
            local.assert_called_once_with("Salut", "fr", True)
            online.assert_not_called()

    def test_pausa_entre_falhas_do_edge(self):
        with (
            patch.object(
                voz, "sintetizar", AsyncMock(side_effect=TimeoutError)
            ) as online,
            patch.object(voz, "falar_windows", return_value="fr-CH"),
        ):
            voz.falar("Bonjour")
            self.assertIn("Aguardando", voz.falar("Au revoir")["falha_edge"])
            online.assert_awaited_once()
            voz.REPETIR_EDGE_APOS["Ariane"] = 0
            voz.falar("À bientôt")
            self.assertEqual(online.await_count, 2)

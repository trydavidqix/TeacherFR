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
            self.assertEqual(
                voz.ouvir("fr", 2, autorizado=True, adaptativa=False)["texto"],
                "Bonjour",
            )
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

    def test_adaptativa_sem_fala_cancelamento_e_overflow(self):
        from contextlib import nullcontext

        import captura

        sd = Mock()
        stream = Mock()
        sd.InputStream.return_value = nullcontext(stream)
        stream.read.return_value = (np.zeros(1536, dtype="float32"), False)

        def gravar(stop=False):
            return captura.gravar(
                sd, 16000, "conversa", 22, lambda: stop, voz.normalizar
            )

        self.assertEqual(gravar(True)[1], "cancelado")
        stream.read.assert_not_called()
        self.assertEqual(gravar()[1], "sem_fala")
        self.assertLess(stream.read.call_count, 90)
        stream.read.return_value = (None, True)
        with self.assertRaises(RuntimeError):
            gravar()

    def test_continua_apenas_autorizada(self):
        with (
            patch.object(
                voz, "_ouvir", return_value={"texto": "Pausar", "comando": "pausar"}
            ) as mic,
            patch.object(voz, "_falar", return_value={"motor": "texto"}) as falar,
            patch.dict(voz.ULTIMOS, clear=True),
        ):
            with self.assertRaises(ValueError):
                voz.turno("Bonjour", "t")
            falar.assert_not_called()
            self.assertFalse(voz.turno("Bonjour", "t", True)["continuar"])
            mic.assert_not_called()
            falar.return_value = {"motor": "Piper"}
            for _ in range(2):
                self.assertFalse(
                    voz.turno("Bonjour", "t2", True, tipo="entrevista")["continuar"]
                )
            mic.assert_called_once_with("fr", 60, None, "t2", "entrevista", True)

    def test_cancelar_e_liberar_dispositivo(self):
        with patch.dict("sys.modules", {"sounddevice": Mock()}):
            with voz.exclusivo():
                self.assertTrue(voz.interromper()["interrompido"])
                self.assertTrue(voz.PARAR.is_set())
                with self.assertRaises(RuntimeError):
                    voz.falar("Salut")
            with voz.exclusivo():
                self.assertFalse(voz.PARAR.is_set())


class CancelamentoMCP(unittest.IsolatedAsyncioTestCase):
    async def test_cancelar_corrotina_sinaliza_thread(self):
        import asyncio
        import threading

        import servidor

        iniciou = threading.Event()
        parou = threading.Event()

        def voz_lenta():
            with voz.exclusivo():
                iniciou.set()
                if voz.PARAR.wait(4):
                    parou.set()

        with patch.dict("sys.modules", {"sounddevice": Mock()}):
            tarefa = asyncio.create_task(servidor.em_thread(voz_lenta)())
            self.assertTrue(await asyncio.to_thread(iniciou.wait, 2))
            tarefa.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await tarefa
            self.assertTrue(await asyncio.to_thread(parou.wait, 2))

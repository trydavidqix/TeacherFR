"""Diagnóstico interativo exclusivo do computador local."""

import voz


def main():
    try:
        import sounddevice as sd

        for tipo in ("input", "output"):
            print(tipo, sd.query_devices(kind=tipo)["name"])
    except Exception as erro:
        print("Confira os dispositivos padrão do sistema.", erro)

    print("O teste envia frases de exemplo ao Edge. Se falhar, tenta a voz local.")
    online = (
        input(
            "Enter para testar o Edge ou digite LOCAL para usar só o Windows. "
        ).strip()
        == ""
    )
    for nome in voz.VOZES:
        frase = "Bonjour, je voudrais un billet pour Lausanne, s'il vous plaît."
        if nome == "Francisca":
            frase = "Após o sinal, peça uma passagem para Lausanne."
        print(nome, voz.falar(frase, voz=nome, online=online))

    print(
        "Após o sinal, diga « Bonjour, je voudrais un billet pour Lausanne, s’il vous plaît. »"
    )
    if (
        input("Gravar até 10 segundos em memória? Digite S para iniciar. ")
        .strip()
        .upper()
        == "S"
    ):
        try:
            print(
                voz.ouvir(
                    autorizado=True,
                    tipo="repeticao",
                    referencia="Bonjour, je voudrais un billet pour Lausanne, s’il vous plaît.",
                )
            )
        except Exception as erro:
            print(
                "Falha na captura. Verifique a permissão de microfone e a instalação.",
                erro,
            )


if __name__ == "__main__":
    main()

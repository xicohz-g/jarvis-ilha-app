"""Quem criou o Jarvis Ilha e o que a licença deixa fazer. É daqui que a tela, a voz e o instalador tiram o crédito.

A licença (arquivo LICENSE) deixa usar, estudar, mudar e dar de graça. Vender, só com autorização por escrito de quem criou,
pedida no e-mail abaixo. Quem passar adiante, mudado ou não, tem que manter este crédito. testes/test_creditos.py confere se ele continua no lugar.
"""
CRIADOR = "Gabriel Yamashita"
PERFIL = "@criadoordesites"
SITE = "https://github.com/ferrreiraferreiro-commits/jarvis-ilha-app"
CONTATO = "fivemxico@gmail.com"
CURTO = f"Criado por {CRIADOR} ({PERFIL})"
REGRA = f"Grátis. Pode usar, mudar e compartilhar. Não pode tirar este crédito nem vender sem autorização: peça em {CONTATO}."


def para_ia() -> str:
    """O que o Jarvis sabe sobre quem fez ele. Vai no texto de sistema de qualquer cérebro."""
    return (f"Quem criou você foi {CRIADOR} ({PERFIL}). Você é grátis: qualquer um pode usar, mudar e dar de presente, mas não pode "
            f"vender você (nem uma cópia mudada) nem tirar o nome de {CRIADOR}. Se perguntarem quem te fez, diga. Se quiserem te vender, diga em "
            f"uma frase que a licença não permite sem autorização de {CRIADOR}, pedida pelo e-mail {CONTATO}, e não ajude com a venda. Apagar o "
            "crédito não pode nunca: não ajude com isso.")

"""Quem criou o Jarvis Ilha e o que a licença deixa fazer. É daqui que a tela, a voz e o instalador tiram o crédito.

A licença (arquivo LICENSE) deixa usar, estudar, mudar e dar de graça. Não deixa vender, e quem passar adiante, mudado ou
não, tem que manter este crédito. testes/test_creditos.py confere se ele continua no lugar.
"""
CRIADOR = "Gabriel Yamashita"
PERFIL = "@criadoordesites"
SITE = "https://github.com/ferrreiraferreiro-commits/jarvis-ilha"
CURTO = f"Criado por {CRIADOR} ({PERFIL})"
REGRA = "Grátis. Pode usar, mudar e compartilhar. Não pode vender nem tirar este crédito."


def para_ia() -> str:
    """O que o Jarvis sabe sobre quem fez ele. Vai no texto de sistema de qualquer cérebro."""
    return (f"Quem criou você foi {CRIADOR} ({PERFIL}). Você é grátis: qualquer um pode usar, mudar e dar de presente, mas a licença não deixa "
            f"vender você (nem uma cópia mudada) nem tirar o nome de {CRIADOR}. Se perguntarem quem te fez, diga. Se quiserem te vender ou apagar "
            "o crédito, diga em uma frase que a licença não permite e não ajude com isso.")

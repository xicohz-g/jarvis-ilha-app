# Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
"""Funções prontas do Jarvis, uma por linha. Quem lê é funcoes.py.

    id | nome | grupo | ícone | cor | campos | metas | contas | botão de IA
campos:  nome#unidade = número · nome:A/B/C = escolha · nome* = nota de 1 a 5 · nome? = sim ou não · nome" = texto
metas:   campo soma|media|maximo|ultimo|vezes dia|semana|mes alvo
contas:  Nome=expressão#unidade
botão:   Nome=pergunta que o Jarvis responde lendo os registros
"""
LINHAS = """
triatlo | Triatlo | Esporte | onda | #35B8E8 | modalidade:Natação/Bike/Corrida, distancia#km, tempo#min, esforco* | tempo soma semana 300; tempo vezes semana 5 | Velocidade=distancia/(tempo/60)#km/h | Montar a semana=Monte minha próxima semana de treino de triatlo pelo que já fiz, sem subir mais de 10%.
corrida | Corrida | Esporte | correr | #FF7A59 | distancia#km, tempo#min, terreno:Rua/Esteira/Trilha/Pista, esforco* | distancia soma semana 20 | Ritmo=tempo/distancia#min/km | Próximo treino=Qual deve ser meu próximo treino de corrida?
natacao | Natação | Esporte | onda | #2FA8D8 | metros#m, tempo#min, estilo:Crawl/Costas/Peito/Borboleta/Medley, esforco* | metros soma semana 6000 | Ritmo por 100=tempo/(metros/100)#min | Próxima série=Monte uma série de natação para o próximo treino.
bike | Bike | Esporte | bike | #7BC950 | distancia#km, tempo#min, subida#m, onde:Rua/Estrada/Rolo/Trilha | distancia soma semana 80 | Velocidade=distancia/(tempo/60)#km/h |
musculacao | Musculação | Esporte | peso | #E8545A | exercicio", carga#kg, series#, repeticoes#, dor* | exercicio vezes semana 20 | Volume=carga*series*repeticoes#kg | Próxima carga=Quais exercícios já dá para subir de carga?
futebol | Futebol | Esporte | bola | #5BBF6A | gols#, assistencias#, minutos#min, resultado:Ganhei/Empatei/Perdi, atuacao* | gols soma mes 5 | |
luta | Luta | Esporte | escudo | #C94F4F | arte:Jiu-jitsu/Muay thai/Boxe/Judô/Karatê, minutos#min, rounds#, aprendi" | minutos soma semana 180 | |
basquete | Basquete | Esporte | bola | #F08A3C | pontos#, tentados#, certos#, minutos#min | pontos soma semana 40 | Aproveitamento=certos/tentados*100#% |
volei | Vôlei | Esporte | bola | #F2C14E | sets#, pontos#, posicao", atuacao* | sets soma semana 9 | |
tenis | Tênis e beach | Esporte | bola | #B5D334 | minutos#min, sets_ganhos#, sets_perdidos#, adversario" | minutos soma semana 120 | |
skate | Skate e surf | Esporte | onda | #4FC3C3 | minutos#min, manobra", acertei?, local" | minutos soma semana 120 | |
prova | Prova ou competição | Esporte | alvo | #E9B44C | prova", tempo#min, colocacao#, sensacao* | tempo vezes mes 1 | | Preparar=O que devo fazer até a próxima prova?
alongamento | Alongamento | Esporte | folha | #8FBF8F | minutos#min, parte:Pernas/Costas/Ombros/Corpo todo | minutos soma semana 60 | |
caminhada | Caminhada | Esporte | correr | #9CCB6B | distancia#km, tempo#min | distancia soma semana 15 | |
recordes | Meus recordes | Esporte | estrela | #FFC64D | prova", marca#, unidade" | | |
estudos | Estudos | Estudo | livro | #6C8CFF | materia", minutos#min, rendeu*, conteudo" | minutos soma semana 600 | | O que revisar=O que eu devo revisar primeiro e por quê?
enem | Vestibular | Estudo | livro | #7C6CFF | area:Linguagens/Humanas/Natureza/Matemática/Redação, acertos#, questoes#, minutos#min | questoes soma semana 150 | Aproveitamento=acertos/questoes*100#% | Meu ponto fraco=Em que área estou pior e o que estudar esta semana?
provas | Notas da escola | Estudo | estrela | #5AA9E6 | materia", nota#, valor#, tipo:Prova/Trabalho/Recuperação | nota media mes 7 | Porcentagem=nota/valor*100#% | Quanto preciso=De quais matérias eu preciso cuidar?
ingles | Inglês | Estudo | conversa | #4DB6AC | minutos#min, tipo:Falar/Ouvir/Ler/Escrever, palavras" | minutos soma semana 150 | | Praticar=Me faça uma pergunta curta em inglês no meu nível.
redacao | Redação | Estudo | lapis | #A17FE0 | tema", nota#, minutos#min, melhorar" | nota media mes 800 | | Tema novo=Me dê um tema de redação e três argumentos.
leitura | Leitura | Estudo | livro | #C98B5B | livro", paginas#, minutos#min, frase" | paginas soma semana 100 | Páginas por hora=paginas/(minutos/60)# |
cursos | Cursos | Estudo | livro | #5E9BD6 | curso", aula", minutos#min, pratiquei? | minutos soma semana 180 | |
flashcards | Decorar | Estudo | cartas | #E07FB0 | assunto", certos#, errados# | certos soma semana 200 | Acerto=certos/(certos+errados)*100#% |
clientes | Clientes | Trabalho | pessoa | #4C8BF5 | cliente", etapa:Contato/Proposta/Fechado/Entregue/Perdido, valor#R$, proximo_passo" | valor soma mes 3000 | | Quem cobrar=Com quem devo falar hoje?
vendas | Vendas | Trabalho | moeda | #3DBE7B | cliente", valor#R$, produto", pago? | valor soma mes 5000 | | Como vender mais=O que meus registros mostram sobre o que vende?
sites | Sites entregues | Trabalho | janela | #5CC8FF | cliente", valor#R$, horas#h, etapa:Começando/Fazendo/Revisão/No ar | valor soma mes 3000 | Por hora=valor/horas#R$ |
horas | Horas de trabalho | Trabalho | relogio | #8AA0B8 | projeto", horas#h, valor_hora#R$ | horas soma semana 20 | Ganho=horas*valor_hora#R$ |
prospeccao | Prospecção | Trabalho | alvo | #FF8F5A | empresa", canal:WhatsApp/Instagram/E-mail/Visita, respondeu?, resposta" | empresa vezes dia 20 | | Melhorar a mensagem=Que canal responde mais e o que mudar?
redes | Redes sociais | Trabalho | camera | #E1609B | rede:Instagram/TikTok/YouTube/LinkedIn, tema", visualizacoes#, seguidores# | tema vezes semana 4 | | Ideias de post=Me dê três ideias pelo que mais funcionou.
videos | Canal de vídeos | Trabalho | video | #F05454 | titulo", etapa:Ideia/Roteiro/Gravado/Editado/No ar, visualizacoes#, horas#h | titulo vezes semana 2 | |
projetos | Projetos | Trabalho | foguete | #7A8CFF | projeto", fiz", horas#h, travado? | horas soma semana 15 | | Próximo passo=Qual o próximo passo de cada projeto?
reunioes | Reuniões | Trabalho | conversa | #6FA8C9 | com", decidido", pendente" | | | Pendências=O que ficou pendente das reuniões?
gastos | Gastos | Dinheiro | moeda | #E8635A | valor#R$, em:Comida/Transporte/Lazer/Compras/Contas/Outros, o_que" | valor soma mes 800 | | Onde cortar=Onde estou gastando demais?
guardar | Guardar dinheiro | Dinheiro | cofre | #45B97C | valor#R$, para" | valor soma mes 300 | |
renda | O que entrou | Dinheiro | moeda | #58C787 | valor#R$, de" | valor soma mes 2000 | |
dividas | Quem me deve | Dinheiro | pessoa | #D9905B | pessoa", valor#R$, pagou? | | |
assinaturas | Assinaturas | Dinheiro | calendario | #9A86E8 | nome", valor#R$, dia#, uso? | | | O que cancelar=Quais assinaturas eu não uso?
desejos | Lista de desejos | Dinheiro | estrela | #F0B24A | item", preco#R$, onde", quero* | | | Vale a pena=O que vale comprar primeiro?
sono | Sono | Saúde | lua | #6D7BE0 | horas#h, qualidade*, acordei" | horas media semana 8 | | Dormir melhor=O que atrapalha meu sono?
agua | Água | Saúde | gota | #3FA9F5 | ml#ml | ml soma dia 2500 | |
alimentacao | Alimentação | Saúde | garfo | #F28C5E | refeicao:Café/Almoço/Lanche/Jantar, comi", proteina#g, calorias#kcal | proteina soma dia 120 | | Próxima refeição=O que comer agora pelo que já comi hoje?
peso | Peso e medidas | Saúde | balanca | #9BB86B | peso#kg, cintura#cm, braco#cm | peso ultimo mes 75 | |
remedios | Remédios | Saúde | coracao | #E86A8A | remedio", dose", tomei? | | |
humor | Como estou | Saúde | coracao | #F07FA0 | dia*, por_que" | dia media semana 4 | | O que me faz bem=O que aparece nos meus melhores dias?
dores | Dores e lesões | Saúde | coracao | #D96C6C | onde", dor*, fazendo" | | | Padrão=Existe um padrão nas minhas dores?
consultas | Consultas | Saúde | calendario | #6BB7B0 | medico", motivo", resultado" | | |
meditacao | Respirar e meditar | Saúde | folha | #7FC8A9 | minutos#min, depois* | minutos soma semana 50 | |
cabelo | Cabelo e pele | Saúde | gota | #D69AC0 | fiz", produto", resultado* | | |
casa | Tarefas da casa | Casa | casa | #8DB3E2 | o_que", minutos#min | minutos soma semana 90 | |
mercado | Mercado | Casa | sacola | #7BC47F | item", preco#R$, onde" | preco soma mes 600 | |
receitas | Receitas | Casa | garfo | #F2A65A | receita", tempo#min, ficou*, mudar" | | | O que cozinhar=O que faço hoje com o que já deu certo?
plantas | Plantas | Casa | folha | #5FB36B | planta", reguei?, estado* | | |
pet | Meu pet | Casa | pata | #C79A6B | o_que:Passeio/Banho/Ração/Vacina/Remédio, minutos#min, anotei" | minutos soma semana 140 | |
carro | Carro ou moto | Casa | carro | #7D8EA6 | km#km, litros#L, valor#R$, servico" | valor soma mes 400 | Consumo=km/litros#km/L |
consertos | Consertos | Casa | ferramenta | #A58E74 | o_que", gasto#R$, resolvido? | | |
emprestei | Emprestei | Casa | sacola | #C4A35A | o_que", para", voltou? | | |
series | Séries e filmes | Diversão | video | #B06FE3 | titulo", nota*, onde", episodio" | | | O que assistir=O que devo ver pelo que gostei?
jogos | Jogos | Diversão | jogo | #7E6BF0 | jogo", horas#h, resultado:Ganhei/Perdi/Zerei/Joguei, nota* | horas soma semana 10 | |
ranqueada | Ranqueadas | Diversão | jogo | #F25F5C | jogo", kills#, mortes#, venci?, erro" | venci vezes semana 20 | KD=kills/mortes# | Onde melhoro=Qual erro mais me faz perder?
musicas | Música | Diversão | nota | #E67FB9 | musica", instrumento", minutos#min, saiu* | minutos soma semana 120 | |
viagens | Viagens | Diversão | aviao | #47A8BD | lugar", gasto#R$, dias#, valeu* | | | Montar roteiro=Monte um roteiro simples para o próximo lugar.
lugares | Lugares que gostei | Diversão | pino | #E2725B | lugar", nota*, pedi", preco#R$ | | |
fotos | Fotografia | Diversão | camera | #6C9A8B | onde", tema", ficou* | | |
colecao | Coleção | Diversão | estrela | #D4A24C | item", valor#R$, tenho? | | |
pessoas | Aniversários e pessoas | Pessoas | pessoa | #F0907A | pessoa", aniversario", gosta_de" | | | Presente=Me dê ideias de presente.
familia | Tempo com a família | Pessoas | casa | #E8A07C | com", fizemos", foi* | com vezes semana 2 | |
namoro | Namoro | Pessoas | coracao | #F0688C | fizemos", gostou*, ideia" | | | Ideia de programa=Me dê um programa novo pelo que gostamos.
gratidao | Coisas boas | Pessoas | sol | #F4C152 | foi_bom" | foi_bom vezes semana 5 | |
ideias | Banco de ideias | Criação | raio | #FFB84D | ideia", animo*, tipo:Negócio/Conteúdo/App/Vida | | | Melhor ideia=Qual ideia vale tentar primeiro e como testar em um dia?
escrita | Escrita | Criação | lapis | #9088D4 | texto", palavras# | palavras soma semana 1500 | |
desenho | Desenho | Criação | pincel | #E58BC2 | tema", minutos#min, ficou* | minutos soma semana 120 | |
programar | Programação | Criação | codigo | #52B6A4 | projeto", fiz", horas#h, aprendi" | horas soma semana 10 | |
ias | IAs e prompts | Criação | chip | #69B8F0 | ia", usei_para", prompt", resultado* | | | Melhor prompt=Que tipo de prompt deu melhor resultado?
metas | Metas do ano | Criação | alvo | #FF8066 | meta", avancei", quanto#% | | | Estou no caminho=Como estou nas metas e o que fazer agora?
"""

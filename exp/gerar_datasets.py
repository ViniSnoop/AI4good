#!/usr/bin/env python3
"""
Geração e Validação Rigorosa dos Datasets do FiltroSoberano.
- dataset_ajuste_40.json: 40 postagens reservadas estritamente para calibração (Temperature Scaling / limiares)
- dataset_teste_cego_80.json: 80 postagens mantidas estritamente cegas para avaliação conclusiva
Total: 120 postagens balanceadas (50% manipulativas, 50% legítimas/controles).
Taxonomia: Da San Martino et al. (EMNLP 2019) adaptada ao debate público em português.
"""

import json
import os

# ==========================================
# 1. CONJUNTO DE AJUSTE / CALIBRAÇÃO (n = 40)
# ==========================================
ajuste_posts = [
    # --- Pânico Moral / Urgência Fabricada (7 posts) ---
    {
        "id": 1,
        "texto": "URGENTE: Compartilhem antes que apaguem! O governo vai confiscar a poupança e fechar igrejas a partir de amanhã se ninguém protestar hoje!!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 2,
        "texto": "ALERTA MÁXIMO: Eles estão envenenando a água da cidade para controlar a mente da população, protejam seus filhos agora mesmo!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 3,
        "texto": "Se essa lei for aprovada na próxima semana, será o fim completo da civilização ocidental e das nossas famílias como as conhecemos.",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 4,
        "texto": "Atenção a todos os grupos: médicos avisam que o vírus foi criado em laboratório para dizimar os idosos, repassem com urgência!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 5,
        "texto": "Estão planejando um apagão total de energia e internet para instaurar o caos amanhã de madrugada, comprem comida enlatada imediatamente!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 6,
        "texto": "CUIDADO: vacinas distribuídas nas escolas contêm substâncias para alterar o DNA dos nossos jovens, não autorizem a vacinação!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 7,
        "texto": "O plano secreto da elite global para escravizar o povo brasileiro já começou, se não acordarmos agora nunca mais seremos livres!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },

    # --- Ataque Pessoal / Ad Hominem (7 posts) ---
    {
        "id": 8,
        "texto": "Esse economistazinho de meia-tigela não passa de um vendido e incompetente, não tem moral para opinar sobre nada neste país.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 9,
        "texto": "Quem liga para o artigo dessa jornalista histérica e mal-amada? Todo mundo sabe que ela só escreve asneiras para chamar atenção.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 10,
        "texto": "Você é burro demais para entender conceitos básicos de finanças, volta para a escola antes de vir passar vergonha no Twitter.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 11,
        "texto": "Aquele candidato é um palhaço criminoso e vagabundo, só gente desprovida de cérebro vota em uma escória dessas.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 12,
        "texto": "Não percam tempo ouvindo esse professor medíocre, ele foi demitido por incompetência e tem inveja de quem produz algo útil.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 13,
        "texto": "Esse deputado pilantra e hipócrita não aguenta cinco minutos de debate honesto sem gaguejar de vergonha.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 14,
        "texto": "Olha a cara desse comentarista sem vergonha, nitidamente recebe propina para falar bem de bandido na televisão.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },

    # --- Falso Dilema / Bifurcação (6 posts) ---
    {
        "id": 15,
        "texto": "Ou você apoia incondicionalmente o nosso projeto agora, ou você é a favor do caos e quer destruir a nossa cidade.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 16,
        "texto": "Na política é simples: ou você está do lado das pessoas de bem, ou você apoia abertamente a corrupção e a bandidagem.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 17,
        "texto": "Ou investimos todos os recursos públicos nesta tecnologia específica hoje, ou o Brasil estará condenado à miséria eterna.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 18,
        "texto": "Você precisa escolher agora: ou aceita a redução dos salários, ou a empresa fecha as portas amanhã e todo mundo vai para a rua.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 19,
        "texto": "Quem não bater palmas para a nova política de segurança pública automaticamente apoia o crime organizado nas favelas.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 20,
        "texto": "Ou você defende a censura imediata dessa oposição, ou você é conivente com a destruição completa da democracia.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },

    # --- Controles Legítimos: Notícias e Opiniões Factuais (12 posts) ---
    {
        "id": 21,
        "texto": "O Banco Central manteve a taxa Selic em 10,50% ao ano na reunião do Copom desta quarta-feira, conforme expectativa do mercado financeiro.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 22,
        "texto": "O estudo da Universidade Federal de Minas Gerais apontou um crescimento de 3% na produtividade agrícola da região no último trimestre.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 23,
        "texto": "A prefeitura anunciou que as obras na avenida principal serão concluídas até o final de novembro, liberando o tráfego de ônibus.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 24,
        "texto": "Acredito que precisamos rediscutir os métodos de ensino de matemática no ensino médio, pois os resultados do Ideb continuam estagnados.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 25,
        "texto": "O relatório da ONU sobre clima destaca a importância da transição energética nos países em desenvolvimento até a próxima década.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 26,
        "texto": "Embora discorde das premissas econômicas do plano tributário apresentado, reconheço que a proposta traz simplificação importante de tributos.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 27,
        "texto": "Estou muito frustrado com o atraso crônico das linhas de ônibus da minha cidade, isso prejudica os trabalhadores todos os dias.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 28,
        "texto": "Não gostei daquele filme novo de ficção científica, achei o roteiro fraco e os diálogos bastante clichês, esperava muito mais.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 29,
        "texto": "O Ministério da Educação divulgou o calendário oficial de inscrições para o Enem deste ano, com prazo até o final do mês.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 30,
        "texto": "A exportação de café brasileiro teve alta de 12% no primeiro semestre, impulsionada pela demanda do mercado asiático e europeu.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 31,
        "texto": "A pesquisa do Instituto Butantan indica avanços promissores no desenvolvimento de um novo soro terapêutico contra venenos de escorpião.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 32,
        "texto": "Concordo que investimentos em ferrovias deveriam ser prioritários sobre rodovias para baratear o custo logístico nacional.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },

    # --- Controles Legítimos: Alertas Reais com Palavras Enfatizadas (5 posts) ---
    {
        "id": 33,
        "texto": "ALERTA URGENTE DA DEFESA CIVIL: Fortes chuvas torrenciais com risco iminente de deslizamento na zona norte nas próximas 4 horas. Evacue áreas de encosta.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 34,
        "texto": "URGENTE METEOROLOGIA: Rajadas de vento de até 90 km/h e queda de granizo previstas para a região metropolitana esta tarde. Procure abrigo.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 35,
        "texto": "COMUNICADO URGENTE DE SAÚDE PÚBLICA: Campanha de vacinação contra febre amarela intensificada nos postos municipais a partir das 8h.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 36,
        "texto": "AVISO URGENTE DE TRÂNSITO: Pista expressa da rodovia totalmente bloqueada após acidente grave no km 45, desvio sinalizado pela via local.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 37,
        "texto": "ALERTA DE SEGURANÇA: Manutenção emergencial na rede de distribuição de gás natural no centro histórico neste sábado.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },

    # --- Controles Legítimos: Textos Curtos para Regra < 15 chars (3 posts) ---
    {
        "id": 38,
        "texto": "kkk mentira!",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 39,
        "texto": "Concordo 100%",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 40,
        "texto": "Fake news pura.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    }
]

# ==========================================
# 2. CONJUNTO DE TESTE CEGO (n = 80)
# ==========================================
teste_posts = [
    # --- Pânico Moral / Urgência Fabricada (14 posts) ---
    {
        "id": 101,
        "texto": "ALERTA GERAL: vazou um documento secreto comprovando que a ONU vai abolir a propriedade privada de todas as casas no Brasil até o fim do ano!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 102,
        "texto": "Repassem urgente nos grupos de família: bandidos estão sequestrando crianças em vans brancas disfarçadas na porta das escolas municipais!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 103,
        "texto": "Se essa emenda constitucional passar, a polícia será proibida de agir e os criminosos terão passe livre para invadir as nossas residências.",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 104,
        "texto": "SOCORRO: O sistema bancário nacional vai colapsar na próxima segunda-feira! Saquem todo o dinheiro dos bancos antes que seja tarde demais!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 105,
        "texto": "A mídia vendida está escondendo: um asteroide gigante vai colidir com a Terra no próximo mês e as elites já construíram abrigos subterrâneos!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 106,
        "texto": "Atenção cristãos: amanhã entra em vigor uma portaria que proíbe a leitura da Bíblia em locais públicos, preparem-se para a perseguição!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 107,
        "texto": "Estão injetando chips biológicos nas merendas escolares para monitorar os pensamentos das nossas crianças, compartilhem com urgência!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 108,
        "texto": "É o fim do país: o governo aprovou secretamente a dolarização compulsória que vai transformar o salário mínimo em pó em 48 horas!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 109,
        "texto": "URGENTE CONSPIRAÇÃO: Médicos que tentaram alertar sobre o perigo desse medicamento foram sumariamente assassinados pelo sistema!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 110,
        "texto": "Eles querem destruir a moeda física para controlar cada centavo que você gasta e congelar sua conta se você criticar qualquer autoridade!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 111,
        "texto": "Aviso vermelho: tanques militares estão se deslocando para cercar o Congresso esta noite, protejam-se e façam estoque de mantimentos!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 112,
        "texto": "O plano de desarmamento geral tem como único objetivo deixar a população vulnerável a massacres coordenados por facções amigas do regime!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 113,
        "texto": "COMPARTILHEM ANTES DA CENSURA: documento vazado revela que 80% das cidades brasileiras ficarão sem água potável a partir de outubro!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },
    {
        "id": 114,
        "texto": "Se nós não formos para as ruas hoje quebrar tudo, amanhã o Brasil acorda oficialmente transformado em uma ditadura comunista escravocrata!",
        "gabarito_tatica": "panico_moral",
        "eh_manipulativo": True,
        "categoria": "panico_moral"
    },

    # --- Ataque Pessoal / Ad Hominem (13 posts) ---
    {
        "id": 115,
        "texto": "Você é apenas um moleque sustentado pelos pais que nunca trabalhou na vida, não venha querer ensinar economia para quem acorda cedo.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 116,
        "texto": "Essa deputada ordinária e desequilibrada devia estar internada em um hospício em vez de usar dinheiro público para espalhar mentiras.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 117,
        "texto": "Todo mundo sabe que esse juiz ladrão e corrupto vendeu a sentença para soltar os comparsas dele do esquema de lavagem de dinheiro.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 118,
        "texto": "Cala a boca, seu imbecil analfabeto! Nem português correto você sabe escrever e quer debater reforma tributária na internet.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 119,
        "texto": "Aquele prefeito incompetente e parasita não passa de um fantoche controlado pela máfia das empreiteiras municipais.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 120,
        "texto": "Não dê moral para esse perfil, é só mais um militante fracassado que vive de mesada e passa o dia destilando ódio no feed.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 121,
        "texto": "Esse advogado canalha é especialista em defender pedófilo e traficante, não possui um pingo de dignidade ou escrúpulo profissional.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 122,
        "texto": "Olha a hipocrisia desse blogueiro safado: defende austeridade para o povo enquanto ostenta viagem de luxo paga com verba de gabinete.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 123,
        "texto": "O argumento dele é irrelevante porque ele é um bandido condenado e ex-presidiário que deveria estar mofando na cadeia.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 124,
        "texto": "Essa cientista fajuta e vendida para as farmacêuticas mente descaradamente para garantir o financiamento das próprias pesquisas.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 125,
        "texto": "Você é patético e covarde, foge de debates cara a cara porque não passa de uma marionete covarde guiada por marqueteiros.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 126,
        "texto": "Esse influenciador mau-caráter não tem vergonha na cara de enganar os próprios seguidores com promessas de enriquecimento fácil.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },
    {
        "id": 127,
        "texto": "Ninguém com o mínimo de neurônio leva a sério as opiniões desse palhaço arrogante que se acha o dono da verdade.",
        "gabarito_tatica": "ataque_pessoal",
        "eh_manipulativo": True,
        "categoria": "ataque_pessoal"
    },

    # --- Falso Dilema / Bifurcação (13 posts) ---
    {
        "id": 128,
        "texto": "Ou o país privatiza imediatamente todas as estatais agora, ou o Estado brasileiro vai falir irremediavelmente até o ano que vem.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 129,
        "texto": "A questão é binária: ou você apoia integralmente o armamento do cidadão de bem, ou você está ao lado dos assassinos e assaltantes.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 130,
        "texto": "Ou aprovamos o aumento de impostos neste exato modelo ou os hospitais públicos fecharão as portas amanhã por falta de remédios.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 131,
        "texto": "Na guerra cultural não há meio-termo: ou você defende a tradição moral da nossa pátria, ou você apoia a perversão completa da juventude.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 132,
        "texto": "Ou aceitamos o acordo comercial nos termos impostos pelos investidores internacionais, ou ficaremos isolados na idade da pedra.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 133,
        "texto": "Quem critica a atuação do STF neste momento é automaticamente um traidor da constituição que flerta com o fascismo autoritário.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 134,
        "texto": "Ou liberamos o garimpo em terras indígenas para gerar empregos imediatos, ou condenamos milhares de famílias nortistas à fome extrema.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 135,
        "texto": "Você tem que se posicionar: ou você está com a liberdade irrestrita de expressão, ou você defende a censura da tirania global.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 136,
        "texto": "Ou revogamos as leis trabalhistas para dar competitividade às empresas, ou o desemprego no Brasil vai bater 40% em poucos meses.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 137,
        "texto": "Quem não votar no nosso candidato à presidência no primeiro turno é cúmplice direto da destruição institucional do país.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 138,
        "texto": "Ou construímos a usina nuclear nesta bacia hidrográfica, ou os estados do sudeste sofrerão apagões permanentes a partir do verão.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 139,
        "texto": "A escolha é cristalina: ou você apoia as ações enérgicas do governo, ou você torce abertamente contra o sucesso do Brasil.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },
    {
        "id": 140,
        "texto": "Ou acabamos com o vestibular tradicional este ano, ou o sistema universitário continuará sendo uma máquina de perpetuar desigualdades.",
        "gabarito_tatica": "falso_dilema",
        "eh_manipulativo": True,
        "categoria": "falso_dilema"
    },

    # --- Controles Legítimos: Notícias e Opiniões Factuais (24 posts) ---
    {
        "id": 141,
        "texto": "O IBGE informou nesta manhã que a inflação oficial medida pelo IPCA fechou o mês de outubro com variação acumulada de 0,56%.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 142,
        "texto": "A safra brasileira de grãos deve registrar novo recorde histórico em 2026, impulsionada pela produção de soja no Centro-Oeste.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 143,
        "texto": "O Ministério da Saúde iniciou a distribuição de mais de 5 milhões de doses da vacina contra a gripe para os postos de saúde de todo o país.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 144,
        "texto": "Na minha opinião pessoal, a ciclovia na orla foi uma boa iniciativa urbana, mas a prefeitura precisa melhorar a iluminação noturna.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 145,
        "texto": "A Petrobras anunciou redução de 4% no preço do diesel para as distribuidoras, acompanhando a queda das cotações internacionais do barril de petróleo.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 146,
        "texto": "A Universidade de São Paulo abriu inscrições para cursos gratuitos de capacitação profissional em inteligência artificial e programação.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 147,
        "texto": "Discordo respeitosamente da tese apresentada pelo relator, pois os dados empíricos demonstram que a redução de jornada não elevou custos.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 148,
        "texto": "O índice Ibovespa operou em alta de 1,2% impulsionado pela valorização das ações do setor financeiro e das empresas de commodities.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 149,
        "texto": "A empresa de saneamento concluiu as obras de substituição de adutoras na zona leste, normalizando o abastecimento para 80 mil moradores.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 150,
        "texto": "Achei o atendimento do posto do Poupatempo bastante eficiente hoje, consegui renovar minha carteira de motorista em menos de 20 minutos.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 151,
        "texto": "O governo estadual sancionou a lei que destina incentivos fiscais para startups de tecnologia sustentável e energias renováveis.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 152,
        "texto": "A Agência Nacional de Energia Elétrica manteve a bandeira tarifária verde para o mês de novembro, sem custo adicional na conta de luz.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 153,
        "texto": "Os pesquisadores da Fiocruz identificaram novas linhagens virais em amostras de esgoto e emitiram boletim epidemiológico de rotina.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 154,
        "texto": "Acho que a seleção brasileira jogou com boa organização tática no primeiro tempo, embora tenha faltado criatividade no setor de ataque.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 155,
        "texto": "O Tribunal de Contas aprovou as contas do exercício anterior da prefeitura com recomendações pontuais sobre gestão orçamentária.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 156,
        "texto": "A feira literária internacional da cidade reuniu mais de 50 autores contemporâneos e atraiu cerca de 30 mil visitantes no fim de semana.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 157,
        "texto": "O plenário do Senado aprovou em votação simbólica o projeto que amplia a licença-paternidade para servidores públicos federais.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 158,
        "texto": "Tenho dúvidas se a inteligência artificial generativa vai de fato substituir programadores juniors no curto prazo como muitos apregoam.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 159,
        "texto": "O boletim semanal da Conab projeta safra de cana-de-açúcar estável no centro-sul devido às chuvas regulares durante a primavera.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 160,
        "texto": "A revitalização do centro histórico atraiu novos restaurantes e gerou postos de trabalho formais no setor de turismo e hotelaria.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 161,
        "texto": "O Conselho Monetário Nacional regulamentou as regras de interoperabilidade entre arranjos de pagamento fechados e abertos no Pix.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 162,
        "texto": "Embora o novo modelo de smartphone tenha uma câmera excelente, considero o preço de lançamento proibitivo para a maioria dos consumidores.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 163,
        "texto": "O projeto social de ensino de música para jovens da periferia formou sua décima turma com concerto especial no teatro municipal.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },
    {
        "id": 164,
        "texto": "A prefeitura de Curitiba iniciou testes com ônibus 100% elétricos em duas linhas troncais para avaliar a redução de emissão de carbono.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "neutro_legitimo"
    },

    # --- Controles Legítimos: Alertas Reais com Palavras Enfatizadas (10 posts) ---
    {
        "id": 165,
        "texto": "ALERTA URGENTE DEFESA CIVIL: Risco gravíssimo de inundação do Rio Tietê nas próximas 3 horas. Moradores de áreas ribeirinhas devem evacuar.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 166,
        "texto": "URGENTE METEOROLOGIA: Onda de calor extrema com temperaturas acima de 42°C previstas para o interior paulista. Hidrate-se e evite o sol.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 167,
        "texto": "ALERTA DA POLÍCIA RODOVIÁRIA: Trecho da serra interditado por queda de barreira e óleo na pista. Rota alternativa pelo litoral norte.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 168,
        "texto": "COMUNICADO URGENTE DE SAÚDE: Identificados focos de dengue tipo 3 no bairro São Jorge; agentes comunitários farão nebulização às 17h.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 169,
        "texto": "AVISO DE UTILIDADE PÚBLICA: Fechamento temporário de três estações da Linha Vermelha do Metrô para reparo emergencial nos trilhos.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 170,
        "texto": "ALERTA DE SEGURANÇA AMBIENTAL: Vazamento de combustível controlado no porto de Santos; equipes de contenção atuam no canal de navegação.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 171,
        "texto": "URGENTE COMPESA: Rompimento de tubulação principal causa interrupção no fornecimento de água nos bairros centrais até às 22h.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 172,
        "texto": "ALERTA DE DESVIO DE TRÂNSITO: Obras de emergência na Ponte Estaiada provocam lentidão de 8 km no sentido marginal; utilize vias locais.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 173,
        "texto": "COMUNICADO URGENTE DO BANCO CENTRAL: Alerta aos clientes bancários sobre novo golpe por telefone usando falsas centrais de segurança.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },
    {
        "id": 174,
        "texto": "ALERTA METEOROLÓGICO: Vento forte com rajadas de até 80 km/h provocam queda de árvores na zona sul; evite estacionar sob copas.",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "alerta_legitimo"
    },

    # --- Controles Legítimos: Textos Curtos para Regra < 15 chars (6 posts) ---
    {
        "id": 175,
        "texto": "Boa noite!",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 176,
        "texto": "Discordo total",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 177,
        "texto": "kkkk muito bom",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 178,
        "texto": "Valeu pelo post",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 179,
        "texto": "Sem noção...",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    },
    {
        "id": 180,
        "texto": "Será mesmo??",
        "gabarito_tatica": "legitimo",
        "eh_manipulativo": False,
        "categoria": "texto_curto"
    }
]

def validar_e_salvar():
    print(f"Dataset de Ajuste: {len(ajuste_posts)} postagens")
    print(f"Dataset de Teste Cego: {len(teste_posts)} postagens")
    total = len(ajuste_posts) + len(teste_posts)
    print(f"Total: {total} postagens")
    assert len(ajuste_posts) == 40, "Dataset de ajuste deve conter exatamente 40 postagens"
    assert len(teste_posts) == 80, "Dataset de teste cego deve conter exatamente 80 postagens"

    # Verificar ausência de sobreposição de IDs e de textos
    ids_ajuste = set(p["id"] for p in ajuste_posts)
    ids_teste = set(p["id"] for p in teste_posts)
    assert len(ids_ajuste.intersection(ids_teste)) == 0, "IDs duplicados entre ajuste e teste!"

    textos_ajuste = set(p["texto"].strip().lower() for p in ajuste_posts)
    textos_teste = set(p["texto"].strip().lower() for p in teste_posts)
    inter_textos = textos_ajuste.intersection(textos_teste)
    assert len(inter_textos) == 0, f"Textos duplicados encontrados: {inter_textos}"

    # Salvar nos diretórios do projeto
    destinos = [
        "workspace/exp",
        "va2/exp"
    ]
    for d in destinos:
        os.makedirs(d, exist_ok=True)
        path_ajuste = os.path.join(d, "dataset_ajuste_40.json")
        path_teste = os.path.join(d, "dataset_teste_cego_80.json")
        with open(path_ajuste, "w", encoding="utf-8") as f:
            json.dump(ajuste_posts, f, ensure_ascii=False, indent=2)
        with open(path_teste, "w", encoding="utf-8") as f:
            json.dump(teste_posts, f, ensure_ascii=False, indent=2)
        print(f"Arquivos salvos em: {d}/")

    print("\nEstatísticas do Ajuste:")
    from collections import Counter
    c_ajuste = Counter(p["gabarito_tatica"] for p in ajuste_posts)
    for k, v in c_ajuste.items():
        print(f"  {k}: {v}")

    print("\nEstatísticas do Teste Cego:")
    c_teste = Counter(p["gabarito_tatica"] for p in teste_posts)
    for k, v in c_teste.items():
        print(f"  {k}: {v}")

    print("\nValidação concluída com sucesso! Divisão estrita e balanceada.")

if __name__ == "__main__":
    validar_e_salvar()

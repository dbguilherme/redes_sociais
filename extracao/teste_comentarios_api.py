"""
No momento, estamos importando comentários somente do debate presidenciável na Band
Utilizamos uma api key do cloud.google inserida no env como YOUTUBE_API_KEY pros requests

Buscamos os comentários, identificando se são principais ou subthreads (resposta de um
outro comentário), usuário por trás do comentários, likes, data de publicação além de
o conteúdo em si. 

Este código precisa ser posteriormente adaptado para receber um VIDEO_ID arbitrário
que venha de main.py, tornando o processo menos engessado do que na etapa atual.
"""

import os
import csv
import requests
import pandas as pd

API_KEY = os.environ["YOUTUBE_API_KEY"]
from config import COLETA_DIR
URL_COMENTARIOS = "https://www.googleapis.com/youtube/v3/commentThreads"
URL_RESPOSTAS = "https://www.googleapis.com/youtube/v3/comments"


def buscar_pagina(url, parametros):
    resposta = requests.get(url, params=parametros, timeout=30)
    resposta.raise_for_status()

    return resposta.json()


def salvar_comentario(arquivo, comentario, tipo):
    dados = comentario["snippet"]

    arquivo.writerow({
        "id": comentario["id"],
        "tipo": tipo,
        "pai_id": dados.get("parentId", ""),
        "autor": dados.get("authorDisplayName", ""),
        "texto": dados.get("textDisplay", ""),
        "likes": dados.get("likeCount", 0),
        "publicado_em": dados.get("publishedAt", "")
    })


def buscar_respostas(arquivo, comentario_id):
    pagina = None
    quantidade = 0

    while True:
        parametros = {
            "key": API_KEY,
            "part": "snippet",
            "parentId": comentario_id,
            "maxResults": 100,
            "textFormat": "plainText"
        }

        if pagina:
            parametros["pageToken"] = pagina

        dados = buscar_pagina(URL_RESPOSTAS, parametros)

        for resposta in dados.get("items", []):
            salvar_comentario(arquivo, resposta, "resposta")
            quantidade += 1

        pagina = dados.get("nextPageToken")

        if not pagina:
            break

    return quantidade


def verificar_integridade(caminho):
    """
    essa funcao posteriormente vai ser atualizada para que
    em vez de exibir esses prints de pseudo log de conferencia
    seja feito uma conferência com essas mesmas métricas, retornando
    true caso o resultado passe pelo que for considerado 'valido'
    """

    df = pd.read_csv(caminho)

    print("\n=== RELATÓRIO DE INTEGRIDADE ===")

    print("Total de comentários:", len(df))
    print("Comentários principais:", (df["tipo"] == "principal").sum())
    print("Respostas:", (df["tipo"] == "resposta").sum())

    print("IDs duplicados:", df["id"].duplicated().sum())

    principais = df[df["tipo"] == "principal"]
    respostas = df[df["tipo"] == "resposta"]

    ids_principais = set(principais["id"])

    respostas_sem_pai = respostas[
        ~respostas["pai_id"].isin(ids_principais)
    ]

    print("Respostas sem comentário principal:", len(respostas_sem_pai))

    print("======")


def coletar_comentarios(VIDEO_ID, caminho=None):
    pagina = None
    principais = 0
    respostas = 0

    if caminho is None:
        caminho = COLETA_DIR / VIDEO_ID / "comentarios.csv"

    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        colunas = [
            "id", "tipo", "pai_id", "autor",
            "texto", "likes", "publicado_em"
        ]

        escritor = csv.DictWriter(arquivo, fieldnames=colunas)
        escritor.writeheader()

        while True:
            parametros = {
                "key": API_KEY,
                "part": "snippet",
                "videoId": VIDEO_ID,
                "maxResults": 50,
                "order": "time",
                "textFormat": "plainText"
            }

            if pagina:
                parametros["pageToken"] = pagina

            dados = buscar_pagina(URL_COMENTARIOS, parametros)

            for thread in dados.get("items", []):
                comentario = thread["snippet"]["topLevelComment"]

                salvar_comentario(escritor, comentario, "principal")
                principais += 1

                if thread["snippet"].get("totalReplyCount", 0) > 0:
                    respostas += buscar_respostas(escritor, comentario["id"])

            arquivo.flush()

            print(f"Coletados: {principais} principais e {respostas} respostas")

            pagina = dados.get("nextPageToken")

            if not pagina:
                break

    print("Coleta finalizada!")
    verificar_integridade(caminho)


if __name__ == "__main__":
    coletar_comentarios("Gqc1rQtzWUk")
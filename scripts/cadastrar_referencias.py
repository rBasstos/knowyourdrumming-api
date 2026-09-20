from app.database import engine, Base, SessionLocal
from app.models import Referencia

REFERENCIAS_PARA_CADASTRAR = [
    {
        "titulo": "Batida de Rock Simples",
        "bpm": 120.0,
        "compasso": "4/4",
        "dificuldade": "Iniciante",
        "caminho_midi": "referencias/midis/batida-simples-ref.mid",
        "caminho_audio": "referencias/audios/batida-simples-ref.mp3",
    },
]


def popular_banco():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print("CADASTRANDO REFERÊNCIAS NO BANCO DE DADOS")

        for item in REFERENCIAS_PARA_CADASTRAR:
            existente = db.query(Referencia).filter(
                Referencia.caminho_midi == item["caminho_midi"]
            ).first()

            if existente:
                print(f"Já cadastrada: '{existente.titulo}' (ID: {existente.id})")
            else:
                nova_ref = Referencia(
                    titulo=item["titulo"],
                    bpm=item["bpm"],
                    compasso=item["compasso"],
                    dificuldade=item["dificuldade"],
                    caminho_midi=item["caminho_midi"],
                    caminho_audio=item["caminho_audio"],
                    ativo=True,
                )
                db.add(nova_ref)
                db.commit()
                db.refresh(nova_ref)
                print(f"Inserida com sucesso: '{nova_ref.titulo}' (ID: {nova_ref.id})")

        print("Total de referências ativas no banco:")
        todas = db.query(Referencia).filter(Referencia.ativo == True).all()
        for r in todas:
            print(f"  [ID {r.id}] {r.titulo} - {r.bpm} BPM ({r.dificuldade})")

    finally:
        db.close()


if __name__ == "__main__":
    popular_banco()
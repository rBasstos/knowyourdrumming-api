from app.services.midi_parser import parse_midi
from collections import Counter
import mido

MIDI_PATH = "..\\referencias\\"


def main():

    notas = parse_midi(MIDI_PATH)

    print(f"Total de notas extraídas: {len(notas)}")
    print()

    contagem = Counter(n.componente for n in notas)
    print("Notas por componente:")
    for componente, qtd in contagem.most_common():
        print(f"  {componente}: {qtd}")
    print()

    print("Primeiras 20 notas:")
    print(f"  {'Tempo (ms)':>12}  {'Componente':<15}  {'Intensidade':>11}")
    print(f"  {'-'*12}  {'-'*15}  {'-'*11}")
    for nota in notas[:20]:
        print(f"  {nota.tempo:>12.2f}  {nota.componente:<15}  {nota.intensidade:>11}")
    print()

    print("Faixa de intensidade por componente:")
    componentes_unicos = set(n.componente for n in notas)
    for comp in sorted(componentes_unicos):
        velocidades = [n.intensidade for n in notas if n.componente == comp]
        print(f"  {comp}: min={min(velocidades)}, max={max(velocidades)}, média={sum(velocidades)/len(velocidades):.1f}")


if __name__ == "__main__":
    main() 
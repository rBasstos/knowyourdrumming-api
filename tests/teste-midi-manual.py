from app.services.midi_parser import parse_midi
from collections import Counter
import mido

MIDI_PATH = "../referencias/"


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
    print(f"  {'Tempo (ms)':>12}  {'Componente':<15}")
    print(f"  {'-'*12}  {'-'*15}")
    for nota in notas[:20]:
        print(f"  {nota.tempo:>12.2f}  {nota.componente:<15}")
    print()


if __name__ == "__main__":
    main() 
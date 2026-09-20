import mido
from app.config import COMPONENTES
from app.schemas.responses import NoteEvent

def parse_midi(midi_path: str) -> list[NoteEvent]:
    midi_file = mido.MidiFile(midi_path)
    notas = []

    tempo_acumulado_ms = 0.0
    tempo_atual = 500000

    mensagens_unificadas = mido.merge_tracks(midi_file.tracks)

    for msg in mensagens_unificadas:
        tempo_acumulado_ms += mido.tick2second(
            msg.time, midi_file.ticks_per_beat, tempo_atual
        ) * 1000
        if msg.type == "set_tempo":
            tempo_atual = msg.tempo

        if msg.type == "note_on" and msg.velocity > 0:
            componente = COMPONENTES.get(msg.note)

            if componente is not None:
                notas.append(NoteEvent(
                    tempo=round(tempo_acumulado_ms, 2),
                    componente=componente,
                    intensidade=msg.velocity,
                ))

    notas.sort(key=lambda n: n.tempo)
    return notas
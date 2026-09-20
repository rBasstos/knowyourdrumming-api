import subprocess
import os
import tempfile
from pathlib import Path


def preparar_audio_wav(input_path: str) -> str:
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {input_path}")

    temp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    temp_wav_path = temp_wav.name
    temp_wav.close()

    cmd = [
        "ffmpeg", "-y", "-i", str(input_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "44100",
        temp_wav_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return temp_wav_path


def transcrever_audio_para_midi(
    caminho_audio: str,
    pasta_saida: str,
    is_mix: bool = False
) -> str:
    
    os.makedirs(pasta_saida, exist_ok=True)

    wav_temporario = preparar_audio_wav(caminho_audio)

    try:
        comando = [
            "adtof-transcribe",
            "--audio_path", wav_temporario,
            "--output_path", pasta_saida,
        ]

        if not is_mix:
            comando.append("--no-input_is_mix")

        subprocess.run(comando, check=True)

        nome_base = Path(wav_temporario).stem
        midi_gerado = Path(pasta_saida) / f"{nome_base}.mid"

        if not midi_gerado.exists():
            midis = list(Path(pasta_saida).glob("*.mid"))
            if midis:
                midi_gerado = max(midis, key=os.path.getctime)
            else:
                raise FileNotFoundError("Nenhum arquivo .mid foi gerado pelo modelo.")

        return str(midi_gerado)

    finally:
        if wav_temporario and os.path.exists(wav_temporario):
            os.remove(wav_temporario)
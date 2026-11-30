import base64
import io
import wave
import struct
import math
import subprocess
import tempfile
import os
import imageio_ffmpeg

def _wav_from_b64(b64: str) -> bytes:
    return base64.b64decode(b64.split(",")[-1])

def _convert_to_wav(raw_bytes: bytes) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as f:
        f.write(raw_bytes)
        src = f.name
    dst = src + ".wav"
    
    # Используем imageio_ffmpeg вместо локального ./ffmpeg.exe
    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    
    subprocess.run([ffmpeg_path, "-y", "-i", src, dst], check=True, 
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                   
    with open(dst, "rb") as f:
        result = f.read()
        
    os.remove(src)
    os.remove(dst)
    return result

def _read_wav(data: bytes):
    with wave.open(io.BytesIO(data), "rb") as w:
        frames = w.readframes(w.getnframes())
        rate = w.getframerate()
        n = w.getnchannels()
    samples = struct.unpack("<%dh" % (len(frames)//2), frames)
    if n == 2:
        samples = samples[::2]
    return samples, rate

def analyse_audio(audio_b64: str, expected_duration: float = 20.0) -> dict:
    try:
        # Конвертируем webm в wav и читаем
        raw_webm = _wav_from_b64(audio_b64)
        raw_wav = _convert_to_wav(raw_webm)
        samples, rate = _read_wav(raw_wav)
    except Exception as e:
        return {"error": f"Ошибка конвертации: {str(e)}", "pauses": 0, "tempo": 0, "switches": 0}

    # --- Паузы по громкости ---
    max_amp = max(abs(s) for s in samples) or 1
    print(f"DEBUG: Max amplitude = {max_amp}")
    threshold = max_amp * 0.15
    window = int(rate * 0.1)
    pauses = []
    cur = 0.0
    
    for i in range(0, len(samples), window):
        chunk = samples[i:i+window]
        rms = math.sqrt(sum(s*s for s in chunk)/len(chunk)) if chunk else 0
        if rms < threshold:
            cur += 0.1
        else:
            if cur >= 1.0:
                pauses.append(round(cur, 1))
            cur = 0.0
    if cur >= 1.0:
        pauses.append(round(cur, 1))

    # --- Темп речи через faster-whisper ---
    words = 0
    try:
        from faster_whisper import WhisperModel
        
        # Сохраняем wav во временный файл для Whisper
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(raw_wav)
            temp_wav_path = f.name

        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(temp_wav_path, language="ru")
        words = sum(len(seg.text.split()) for seg in segments)
        
        os.remove(temp_wav_path)
    except Exception as e:
        print(f"Ошибка распознавания: {e}")

    tempo = round(words / (expected_duration / 60)) if expected_duration else 0
    switches = 0

    return {
        "pauses": pauses,
        "total_pause": round(sum(pauses), 1),
        "tempo": tempo,
        "switches": switches,
    }

import io
import threading
import wave
import speech_recognition as sr


class ReconnaissanceVocaleMicro:
    """Capture vocale asynchrone via sounddevice (prioritaire sous Windows) ou PyAudio."""

    def __init__(self, on_phrase_reconnue=None, on_statut=None, langue="fr-FR"):
        self.on_phrase_reconnue = on_phrase_reconnue
        self.on_statut = on_statut
        self.langue = langue
        self.actif = False
        self._thread = None
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.6

    def demarrer(self):
        if self.actif:
            return
        self.actif = True
        self._thread = threading.Thread(target=self._boucle_ecoute, daemon=True)
        self._thread.start()

    def arreter(self):
        self.actif = False

    def _notifier_statut(self, msg):
        if self.on_statut:
            self.on_statut(msg)

    def _boucle_ecoute(self):
        try:
            import sounddevice as sd
            import numpy as np
            self._ecouter_sounddevice(sd, np)
            return
        except ImportError:
            pass
        except Exception as e:
            self.actif = False
            self._notifier_statut(f"Micro (sounddevice) : {e}")
            return

        self._ecouter_pyaudio()

    def _ecouter_sounddevice(self, sd, np):
        fs = 16000
        self._notifier_statut("Micro : En écoute (parlez...)")

        while self.actif:
            try:
                duree = 2.6
                audio_np = sd.rec(int(duree * fs), samplerate=fs, channels=1, dtype="int16")
                sd.wait()
                if not self.actif:
                    break

                rms = float(np.sqrt(np.mean(audio_np.astype(np.float32) ** 2)))
                if rms < 110.0:
                    continue

                self._notifier_statut("Micro : Analyse vocale...")
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(fs)
                    wf.writeframes(audio_np.tobytes())
                buf.seek(0)

                with sr.AudioFile(buf) as source:
                    audio_data = self.recognizer.record(source)

                texte = self.recognizer.recognize_google(audio_data, language=self.langue)
                if texte and self.on_phrase_reconnue:
                    self.on_phrase_reconnue(texte)
                self._notifier_statut("Micro : En écoute (parlez...)")
            except sr.UnknownValueError:
                self._notifier_statut("Micro : En écoute (parlez...)")
            except sr.RequestError as e:
                self._notifier_statut(f"Micro : Erreur réseau ASR ({e})")
                break
            except Exception as e:
                self.actif = False
                self._notifier_statut(f"Micro indisponible : {e}")
                break

    def _ecouter_pyaudio(self):
        try:
            mic = sr.Microphone()
            with mic as source:
                self._notifier_statut("Micro : Calibration bruit ambiant...")
                self.recognizer.adjust_for_ambient_noise(source, duration=0.8)
                self._notifier_statut("Micro : En écoute (parlez...)")

                while self.actif:
                    try:
                        audio = self.recognizer.listen(source, timeout=2.0, phrase_time_limit=4.5)
                        if not self.actif:
                            break
                        self._notifier_statut("Micro : Analyse vocale...")
                        texte = self.recognizer.recognize_google(audio, language=self.langue)
                        if texte and self.on_phrase_reconnue:
                            self.on_phrase_reconnue(texte)
                        self._notifier_statut("Micro : En écoute (parlez...)")
                    except sr.WaitTimeoutError:
                        continue
                    except sr.UnknownValueError:
                        self._notifier_statut("Micro : Non compris, réessayez...")
                    except sr.RequestError as e:
                        self._notifier_statut(f"Micro : Erreur réseau ASR ({e})")
                        break
        except Exception as e:
            self.actif = False
            self._notifier_statut(f"Micro indisponible : {e}")

"""Ingrandisce e ripulisce una foto piccola (Fra 22/12: foto a tutta pagina, ottimizzate per la scala). Modello
Real-ESRGAN "general" (BSD-3, assets/modelli), gira sulla CPU in pochi secondi. Mescolato con la foto originale:
toglie grana e blocchi del JPEG senza inventare lineamenti. Se il modello non parte resta l'ingrandimento classico."""
import os

import numpy as np
from PIL import Image, ImageFilter

MODELLO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "modelli", "nitido_x4.onnx")
SOGLIA = 1.15       # sotto questo ingrandimento la foto basta cosi' com'e'
PESO = 0.75         # quanto conta il modello rispetto alla foto ingrandita e basta
MAX_PIXEL = 1.0e6   # oltre, la foto si riduce prima del modello (memoria e tempo)
_sessione = None    # None = da caricare, False = non disponibile


def _modello(im):
    """Foto ingrandita 4 volte dal modello, None se non e' disponibile."""
    global _sessione
    if _sessione is None:
        try:
            import onnxruntime
            _sessione = onnxruntime.InferenceSession(MODELLO, providers=["CPUExecutionProvider"])
        except Exception as e:
            print(f"   ingrandimento col modello non disponibile: {str(e)[:100]}")
            _sessione = False
    if not _sessione:
        return None
    try:
        x = np.asarray(im, np.float32).transpose(2, 0, 1)[None] / 255
        y = _sessione.run(None, {"x": x})[0][0].transpose(1, 2, 0)
        return Image.fromarray((y.clip(0, 1) * 255).astype(np.uint8))
    except Exception as e:
        print(f"   ingrandimento col modello non riuscito: {str(e)[:100]}")
        return None


def ingrandisci(im, w, h):
    """im (RGB) portata a w x h."""
    semplice = im.resize((w, h), Image.LANCZOS)
    if max(w / im.width, h / im.height) <= SOGLIA:
        return semplice
    k = min(1.0, (MAX_PIXEL / (im.width * im.height)) ** 0.5)
    grande = _modello(im if k == 1 else im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS))
    if grande is None:
        return semplice.filter(ImageFilter.UnsharpMask(2, 60, 3))
    return Image.blend(semplice, grande.resize((w, h), Image.LANCZOS), PESO)

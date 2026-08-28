from insightface.app import FaceAnalysis

import config


class Recognizer:
    """Wraps InsightFace: detects faces in a frame and returns bbox + embedding for each."""

    def __init__(self):
        self.app = FaceAnalysis(
            name=config.INSIGHTFACE_MODEL,
            providers=config.INFERENCE_PROVIDERS,
            # Only detection (bbox) and recognition (embedding) are ever used here —
            # skip loading/running the landmark and gender/age models entirely.
            allowed_modules=["detection", "recognition"],
        )
        self.app.prepare(ctx_id=config.INFERENCE_CTX_ID, det_size=(640, 640))

    def detect(self, frame_bgr):
        faces = self.app.get(frame_bgr)
        results = []
        for f in faces:
            results.append({
                "bbox": f.bbox.astype(int),
                "embedding": f.normed_embedding,
            })
        return results

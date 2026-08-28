import os
import pickle
import threading

import numpy as np

import config

_lock = threading.Lock()


def _load():
    if os.path.exists(config.FACES_DB_PATH):
        with open(config.FACES_DB_PATH, "rb") as f:
            return pickle.load(f)
    return {}


def _save(db):
    with open(config.FACES_DB_PATH, "wb") as f:
        pickle.dump(db, f)


def list_people():
    """Returns {name: number_of_enrolled_samples}."""
    with _lock:
        db = _load()
        return {name: len(embs) for name, embs in db.items()}


def add_embeddings(name, embeddings):
    with _lock:
        db = _load()
        db.setdefault(name, [])
        db[name].extend(embeddings)
        _save(db)


def delete_person(name):
    with _lock:
        db = _load()
        if name in db:
            del db[name]
            _save(db)


def match(embedding):
    """Returns (name, score) for the best match above threshold, else (None, best_score)."""
    with _lock:
        db = _load()
    best_name, best_score = None, -1.0
    for name, embs in db.items():
        for e in embs:
            score = float(np.dot(embedding, e))
            if score > best_score:
                best_score = score
                best_name = name
    if best_name is not None and best_score >= config.MATCH_THRESHOLD:
        return best_name, best_score
    return None, best_score

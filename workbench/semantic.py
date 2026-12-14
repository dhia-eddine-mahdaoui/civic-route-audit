"""Local English sentence embeddings, mean pooled over non-padding tokens."""

import os
from pathlib import Path
import numpy as np


def encode(records):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    folder = Path(os.environ.get("ROUTE_MODEL", "models/minilm"))
    if not (folder / "model.onnx").is_file():
        raise ValueError(
            "Set ROUTE_MODEL to a local MiniLM directory before enabling semantic retrieval"
        )
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=180)
    tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    model = ort.InferenceSession(
        str(folder / "model.onnx"),
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )
    output = []
    for offset in range(0, len(records), 16):
        texts = [
            (r["title"] + ". " + r["text"]).strip()
            for _, r in records[offset : offset + 16]
        ]
        tok = tokenizer.encode_batch(texts)
        ids = np.array([t.ids for t in tok], dtype=np.int64)
        mask = np.array([t.attention_mask for t in tok], dtype=np.int64)
        inputs = {
            "input_ids": ids,
            "attention_mask": mask,
            "token_type_ids": np.zeros_like(ids),
        }
        state = model.run(None, {k.name: inputs[k.name] for k in model.get_inputs()})[0]
        pooled = (state * mask[:, :, None]).sum(axis=1) / mask.sum(
            axis=1, keepdims=True
        ).clip(min=1)
        output.append(
            pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)
        )
    return np.vstack(output)

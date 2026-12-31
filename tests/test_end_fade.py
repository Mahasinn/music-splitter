import numpy as np
import pytest
from modules.audio_detector import find_boundaries
from modules.evaluation import evaluate
from tests.synth import SR, song, mix


@pytest.mark.parametrize("gap", [0, 2])
@pytest.mark.parametrize("fade", [3, 8, 15])
def test_end_fade(tmp_path, gap, fade):
    path = tmp_path / "fade.wav"
    parts = [song(i, 80) for i in range(5)]
    for part in parts:
        part[-fade*SR:] *= np.linspace(1, 0, fade*SR, dtype="float32")
    truth = mix(path, parts, gap=gap)
    predicted = [t for t, score in find_boundaries(path)]
    metrics = evaluate(predicted, truth, 3)
    print(fade, gap, predicted, metrics)
    assert metrics["f1"] >= 0.7

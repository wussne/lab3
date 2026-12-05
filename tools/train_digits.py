from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits


ROOT = Path(__file__).resolve().parents[1]


def main():
    dataset = load_digits()
    x_train, x_test, y_train, y_test = train_test_split(
        dataset.data / 16, dataset.target, test_size=0.25,
        random_state=42, stratify=dataset.target,
    )
    model = MLPClassifier(
        hidden_layer_sizes=(48,), solver="lbfgs", alpha=0.1,
        max_iter=500, random_state=42,
    )
    with threadpool_limits(limits=1):
        model.fit(x_train, y_train)
        prediction = model.predict(x_test)

    np.savez_compressed(
        ROOT / "models" / "digits.npz",
        w1=model.coefs_[0], b1=model.intercepts_[0],
        w2=model.coefs_[1], b2=model.intercepts_[1],
    )
    correct = int(np.count_nonzero(prediction == y_test))
    print(f"Train: {len(y_train)}, test: {len(y_test)}")
    print(f"Accuracy: {correct}/{len(y_test)} ({correct / len(y_test):.2%})")

    # пример для интерфейса взят из тестовой выборки
    index = np.flatnonzero((y_test == 7) & (prediction == 7))[0]
    pixels = np.rint(x_test[index].reshape(8, 8) * 255).astype("uint8")
    example = Image.fromarray(pixels).resize((256, 256), Image.Resampling.NEAREST)
    example.save(ROOT / "examples" / "digit-7.png")


if __name__ == "__main__":
    main()

"""Create provisional app data so the UI can be tested before final models/demo pets exist."""
import json
import random
import shutil
from pathlib import Path

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
APP = ROOT / "app"
RAW_PAW = ROOT / "data" / "raw" / "petfinder-pawpularity-score-clean"
(APP / "assets" / "pets").mkdir(parents=True, exist_ok=True)
(APP / "data").mkdir(parents=True, exist_ok=True)

pets_meta = [
    ("Mochi", "Cat", "Domestic Shorthair", 8, "Female", "SPCA Selangor (demo)", 84, 0.86, "Loves chin scratches and sunbeams."),
    ("Biscuit", "Dog", "Mixed breed", 18, "Male", "PAWS Malaysia (demo)", 71, 0.62, "A gentle goofball who thinks he is a lap dog."),
    ("Luna", "Cat", "Tabby", 14, "Female", "Paws & Claws Rescue (demo)", 66, 0.55, "Quiet at first, then endlessly curious."),
    ("Oreo", "Dog", "Terrier mix", 6, "Male", "SPCA Selangor (demo)", 78, 0.74, "Small legs, huge personality."),
    ("Simba", "Cat", "Persian mix", 30, "Male", "Paws & Claws Rescue (demo)", 59, 0.48, "A regal floof looking for a calm home."),
    ("Coco", "Dog", "Retriever mix", 24, "Female", "PAWS Malaysia (demo)", 81, 0.7, "Water-loving and everyone's best friend."),
    ("Pepper", "Cat", "Black domestic", 4, "Female", "SPCA Selangor (demo)", 74, 0.6, "A tiny panther with a big purr."),
    ("Tofu", "Dog", "Shih Tzu mix", 40, "Male", "PAWS Malaysia (demo)", 63, 0.5, "Senior gentleman with a spring in his step."),
]
flags = ["Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory", "Group", "Collage", "Human", "Occlusion", "Info", "Blur"]
imgs = sorted((RAW_PAW / "train").glob("*.jpg"))
rng = random.Random(7)
chosen = rng.sample(imgs, len(pets_meta))
pets = []
for i, (name, species, breed, age, gender, shelter, score, priority, blurb) in enumerate(pets_meta):
    dest = APP / "assets" / "pets" / f"p{i+1:02d}.jpg"
    shutil.copyfile(chosen[i], dest)
    flag_probs = [round(rng.uniform(0.05, 0.95), 2) for _ in flags]
    flag_probs[7] = 0.05  # collage
    probs = [0.15, 0.25, 0.25, 0.25, 0.10]
    s = sum(probs); probs = [round(x / s, 3) for x in probs]
    pets.append({
        "id": f"p{i+1:02d}", "name": name, "species": species, "breed": breed, "ageMonths": age,
        "ageLabel": f"{age} months" if age < 24 else f"{age//12} years",
        "gender": gender, "shelter": shelter, "photo": f"assets/pets/p{i+1:02d}.jpg",
        "pawScore": score, "flags": [{"key": k, "prob": p} for k, p in zip(flags, flag_probs)],
        "adoptionProbs": probs, "adoptionBest": 3, "adoptionLabel": "31–90 days",
        "priority": priority, "priorityLabel": "High" if priority >= 0.66 else "Medium" if priority >= 0.38 else "Low",
        "blurb": blurb, "boopsBase": rng.randint(30, 220), "raisedBase": rng.randint(120, 620),
        "tips": ["Get to eye level and hold a treat above the camera.", "Crop out people so your pet is the star."],
    })
(APP / "data" / "demo_pets.json").write_text(json.dumps({"pets": pets}, indent=2))

metrics = {
    "pawpularity": {"n": 9885, "oof_rmse": None, "oof_mae": None, "oof_r2": None, "flag_mean_ap": None,
                     "baselines": {"mean": {}, "ridge_handcrafted": {}, "hgb_handcrafted": {}, "ridge_flags_oracle": {}}},
    "adoption": {"n": 14993, "full": {}, "compact": {}, "baseline": {}, "ablations": {}},
    "boopguard": json.loads((ROOT / "modeling" / "outputs" / "boopguard" / "boopguard_metrics.json").read_text()),
}
(APP / "data" / "metrics.json").write_text(json.dumps(metrics, indent=2))

norm = json.loads((ROOT / "modeling" / "outputs" / "boopguard" / "boopguard_norm.json").read_text())
models_cfg = {
    "pawpularity": {
        "file": "models/pawpularity.onnx", "input_size": 224,
        "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225],
        "input_name": "input", "score_output": "score", "flags_output": "flags", "flags": flags,
    },
    "petcheck": {
        "file": "models/petcheck.onnx", "input_size": 224,
        "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225],
        "input_name": "input", "output_name": "logits", "labels_file": "data/imagenet_labels.json",
        "dog_indices": [151, 268], "cat_indices": [281, 285],
    },
    "adoption": {
        "file": "models/adoption.onnx", "input_name": "input", "output_name": "probs",
        "features": ["type", "age_months", "fee", "sterilized", "vaccinated", "dewormed", "health", "photo_amt", "paw_score"]
                    + [f"flag_{i}" for i in range(12)],
    },
    "boopguard": {
        "file": "models/boopguard.onnx", "input_name": "features", "output_name": "logit",
        "features": norm["features"], "mean": norm["mean"], "std": norm["std"],
    },
}
(APP / "data" / "models.json").write_text(json.dumps(models_cfg, indent=2))
print("placeholder app data written:", len(pets), "pets")

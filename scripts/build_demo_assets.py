"""Pick 8 real starter-dataset rescue pets, run the exported ONNX models, and write app/data/demo_pets.json.

The demo cards are clearly labelled as starter-dataset samples; shelter names are fictional ("Demo Rescue").
"""
import json
from pathlib import Path

import onnxruntime as ort
import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
APP = ROOT / "app"
ADOPT = ROOT / "data" / "raw" / "petfinder-ai-fur-good" / "petfinder-adoption-prediction"
PAW_MODEL = APP / "models" / "pawpularity.onnx"
ADOPT_MODEL = APP / "models" / "adoption.onnx"
MODELS_CFG = json.loads((APP / "data" / "models.json").read_text())
FLAGS = ["Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory", "Group", "Collage",
         "Human", "Occlusion", "Info", "Blur"]
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
LABELS = ["Same day", "1–7 days", "8–30 days", "31–90 days", "100+ days / long stay"]
SHELTERS = ["Demo Rescue · Selangor", "Demo Rescue · Penang", "Demo Rescue · Johor",
            "Demo Rescue · Perak", "Demo Rescue · Kuala Lumpur"]
N_NAMES_OVERRIDE = {}


def preprocess_pil(img):
    img = img.convert("RGB").resize((224, 224))
    a = np.asarray(img, dtype=np.float32) / 255.0
    a = (a - np.array(MEAN)) / np.array(STD)
    return np.transpose(a, (2, 0, 1))[None].astype(np.float32)


def main():
    df = pd.read_csv(ADOPT / "train" / "train.csv")
    breeds = pd.read_csv(ADOPT / "breed_labels.csv")
    breed_map = dict(zip(breeds["BreedID"], breeds["BreedName"]))
    states = pd.read_csv(ADOPT / "state_labels.csv")
    state_map = dict(zip(states["StateID"], states["StateName"]))
    paw_sess = ort.InferenceSession(str(PAW_MODEL), providers=["CPUExecutionProvider"])
    adopt_sess = ort.InferenceSession(str(ADOPT_MODEL), providers=["CPUExecutionProvider"])
    adopt_features = MODELS_CFG["adoption"]["features"]

    img_dir = ADOPT / "train_images"
    first_img = {}
    for f in sorted(img_dir.iterdir()):
        pid = f.name.split("-")[0]
        if pid not in first_img:
            first_img[pid] = f

    df["PetID"] = df["PetID"].astype(str)
    df = df[df["PetID"].isin(first_img)].copy()
    df["Age"] = pd.to_numeric(df["Age"], errors="coerce")
    df["Fee"] = pd.to_numeric(df["Fee"], errors="coerce")
    df["PhotoAmt"] = pd.to_numeric(df["PhotoAmt"], errors="coerce")
    # candidate filter: clear face-ish photos judged by model score later, mixed species/ages
    df["Type"] = pd.to_numeric(df["Type"], errors="coerce")
    rng = np.random.default_rng(7)
    pool = df.sample(n=min(700, len(df)), random_state=7).copy()

    out_dir = APP / "assets" / "pets"
    for old in out_dir.glob("p*.*"):
        old.unlink()
    out_dir.mkdir(parents=True, exist_ok=True)

    records = []
    for idx, row in pool.iterrows():
        try:
            raw_img = Image.open(first_img[row["PetID"]])
            raw_img.draft("RGB", (448, 448))
            img = raw_img.convert("RGB")
            x = preprocess_pil(img)
            score, flags = paw_sess.run(None, {"input": x})
            score = float(score[0][0])
            flag_probs = [float(v) for v in flags[0]]
            feats = {
                "type": float(row["Type"]),
                "age_months": float(row["Age"]) if pd.notna(row["Age"]) else 12.0,
                "fee": float(row["Fee"]) if pd.notna(row["Fee"]) else 0.0,
                "sterilized": float(row["Sterilized"]),
                "vaccinated": float(row["Vaccinated"]),
                "dewormed": float(row["Dewormed"]),
                "health": float(row["Health"]),
                "photo_amt": float(row["PhotoAmt"]) if pd.notna(row["PhotoAmt"]) else 1.0,
                "paw_score": score,
            }
            for i, p in enumerate(flag_probs):
                feats[f"flag_{i}"] = p
            vec = np.array([[feats.get(f, 0.0) for f in adopt_features]], dtype=np.float32)
            probs = adopt_sess.run(None, {"input": vec})[0][0]
            probs = [float(p) for p in probs]
            risk = probs[3] + probs[4]
            priority = float(np.clip(0.5 * score / 100 + 0.5 * risk + 0.15 * (1 - max(probs)), 0, 1))
            records.append({
                "row": row, "img": img, "score": score, "flag_probs": flag_probs,
                "probs": probs, "risk": risk, "priority": priority,
            })
        except Exception as e:
            continue
    records.sort(key=lambda r: r["priority"], reverse=True)

    # pick 8 pets across the priority range: 4 dogs + 4 cats, clean unique names, spread over 4 priority bands
    fallback_names = ["Luna", "Milo", "Coco", "Bella", "Rocky", "Daisy", "Oreo", "Leo", "Mochi", "Pepper"]
    bad_names = {"", "no name yet", "nan", "anonymous", "none", "unknown"}
    chosen = []
    seen_names = set()
    species_count = {1: 0, 2: 0}
    fb_i = 0
    chosen_ids = set()

    def assign_name(rec):
        nonlocal fb_i
        raw = str(rec["row"].get("Name", "")).strip()
        words = raw.split()
        if (raw.lower() in bad_names or "/" in raw or len(raw) > 12 or len(words) > 2
                or any(w.isupper() and len(w) > 1 for w in words)):
            raw = ""
        if not raw or raw.lower() in seen_names:
            while fb_i < len(fallback_names) and fallback_names[fb_i].lower() in seen_names:
                fb_i += 1
            if fb_i >= len(fallback_names):
                return False
            raw = fallback_names[fb_i]
            fb_i += 1
        rec["chosen_name"] = raw[:22].strip()
        seen_names.add(raw.lower())
        return True

    def add(rec, cap=4):
        if id(rec) in chosen_ids:
            return False
        fp = rec["flag_probs"]
        if fp[7] > 0.35 or fp[8] > 0.50 or fp[10] > 0.50:  # avoid collages, people-first and text-heavy photos
            return False
        t = int(rec["row"]["Type"])
        if species_count.get(t, 0) >= cap:
            return False
        if not assign_name(rec):
            return False
        species_count[t] = species_count.get(t, 0) + 1
        chosen.append(rec)
        chosen_ids.add(id(rec))
        return True

    bands = np.array_split(np.arange(len(records)), 4)
    for band in bands:
        for t in (1, 2):
            for idx in band:
                rec = records[int(idx)]
                if int(rec["row"]["Type"]) == t and add(rec):
                    break
    for rec in records:
        if len(chosen) >= 8:
            break
        if species_count.get(int(rec["row"]["Type"]), 0) >= 4:
            continue
        add(rec)
    # sort final: highest priority first so the hero/spotlight is a strong candidate
    chosen.sort(key=lambda r: r["priority"], reverse=True)

    pets = []
    for i, rec in enumerate(chosen):
        row = rec["row"]
        name = rec.get("chosen_name") or f"Friend {i + 1}"
        species = "Dog" if int(row["Type"]) == 1 else "Cat"
        breed = breed_map.get(int(row["Breed1"]), "Mixed breed")
        age = int(row["Age"]) if pd.notna(row["Age"]) else 12
        age_label = f"{age} months" if age < 24 else f"{age // 12} year{'s' if age // 12 > 1 else ''}"
        state = state_map.get(int(row["State"]), "Malaysia") if pd.notna(row["State"]) else "Malaysia"
        shelter = f"Demo Rescue · {state}"
        # re-save a web-friendly photo
        web_path = out_dir / f"p{i+1:02d}.jpg"
        img = rec["img"]
        img.thumbnail((900, 900))
        img.save(web_path, "JPEG", quality=88)
        flag_probs = rec["flag_probs"]
        probs = rec["probs"]
        best = int(np.argmax(probs))
        priority = rec["priority"]
        plabel = "High" if priority >= 0.66 else "Medium" if priority >= 0.38 else "Low"
        desc = str(row.get("Description", "") or "").replace("\n", " ").strip()
        desc = " ".join(desc.split())
        blurb = desc[:170] + ("…" if len(desc) > 170 else "") if desc else "A rescue pet waiting for a loving home."
        flags_payload = [{"key": k, "prob": round(float(p), 3)} for k, p in zip(FLAGS, flag_probs)]
        pets.append({
            "id": f"p{i+1:02d}",
            "name": name,
            "species": species,
            "breed": breed,
            "ageMonths": age,
            "ageLabel": age_label,
            "gender": {1: "Male", 2: "Female", 3: "Mixed"}.get(int(row["Gender"]), "Unknown") if pd.notna(row["Gender"]) else "Unknown",
            "shelter": shelter,
            "state": state,
            "photo": f"assets/pets/p{i+1:02d}.jpg",
            "pawScore": round(rec["score"], 1),
            "flags": flags_payload,
            "adoptionProbs": [round(p, 4) for p in probs],
            "adoptionBest": best,
            "adoptionLabel": LABELS[best],
            "slowRisk": round(rec["risk"], 3),
            "priority": round(priority, 3),
            "priorityLabel": plabel,
            "blurb": blurb,
            "tips": [k for k, p in zip(FLAGS, flag_probs) if p > 0.5],
            "boopsBase": int(40 + 160 * (1 - min(1, rec["risk"])) + 10 * (i % 3)),
            "raisedBase": int(120 + 380 * (1 - min(1, rec["risk"])) + 20 * ((i * 7) % 5)),
            "demoSample": True,
        })
    payload = {
        "note": "Demo pets are samples from PetFinder.my's public starter dataset (Adoption Prediction). "
                "Shelter names, boop counts and raised amounts are fictional demo values. Scores come from the "
                "exported ONNX models.",
        "pets": pets,
    }
    (APP / "data" / "demo_pets.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("wrote", len(pets), "pets")
    for p in pets:
        print(p["id"], p["name"], p["species"], p["breed"], "score", p["pawScore"], "priority", p["priority"],
              p["priorityLabel"], "adoption", p["adoptionLabel"], "photo", p["photo"])


if __name__ == "__main__":
    main()

# Pipeline annotation + verification

Ce dossier ajoute un pipeline court pour preparer une relecture dataset a partir de ton modele YOLO deja entraine.

## Ce que fait le script

`annotate_and_verify.py` :

- lit une video, une image, un dossier, une webcam ou un flux,
- echantillonne les frames,
- lance YOLO,
- ecrit des labels au format YOLO,
- sauvegarde les crops,
- envoie les cas cibles a `qwen3.5` via Ollama,
- genere un `review.csv`, un `review.jsonl` et un `review_report.html`.

## Prerequis

- Activer le `venv` du projet ou utiliser `C:\Projets\Ruche\SmartHive\venv\Scripts\python.exe`
- Avoir `ollama serve` lance si tu veux la verification LLM

## Commande type

```powershell
& "C:\Projets\Ruche\SmartHive\venv\Scripts\python.exe" `
  "C:\Projets\Ruche\SmartHive\smarthive-portfolio\ai-vision\pipeline\annotate_and_verify.py" `
  --source "C:\Projets\Ruche\SmartHive\videostest\Pourquoi les frelons attaquent les abeilles .mp4" `
  --output "C:\Projets\Ruche\SmartHive\smarthive-portfolio\ai-vision\runs\review_pipeline\demo" `
  --model "C:\Projets\Ruche\SmartHive\smarthive-portfolio\ai-vision\models\best.pt" `
  --frame-step 20 `
  --review-threshold 0.55 `
  --priority-classes frelon `
  --ollama-model "qwen3.5:9b" `
  --max-llm-reviews 10
```

## Sorties

- `frames/` : frames sources sauvegardees
- `annotated/` : frames avec boites YOLO
- `labels/` : labels YOLO auto-generes
- `crops/` : crops par detection
- `review/review.csv` : table a relire et enrichir a la main
- `review/review.jsonl` : meme contenu en JSONL
- `review_report.html` : galerie rapide des items a verifier

## Workflow conseille

1. Lancer le pipeline sur une ou deux videos courtes.
2. Ouvrir `review_report.html` pour voir les cas douteux.
3. Corriger les faux positifs et faux labels dans `review.csv`.
4. Reimporter les `frames/` et `labels/` corriges dans Roboflow ou CVAT.
5. Re-entrainer ensuite avec les cas rates ou ambigus.

## Reglages utiles

- `--frame-step 10` : plus de frames, plus de data
- `--frame-step 30` : plus rapide, moins de redondance
- `--review-threshold 0.45` : revue LLM plus selective
- `--priority-classes frelon` : bon choix si tu veux surveiller surtout les faux frelons
- `--disable-llm` : si tu veux uniquement la queue manuelle

## Limite importante

Le LLM ne doit pas verifier toutes les detections. Il faut le garder pour :

- les detections faibles,
- les classes critiques,
- les frames ambigues.

Sinon tu perds du temps et tu introduis du bruit au lieu d'assainir le dataset.

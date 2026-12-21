"""Entraîne YOLO11n sur Bee-Hornet-Detect (Roboflow, CC BY 4.0).

Télécharger le jeu au format YOLOv11 dans dataset/, puis : python train.py
"""

from ultralytics import YOLO

if __name__ == "__main__":
    YOLO("yolo11n.pt").train(
        data="dataset/data.yaml",
        name="smarthive",
        epochs=100,
        patience=20,
        imgsz=640,
        batch=48,
        optimizer="AdamW",
        lr0=0.001,
        cos_lr=True,
        close_mosaic=10,
        workers=4,
    )

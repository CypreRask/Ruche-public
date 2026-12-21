# Détection des abeilles et des frelons

## Modèle

YOLO11n, préentraîné sur COCO, puis entraîné sur [Bee-Hornet-Detect](https://universe.roboflow.com/imgprocess-n3bpn/bee-hornet-detect) (2 238 images annotées, licence CC BY 4.0) : 640 px, AdamW, 100 époques au plus avec arrêt anticipé.

<img src="images/courbe-pr.png" alt="Courbe précision-rappel : frelon 0,994, abeille 0,771, ensemble 0,883" width="560">

Le meilleur score F1 est de 0,87, pour un seuil de confiance de 0,44. Les abeilles sont nettement moins bien détectées que les frelons.

## Vitesse sur Raspberry Pi 4

Mesures du 11 novembre 2025.

| Format | Résolution | Images/s |
|---|---|---|
| NCNN | 416 px | 3,14 |
| TFLite INT8 | 416 px | 3,03 |
| TFLite FP16 | 416 px | 2,50 |
| PyTorch | 416 px | 2,17 |
| NCNN | 320 px | 3,52 |
| NCNN | 256 px | 4,16 |

NCNN est le plus rapide des quatre formats. L'objectif de 5 images par seconde n'est pas atteint à ces résolutions. Le script est [vision/benchmark.py](../vision/benchmark.py).

## Limites

- Le comptage se fait image par image, sans suivi : un même insecte est recompté à chaque image. Les nombres affichés sont ceux de l'image en cours.
- Sur un gros plan de l'entrée d'une ruche, vidéo absente du jeu d'entraînement, plusieurs abeilles ont été classées frelons. Une alerte demande donc une vérification à l'image.
- Sur la vidéo de Savoie du README, filmée au téléphone dans l'herbe, le modèle seul prend des épis pour des abeilles. `annotate.py` écarte presque toutes ces erreurs grâce au mouvement et au décor, mais des abeilles en vol dans l'herbe restent manquées. Le calcul se fait après coup, sur un ordinateur : il est trop lourd pour le direct sur Raspberry Pi. Il faudrait réentraîner le modèle avec des images de l'emplacement prévu.
- Une caméra en continu consomme trop pour une petite batterie. Une piste est de ne la réveiller qu'au son d'un frelon.

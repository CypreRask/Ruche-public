# SmartHive, une ruche connectée

Une ruche qui mesure sa masse, sa température, son humidité et la lumière, et une caméra qui compte les abeilles et repère les frelons. Le tout s'affiche en direct dans un tableau de bord.

Prototype construit au FabLab Valrose (Université Côte d'Azur). L'électronique a été testée en intérieur ; elle n'a pas encore passé de saison dehors.

<table>
  <tr>
    <td width="42%"><img src="docs/images/prototype.jpg" alt="La ruche bleue sur son support de pesée, avec le boîtier électronique ouvert devant"></td>
    <td width="58%"><img src="docs/images/ruche-detection.webp" alt="Animation : à l'entrée d'une ruche orange, le modèle encadre les abeilles"></td>
  </tr>
  <tr>
    <td>Le prototype et son boîtier d'acquisition</td>
    <td>Les abeilles repérées à l'entrée d'une ruche, en Savoie</td>
  </tr>
</table>

## Comment ça marche

```mermaid
flowchart LR
  C[Capteurs] --> A[Arduino + LoRa]
  A -- LoRaWAN 868 MHz --> T[The Things Network]
  T -- MQTT --> B[Backend FastAPI]
  V[Caméra + YOLO11n] -- comptages --> B
  B -- WebSocket --> D[Tableau de bord SvelteKit]
  V -- vidéo annotée --> D
```

| Dossier | Contenu |
|---|---|
| [`firmware/`](firmware) | code Arduino du nœud capteurs et décodeur The Things Network |
| [`backend/`](backend) | API, réception MQTT, historique CSV, simulateur de mesures |
| [`vision/`](vision) | modèle entraîné, serveur vidéo, export et mesures de vitesse |
| [`dashboard/`](dashboard) | interface web |

## L'électronique

<img src="docs/images/cablage.svg" alt="Schéma de câblage : HX711, DS18B20, Si7021 et TSL2591 reliés à l'Arduino, qui pilote un shield LoRa">

Une jauge de force pèse la ruche. Une sonde DS18B20 prend la température à l'intérieur, un Si7021 celle de l'air extérieur et son humidité, un TSL2591 la lumière. L'Arduino regroupe ces cinq valeurs dans une trame de 20 octets et l'envoie en LoRaWAN.

Le brochage, le format de la trame, l'étalonnage de la balance et les limites de temps d'émission sont dans [docs/ELECTRONIQUE.md](docs/ELECTRONIQUE.md).

## La détection

Le modèle est un YOLO11n entraîné sur [Bee-Hornet-Detect](https://universe.roboflow.com/imgprocess-n3bpn/bee-hornet-detect), puis converti en NCNN pour tourner sur Raspberry Pi 4.

Pour une vidéo filmée de loin ou à la main, comme celle du haut de la page, [`vision/annotate.py`](vision/annotate.py) agrandit l'image par zones et écarte ce qui fait partie du décor.

| | Frelon | Abeille | Ensemble |
|---|---|---|---|
| Précision moyenne (mAP@0.5) | 0,994 | 0,771 | 0,883 |

Sur le Raspberry Pi, il traite 3,1 images par seconde en 416 px et 4,2 en 256 px. Les scores viennent du jeu de validation. Sur des images très différentes, par exemple un gros plan de l'entrée, il lui arrive de prendre une abeille pour un frelon, ou un épi d'herbe pour une abeille. Le détail est dans [docs/VISION.md](docs/VISION.md).

## Le tableau de bord

<img src="docs/images/tableau-de-bord.png" alt="Tableau de bord : quatre mesures, la vidéo annotée et le nombre d'insectes">
<img src="docs/images/historique.png" alt="Page Historique : courbes de température et de poids">

Les mesures de ces captures sont simulées.

## Essayer sans ruche

Il faut Python 3.10 ou plus et Node.js 20.19 ou plus. Chaque bloc se lance dans son propre terminal.

```bash
cd backend
pip install -r requirements.txt
python main.py                      # http://localhost:2000/docs
```

```bash
cd backend
python simulate.py --fill 48        # 48 h d'historique simulé, puis une mesure toutes les 2 s
```

```bash
cd dashboard
npm ci
npm run dev -- --port 2001          # http://localhost:2001
```

Pour la vidéo, avec une webcam ou un fichier :

```bash
cd vision
pip install -r requirements.txt
VIDEO_SOURCE=0 python server.py
```

Pour recevoir une vraie ruche, renseigner les variables `MQTT_*` décrites dans [.env.example](.env.example).

`--fill` remplace le fichier `history.csv` existant. Les tests du backend se lancent avec `pip install -r requirements-dev.txt` puis `pytest`.

## Crédits

Mathis Steinmann : backend, tableau de bord, entraînement et export du modèle, intégration.
Didier Orlandi, enseignant au FabLab : initiateur du projet, électronique et base du firmware.

Les bibliothèques, le jeu de données et la vidéo utilisés sont listés dans [CREDITS.md](CREDITS.md).

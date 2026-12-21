# Électronique et firmware

<img src="images/boitier.jpg" alt="Boîtier ouvert : shield LoRa rouge sur l'Arduino, antenne blanche et faisceau des capteurs" width="620">

## Brochage

| Composant | Rôle | Liaison | Broches |
|---|---|---|---|
| HX711 + jauge de force | masse de la ruche | série 2 fils | DOUT D3, CLK D4 |
| DS18B20 | température intérieure | OneWire | D12 |
| Si7021 | température et humidité extérieures | I²C | SDA, SCL |
| TSL2591 | luminosité | I²C | SDA, SCL |
| Shield LoRa (SX1276) | émission 868 MHz | SPI | NSS D10, RST D9, DIO0 à DIO2 sur D2, D6 et D7 |

La ligne OneWire a besoin d'une résistance de tirage de 4,7 kΩ vers l'alimentation.

## Choix de la carte

Avec les réglages par défaut de la bibliothèque LMIC, le programme occupe 40,7 Ko. Il tient sur un Arduino Mega 2560 (16 % de la mémoire) et dépasse la capacité d'un Uno (39,7 Ko pour 32,3 Ko disponibles). Sur un Uno, D12 sert aussi au bus SPI : il faudrait déplacer le DS18B20.

Ces tailles viennent d'une compilation avec `arduino-cli` et LMIC réglée sur `CFG_eu868`.

## Trame LoRaWAN

Port 1, 20 octets, cinq flottants de 4 octets, octet de poids faible en premier.

| Octets | Mesure | Champ décodé |
|---|---|---|
| 0 à 3 | température intérieure (°C) | `temperature1` |
| 4 à 7 | masse (kg) | `masse` |
| 8 à 11 | température extérieure (°C) | `temperature2` |
| 12 à 15 | humidité (%) | `humd` |
| 16 à 19 | luminosité (valeur brute du capteur, pas des lux) | `lum` |

Le décodeur à coller dans la console The Things Network est [firmware/ttn/decoder.js](../firmware/ttn/decoder.js). Un test du backend vérifie toute la chaîne, de la trame aux champs de l'API.

## Temps d'émission

En SF7, une trame de 20 octets occupe l'antenne environ 72 ms. L'intervalle de 20 s du firmware respecte la limite européenne de 1 %, mais dépasse largement les 30 s d'émission par jour admises sur le réseau public The Things Network. Pour un usage continu, régler `TX_INTERVAL` sur 240 s ou plus.

## Balance

Au démarrage, le firmware lit la jauge et prend cette valeur comme zéro : la ruche doit donc être démarrée à vide. Le facteur `calibrationFactor` (-40000) correspond à la jauge du prototype. Pour une autre jauge, poser une masse connue et l'ajuster jusqu'à lire la bonne valeur.

Une coupure de courant avec la ruche en place remet la masse à zéro. Enregistrer le zéro en EEPROM réglerait ce problème.

## Mise en route

1. Installer les bibliothèques MCCI LoRaWAN LMIC, HX711 Arduino Library, OneWire, DallasTemperature, Adafruit Si7021 et Adafruit TSL2591.
2. Dans `lmic_project_config.h`, activer `CFG_eu868` et désactiver `CFG_us915`.
3. Copier `secrets.example.h` en `secrets.h` et y coller les clés ABP de l'appareil.
4. Compiler et téléverser `firmware/smarthive_node`.

// Noeud capteurs SmartHive : Arduino Uno + shield LoRa, activation ABP.
// Base : Didier Orlandi, FabLab Valrose. Câblage : docs/ELECTRONIQUE.md

#include <SPI.h>
// choisir la bonne fréquence dans le fichier lmic_project_config.h de la bibliothéque : MCCI LoRaWAN LMIC library 
#include <lmic.h>
#include <hal/hal.h>

//Sensors librairies
#include "HX711.h"
#include <OneWire.h> //Librairie du bus OneWire pour le capteur de Température DS1820
#include <DallasTemperature.h> //Librairie du capteur de température DS1820
#include <Adafruit_Si7021.h>
#include "Adafruit_TSL2591.h"

// HX711 circuit wiring
#define DOUT  3
#define CLK  4

// Température DS18B2
OneWire oneWire(12); //Bus One Wire sur la pin 12 de l'arduino
DallasTemperature sensors(&oneWire); //Utilistion du bus Onewire pour les capteurs
DeviceAddress sensorDeviceAddress; //Vérifie la compatibilité des capteurs avec la librairie

String inputString = "";  // variable de type chaine de caratères qui contiendra les caractères de commande reçue sur le port serie

// calibration capteur force
float calibrationFactor = -40000;// initialement il y avait quatre capteurs maintenant on travaille avec un seul
long Offset= -236458;

union floatToSend{ // mémoire partagée pour recupérer les 4 bytes d'un float. Une union est un agrégat regroupant des objets de types différents, mais ne pouvant en stocker qu’un seul à la fois ici 4 octets
  float f;
  unsigned char c[4];
};

union floatToSend temp2; //valeur qui contiendra la température 2 DS18B20
union floatToSend temp3; //valeur qui contiendra la température 3 Si7021
union floatToSend humidity; //valeur qui contiendra l'humidité Si7021
union floatToSend masseRuche; //valeur qui contiendra la masse de le ruche
union floatToSend luminosity;

// Clés de session et adresse LoRaWAN : à définir dans secrets.h (voir secrets.example.h)
#include "secrets.h"

// These callbacks are only used in over-the-air activation, so they are
// left empty here (we cannot leave them out completely unless
// DISABLE_JOIN is set in config.h, otherwise the linker will complain).
void os_getArtEui (u1_t* buf) { }
void os_getDevEui (u1_t* buf) { }
void os_getDevKey (u1_t* buf) { }

static osjob_t sendjob;

// Schedule TX every this many seconds (might become longer due to duty
// cycle limitations).
const unsigned TX_INTERVAL = 20;

// Pin mapping
const lmic_pinmap lmic_pins = {
    .nss = 10,
    .rxtx = LMIC_UNUSED_PIN,
    .rst = 9,
    .dio = {2, 6, 7},
};



HX711 scale;
Adafruit_Si7021 sensorTmpHum = Adafruit_Si7021();

void setup() {
  Serial.begin(9600);
  scale.begin(DOUT, CLK);
 // while (!Serial) {
  //  ; // wait for serial port to connect. Needed for native USB port only
  //}
  Serial.println("Démarrage.....");
  delay (5000);// necessaire pour que l'ampli HX71 puisse régler correctement le zéro ou la calibration ?
  
  //pour faire le tare : (zero quand rien sur la ruche)
  Offset = scale.read_average(); //Get a baseline reading
  delay(500);
  Serial.print("Zero factor: "); //This can be used to remove the need to tare the scale. Useful in permanent scale projects.
  Serial.println(Offset);


  scale.set_scale(calibrationFactor); // valeur calibrage capteur 1
  //scale.tare(); //Assuming there is no weight on the scale at start up, reset the scale to 0
  scale.set_offset(Offset);
  delay(2000);

  // capteur DS18B20 température initialisation 
  sensors.begin(); //Activation des capteurs
  sensors.getAddress(sensorDeviceAddress, 0); //Demande l'adresse du capteur à l'index 0 du bus
  sensors.setResolution(sensorDeviceAddress, 12); //Résolutions possibles: 9,10,11,12


  //2591 lumx
  Adafruit_TSL2591 tsl = Adafruit_TSL2591(2591);
 float luminosite = tsl.getLuminosity(TSL2591_VISIBLE);
 uint16_t lux = tsl.getLuminosity(TSL2591_VISIBLE);
  Serial.print(F("Luminosité: "));
  Serial.println(lux, DEC);


  // capteur Si7020 (temp, humidité)
  if (!sensorTmpHum.begin()) {
    Serial.println("Did not find Si7021 sensor!");
    while (true)
      ;
  }
  // lorawan init
  lmicInit();
}

// boucle loop
void loop() {
  os_runloop_once();
}// end loop


// lecture

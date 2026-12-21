// données envoyées au format JSON (pour MQTT) sur le port série

void LectureCapteurs() {// fonction qui envoie les valeurs de l'éclairement et du temps  {"E_Lux":E_Lux,"temps":leTemps})
  
  //LectureMasse();// lecture capteur masse
  sensors.requestTemperatures(); //Demande la température aux capteurs DS18B20
  int temperatureInt = sensors.getTempCByIndex(0)*100;// enregistre la valeur de la température
  temp2.f = (float)temperatureInt/100.0;// pour avoir au maximum 2 chifres après la virgule
  Serial.print("Temperature : ");
  Serial.println(temp2.f) ;
  // Si7021
  int temp3int = sensorTmpHum.readTemperature()*100;
  temp3.f = (float)temp3int/100.0;

  int humidityint = sensorTmpHum.readHumidity()*100;
  humidity.f = (float)humidityint/100.0;

  //lumi2591
  Adafruit_TSL2591 tsl = Adafruit_TSL2591(2591);
  int luminosityint = tsl.getLuminosity(TSL2591_VISIBLE);
  luminosity.f = (float)luminosityint;



  LectureMasse();  
  // envoi des données port série console arduino
  String chaine = "{\"Temp2\":";   // il faut toujours initialiser la chaine avant de concaténer à la ligne suivante
  Serial.println(chaine + temp2.f +",\"masse\":"+ masseRuche.f + ",\"lumi\":"+luminosity.f + ",\"temp3\":"+temp3.f +",\"humid\":"+humidity.f +"}");
  
}

void LectureMasse(){
  //scale.set_scale(calibrationFactor); //This value is obtained by using the SparkFun_HX711_Calibration sketch
  //scale.set_offset(Offset[0]);
  delay(5000);
  //int masseRucheint = scale.get_units()*100;
  float masse = scale.get_units();
  //Serial.println("masse ");
  //Serial.println(masse);
  masseRuche.f = masse;
  //masseRuche.f = (float)masseRucheint/100.0;
    
}

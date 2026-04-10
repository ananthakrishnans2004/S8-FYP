// ============================================================
// SMART APPLIANCE LED CONTROL (ARDUINO)
// ============================================================

int pins[] = {2,3,4,5,6,7};  // fridge, ac, lights, fans, washing_machine, tv
int numPins = 6;

void setup() {
  Serial.begin(9600);

  for(int i=0;i<numPins;i++){
    pinMode(pins[i], OUTPUT);
    digitalWrite(pins[i], LOW);
  }
}

void loop() {

  if(Serial.available() > 0){

    String data = Serial.readStringUntil('\n');

    // Expecting 6 characters like 101010
    if(data.length() >= 6){

      for(int i=0;i<numPins;i++){

        if(data[i] == '1'){
          digitalWrite(pins[i], HIGH);
        }
        else{
          digitalWrite(pins[i], LOW);
        }
      }
    }
  }
}
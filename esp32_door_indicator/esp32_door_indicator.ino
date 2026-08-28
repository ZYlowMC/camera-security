// Reads single-char state commands from the PC over USB serial and drives the
// green/red LEDs + buzzer accordingly. Protocol (see door_indicator.py):
//   'G' -> grant  (green on, red/buzzer off)
//   'D' -> deny   (red on, buzzer pulses)
//   'I' -> idle   (all off)

#define GREEN_LED_PIN 13
#define RED_LED_PIN 14
#define BUZZER_PIN 27

#define BUZZER_FREQ_HZ 2000
#define BUZZER_ON_MS 300
#define BUZZER_OFF_MS 700

enum DoorState { IDLE, GRANT, DENY };

DoorState state = IDLE;
unsigned long buzzerToggleAt = 0;
bool buzzerOn = false;

void applyState() {
  digitalWrite(GREEN_LED_PIN, state == GRANT ? HIGH : LOW);
  digitalWrite(RED_LED_PIN, state == DENY ? HIGH : LOW);
  if (state != DENY) {
    noTone(BUZZER_PIN);
    buzzerOn = false;
  }
}

void setup() {
  pinMode(GREEN_LED_PIN, OUTPUT);
  pinMode(RED_LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  applyState();
  Serial.begin(115200);
}

void loop() {
  if (Serial.available() > 0) {
    char c = Serial.read();
    DoorState newState = state;
    if (c == 'G') newState = GRANT;
    else if (c == 'D') newState = DENY;
    else if (c == 'I') newState = IDLE;

    if (newState != state) {
      state = newState;
      applyState();
      buzzerToggleAt = millis();
    }
  }

  if (state == DENY) {
    unsigned long now = millis();
    unsigned long interval = buzzerOn ? BUZZER_ON_MS : BUZZER_OFF_MS;
    if (now - buzzerToggleAt >= interval) {
      buzzerOn = !buzzerOn;
      buzzerToggleAt = now;
      if (buzzerOn) tone(BUZZER_PIN, BUZZER_FREQ_HZ);
      else noTone(BUZZER_PIN);
    }
  }
}

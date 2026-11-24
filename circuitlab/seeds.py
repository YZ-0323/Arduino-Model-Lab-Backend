"""Ten small explicitly specified circuit families, with parameter variants.

These are generated teaching samples, NOT scraped human-verified netlists.
All variants of one family must remain in the same dataset split.
"""
import random
from .schema import validate

FAMILIES=['blink','fade','analog_read','pot_pwm','button_pullup','tone','dual_led','button_debounce','traffic_light','hysteresis']
SPLITS={'train':FAMILIES[:6],'validation':FAMILIES[6:8],'test':FAMILIES[8:]}
SOURCES={
 'blink':'basics/Blink','fade':'basics/Fade','analog_read':'basics/AnalogReadSerial','pot_pwm':'analog/AnalogInOutSerial',
 'button_pullup':'digital/InputPullupSerial','tone':'digital/toneMelody','dual_led':'basics/Blink',
 'button_debounce':'digital/Debounce','traffic_light':'basics/Blink','hysteresis':'basics/AnalogReadSerial'}

def make(family,variant=0):
    if family not in FAMILIES:raise ValueError(family)
    rng=random.Random(f'{family}:{variant}')
    pin=rng.choice([3,5,6,9,10,11]);delay=rng.choice([150,250,400,500,750,1000]);res=rng.choice([220,330,470])
    analog=rng.choice([0,1,2]);button=rng.choice([2,4,7,8,12]);freq=rng.choice([440,660,880,1000])
    parts=[{'id':'uno','type':'uno','name':'Arduino Uno R3','value':''}];wires=[]
    def part(pid,typ,name,value=''):parts.append({'id':pid,'type':typ,'name':name,'value':str(value)})
    def wire(a,b,color='green'):
        ap,an=a.split(':');bp,bn=b.split(':');wires.append({'from':{'part':ap,'pin':an},'to':{'part':bp,'pin':bn},'color':color})
    def led(n,p):
        part(f'led{n}','led','LED','red');part(f'r{n}','resistor','Resistor',res)
        wire(f'uno:D{p}',f'r{n}:1');wire(f'r{n}:2',f'led{n}:A');wire(f'led{n}:C','uno:GND','black')
    def pot():
        part('pot1','potentiometer','Potentiometer','10000');wire('uno:5V','pot1:VCC','red');wire('uno:GND','pot1:GND','black');wire(f'uno:A{analog}','pot1:SIG')
    def btn():part('btn1','pushbutton','Pushbutton');wire(f'uno:D{button}','btn1:1');wire('btn1:2','uno:GND','black')
    if family=='blink':
        led(1,pin);request=f'Connect an external red LED to Arduino Uno D{pin} through a {res} ohm series resistor. Toggle it every {delay} ms. Provide complete wiring and code.'
        code=f'const int LED_PIN = {pin};\nvoid setup() {{ pinMode(LED_PIN, OUTPUT); }}\nvoid loop() {{ digitalWrite(LED_PIN, HIGH); delay({delay}); digitalWrite(LED_PIN, LOW); delay({delay}); }}'
        check=f'The LED on D{pin} is on for {delay} ms and off for {delay} ms.'
    elif family=='fade':
        led(1,pin);request=f'Drive an LED from Uno PWM pin D{pin} through a {res} ohm series resistor. Fade from 0 to 255 and back to 0, waiting 5 ms per step.'
        code=f'const int LED_PIN = {pin};\nvoid setup() {{ pinMode(LED_PIN, OUTPUT); }}\nvoid loop() {{ for (int v=0; v<=255; ++v) {{ analogWrite(LED_PIN,v); delay(5); }} for (int v=254; v>0; --v) {{ analogWrite(LED_PIN,v); delay(5); }} }}'
        check='The LED fades up and down continuously. PWM values stay within 0-255.'
    elif family=='analog_read':
        pot();request=f'Read a 10k ohm potentiometer on Uno A{analog}. Connect its outer terminals to 5V and GND and its wiper to the input. Print the raw reading at 9600 baud every {delay} ms.'
        code=f'void setup() {{ Serial.begin(9600); }}\nvoid loop() {{ Serial.println(analogRead(A{analog})); delay({delay}); }}';check='Turning the potentiometer changes the raw serial reading within 0-1023.'
    elif family=='pot_pwm':
        pot();led(1,pin);request=f'Build a potentiometer-controlled Uno LED dimmer. Connect the 10k ohm potentiometer wiper to A{analog} and the LED to PWM D{pin} through a {res} ohm resistor. Linearly map readings of 0-1023 to brightness values of 0-255.'
        code=f'const int LED_PIN={pin};\nvoid setup() {{ pinMode(LED_PIN,OUTPUT); }}\nvoid loop() {{ int brightness=map(analogRead(A{analog}),0,1023,0,255); analogWrite(LED_PIN,brightness); delay(10); }}';check='The potentiometer endpoints correspond to LED off and maximum PWM brightness.'
    elif family in ['button_pullup','button_debounce']:
        btn();led(1,pin);request=f'Connect a button between Uno D{button} and GND using INPUT_PULLUP. Connect an external LED to D{pin} through a {res} ohm series resistor. Turn it on while pressed and off when released.'
        if family=='button_pullup':
            code=f'const int BUTTON={button}, LED_PIN={pin};\nvoid setup() {{ pinMode(BUTTON,INPUT_PULLUP); pinMode(LED_PIN,OUTPUT); }}\nvoid loop() {{ digitalWrite(LED_PIN,digitalRead(BUTTON)==LOW ? HIGH : LOW); }}'
        else:
            request+=' Use millis() for nonblocking debounce with a 50 ms interval.'
            code=f'''const int BUTTON={button}, LED_PIN={pin};
int lastRaw=HIGH, stable=HIGH;
unsigned long changedAt=0;
void setup() {{ pinMode(BUTTON,INPUT_PULLUP); pinMode(LED_PIN,OUTPUT); }}
void loop() {{
  int raw=digitalRead(BUTTON);
  if(raw!=lastRaw) changedAt=millis();
  if(millis()-changedAt>=50) stable=raw;
  lastRaw=raw;
  digitalWrite(LED_PIN,stable==LOW ? HIGH : LOW);
}}'''
        check='Pressed reads LOW with the LED on. Released reads HIGH with the LED off.'
    elif family=='tone':
        part('bz1','buzzer','Piezo buzzer');wire(f'uno:D{pin}','bz1:+');wire('bz1:-','uno:GND','black')
        request=f'Use Uno D{pin} and a small piezo buzzer to sound at {freq} Hz for {delay} ms, then pause for {delay} ms. Repeat continuously.'
        code=f'const int BUZZER={pin};\nvoid setup() {{}}\nvoid loop() {{ tone(BUZZER,{freq}); delay({delay}); noTone(BUZZER); delay({delay}); }}';check=f'The piezo buzzer sounds intermittently at {freq} Hz. Use a small piezo, not a high-power speaker.'
    elif family=='dual_led':
        p1,p2=rng.sample([3,5,6,9,10,11],2);led(1,p1);led(2,p2)
        request=f'Connect LEDs to Uno D{p1} and D{p2}, each with its own {res} ohm series resistor. Alternate the LEDs every {delay} ms, keeping one on and the other off.'
        code=f'const int L1={p1},L2={p2};\nvoid setup() {{pinMode(L1,OUTPUT);pinMode(L2,OUTPUT);}}\nvoid loop() {{digitalWrite(L1,HIGH);digitalWrite(L2,LOW);delay({delay});digitalWrite(L1,LOW);digitalWrite(L2,HIGH);delay({delay});}}';check='Only one LED is lit during each stable phase, and the LEDs take turns.'
    elif family=='traffic_light':
        pins=rng.sample([3,5,6,9,10,11],3)
        for n,p in enumerate(pins,1):led(n,p)
        request=f'Connect red, yellow, and green LEDs to Uno D{pins[0]}, D{pins[1]}, and D{pins[2]}, respectively, each through a {res} ohm series resistor. Cycle red for 3 seconds, green for 3 seconds, then yellow for 1 second. Light only one LED at a time.'
        for p,c in zip([x for x in parts if x['type']=='led'],['red','yellow','green']):p['value']=c
        code=f'''const int RED={pins[0]},YELLOW={pins[1]},GREEN={pins[2]};
void setup() {{pinMode(RED,OUTPUT);pinMode(YELLOW,OUTPUT);pinMode(GREEN,OUTPUT);}}
void loop() {{digitalWrite(RED,HIGH);delay(3000);digitalWrite(RED,LOW);digitalWrite(GREEN,HIGH);delay(3000);digitalWrite(GREEN,LOW);digitalWrite(YELLOW,HIGH);delay(1000);digitalWrite(YELLOW,LOW);}}''';check='The sequence is red, green, yellow for 3, 3, and 1 seconds, with no overlapping lights.'
    else:
        low,high=rng.choice([(10,40),(30,90),(20,60)]);pot();led(1,pin)
        request=f'Simulate watering control with Uno. Map a 10k ohm potentiometer on A{analog} to humidity 0-100. Use an LED on D{pin} with a {res} ohm series resistor only as a pump indicator; do not connect a real motor. Start below {low}, stop at or above {high}, and retain the previous state between thresholds.'
        code=f'''const int INDICATOR={pin};
bool watering=false;
void setup() {{pinMode(INDICATOR,OUTPUT);Serial.begin(9600);}}
void loop() {{int humidity=map(analogRead(A{analog}),0,1023,0,100);if(!watering && humidity<{low}) watering=true;else if(watering && humidity>={high}) watering=false;digitalWrite(INDICATOR,watering ? HIGH : LOW);Serial.println(humidity);delay(20);}}''';check=f'Start below {low} and stop at {high}. Retain the state between thresholds. The LED only simulates pump status.'
    plan={'title':family,'summary':'Arduino Uno teaching circuit. Dynamic simulation has not been verified.','parts':parts,'wires':wires,
          'steps':['Place the components and set the listed values.','Connect each wire using the specified pin names. Check power and ground first.','Upload the code, run the simulation, and verify each check.'],
          'code':code,'checks':[check,'Verify all wire endpoints and current-limiting resistors.']}
    return {'id':f'{family}-{variant:03d}','family':family,'kind':'circuit','origin':'synthetic_template',
            'source_urls':['https://docs.arduino.cc/built-in-examples/'+SOURCES[family]+'/'],
            'license':'CC0-1.0','instruction':request,'plan':validate(plan)}

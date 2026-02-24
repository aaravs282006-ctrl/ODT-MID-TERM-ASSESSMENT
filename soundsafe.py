from machine import Pin, PWM
import neopixel
import time

# --- PINS & SETUP ---
SOUND_PIN = 14
LED_PIN = 4
BUZ_PIN = 15


NUM_LEDS = 16
BRIGHTNESS = 0.3

np = neopixel.NeoPixel(Pin(LED_PIN), NUM_LEDS)
mic = Pin(SOUND_PIN, Pin.IN)
buzzer = PWM(Pin(BUZ_PIN), duty=0)

# --- THE 4-KNOCK RATIO CONFIGURATION ---
TARGET_KNOCKS = 4
# Rhythm: Dun... Dun-dun-dun
# Ratio 1 (Pause 1 vs Pause 2) = 2.0 (First pause is twice as long)
# Ratio 2 (Pause 2 vs Pause 3) = 1.0 (Second and third pauses are equal)
TARGET_RATIOS = [2.0, 1.0]       
RATIO_TOLERANCE = 0.6    # Forgiveness window
TIMEOUT = 1500           # Wait 1.5 seconds after the last knock to evaluate

# --- INTERRUPT HANDLING ---
knock_flag = False
isr_time = 0

def mic_heard_sound(pin):
    """Triggers INSTANTLY when the microphone hears a sound."""
    global knock_flag, isr_time
    knock_flag = True
    isr_time = time.ticks_ms()

# Attach the hardware interrupt
mic.irq(trigger=Pin.IRQ_RISING, handler=mic_heard_sound)

# --- HELPER FUNCTIONS ---
knock_times = []
last_processed_knock = 0

def clear_leds():
    for i in range(NUM_LEDS): np[i] = (0,0,0)
    np.write()

def play_tone(freq, duration):
    buzzer.freq(freq)
    buzzer.duty(512)
    time.sleep_ms(duration)
    buzzer.duty(0)

def success_melody():
    """Happy unlock chime"""
    notes = [1047, 1319, 1568, 2093] # C6, E6, G6, C7
    for n in notes:
        play_tone(n, 120)
        time.sleep_ms(30)

def fail_melody():
    """Sad error buzzer"""
    play_tone(300, 300)
    time.sleep_ms(50)
    play_tone(200, 500)

def visual_feedback(knock_count):
    """Lights up the ring from Red to Green per knock"""
    clear_leds()
    
    # Fill based on progress towards 4 knocks (4 LEDs per knock)
    leds_per_knock = NUM_LEDS // TARGET_KNOCKS
    lit_leds = knock_count * leds_per_knock
    if lit_leds > NUM_LEDS: lit_leds = NUM_LEDS
    
    for i in range(NUM_LEDS):
        if i < lit_leds:
            progress = i / NUM_LEDS
            r = int((1 - progress) * 255 * BRIGHTNESS)
            g = int(progress * 255 * BRIGHTNESS)
            np[i] = (r, g, 0)
            
    np.write()

def check_pattern():
    """Evaluates the ratios between the 4 knocks"""
    if len(knock_times) != TARGET_KNOCKS:
        print(f"Wrong number of knocks. Heard {len(knock_times)}, expected {TARGET_KNOCKS}.")
        return False
        
    # Calculate the three intervals
    intervals = []
    for i in range(1, len(knock_times)):
        intervals.append(time.ticks_diff(knock_times[i], knock_times[i-1]))
    
    # Prevent division by zero just in case
    if intervals[1] == 0 or intervals[2] == 0: 
        return False
        
    # Calculate the actual ratios
    ratio_1 = intervals[0] / intervals[1]
    ratio_2 = intervals[1] / intervals[2]
    
    print(f"\nIntervals: {intervals[0]}ms, {intervals[1]}ms, {intervals[2]}ms")
    print(f"Calculated Ratios: {ratio_1:.2f}:1 and {ratio_2:.2f}:1")
    
    # Check if both ratios are within our accepted tolerance
    r1_pass = (TARGET_RATIOS[0] - RATIO_TOLERANCE) <= ratio_1 <= (TARGET_RATIOS[0] + RATIO_TOLERANCE)
    r2_pass = (TARGET_RATIOS[1] - RATIO_TOLERANCE) <= ratio_2 <= (TARGET_RATIOS[1] + RATIO_TOLERANCE)
    
    if r1_pass and r2_pass:
        print("Both ratios match! Access Granted.")
        return True
    else:
        print("Ratio failed. Rhythm was incorrect.")
        return False

# --- MAIN SYSTEM LOOP ---
print("--- 4-Knock Relative Ratio Safe Active ---")
print("Enter your rhythm: Dun... Dun-dun-dun")
clear_leds()
np[0] = (int(255 * BRIGHTNESS), 0, 0) # Base Red LED
np.write()

while True:
    # 1. PROCESS KNOCKS FROM THE INTERRUPT
    if knock_flag:
        knock_flag = False 
        
        # Debounce: Ensure at least 150ms has passed since the last real knock
        if time.ticks_diff(isr_time, last_processed_knock) > 150:
            last_processed_knock = isr_time
            knock_times.append(isr_time)
            
            print(f"Knock {len(knock_times)} detected!")
            
            # Visual and Audio feedback
            play_tone(800, 30) 
            visual_feedback(len(knock_times))

    # 2. CHECK IF USER IS DONE KNOCKING
    if len(knock_times) > 0:
        time_since_last = time.ticks_diff(time.ticks_ms(), last_processed_knock)
        
        # Evaluate after silence
        if time_since_last > TIMEOUT:
            print("\nEvaluating...")
            
            if check_pattern():
                print("ACCESS GRANTED! Safe is Open.")
                
                # Turn Ring full Green
                for i in range(NUM_LEDS): np[i] = (0, int(255*BRIGHTNESS), 0)
                np.write()
                success_melody()
                
                time.sleep(5) 
                print("Re-locking...")
                
            else:
                print("ACCESS DENIED!")
                
                # Flash Red
                for i in range(NUM_LEDS): np[i] = (int(255*BRIGHTNESS), 0, 0)
                np.write()
                fail_melody()
                
            # Reset system
            knock_times.clear()
            clear_leds()
            np[0] = (int(255 * BRIGHTNESS), 0, 0)
            np.write()
            print("\nSafe Locked. Waiting...")
            
    time.sleep_ms(10)
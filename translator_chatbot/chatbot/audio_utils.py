import speech_recognition as sr
import io
import base64

# Initialize the speech recognizer
recognizer = sr.Recognizer()

# Initialize the TTS engine
tts_engine = None
try:
    import pyttsx3
    tts_engine = pyttsx3.init()
except ImportError:
    print("Warning: pyttsx3 not available. TTS functionality will be limited.")

def speech_to_text(audio_data):
    """Convert speech audio to text"""
    try:
        # Use Google Speech Recognition
        text = recognizer.recognize_google(audio_data)
        return text
    except sr.UnknownValueError:
        return "Sorry, I could not understand what you said."
    except sr.RequestError as e:
        return f"Could not request results from Google Speech Recognition service; {str(e)}"

def text_to_speech(text):
    """Convert text to speech and return audio data"""
    if not tts_engine:
        print("TTS Error: TTS engine not available")
        return None
    try:
        # Set up the engine to save to file
        tts_engine.save_to_file(text, 'temp.wav')
        tts_engine.runAndWait()
        
        # Read the file and convert to base64
        with open('temp.wav', 'rb') as f:
            audio_data = f.read()
        
        # Convert to base64
        audio_base64 = base64.b64encode(audio_data).decode('utf-8')
        
        return audio_base64
    except Exception as e:
        print(f"TTS Error: {str(e)}")
        return None

def get_audio_from_microphone():
    """Get audio input from microphone"""
    try:
        with sr.Microphone() as source:
            # Adjust for ambient noise
            recognizer.adjust_for_ambient_noise(source, duration=1)
            # Listen for speech
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
            return audio
    except sr.WaitTimeoutError:
        return None
    except Exception as e:
        print(f"Microphone Error: {str(e)}")
        return None


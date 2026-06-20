from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib import messages
import os
import base64
from django.db import connection
from django.apps import apps

# Try to import translator, handle import errors gracefully
try:
    from deep_translator import GoogleTranslator
    TRANSLATOR_AVAILABLE = True
except ImportError:
    TRANSLATOR_AVAILABLE = False
    print("Warning: deep-translator not available. Translation functionality will be limited.")

try:
    import pdfplumber
except ImportError:
    import logging
    logger = logging.getLogger(__name__)
    logger.warning("pdfplumber not available. PDF support disabled.")
    print("Warning: pdfplumber not available. PDF support disabled.")
    pdfplumber = None

try:
    from docx import Document
except ImportError:
    print("Warning: python-docx not available. DOCX support disabled.")
    Document = None

# Try to import TTS libraries
TTS_ENGINE = None
TTS_TYPE = None

try:
    # Try gTTS first (more reliable, produces MP3 directly)
    from gtts import gTTS
    TTS_TYPE = 'gtts'
    print("Using gTTS for text-to-speech")
except ImportError:
    try:
        import pyttsx3
        TTS_TYPE = 'pyttsx3'
        print("Using pyttsx3 for text-to-speech")
    except ImportError:
        print("Warning: No TTS library available. Audio output will be disabled.")

# Initialize speech recognizer
recognizer = None

try:
    import speech_recognition as sr
    recognizer = sr.Recognizer()
except ImportError:
    print("Warning: Speech recognition libraries not available.")

# Create your views here.

def landing_page(request):
    """Render the landing/home page - accessible without login"""
    return render(request, 'home.html')


@login_required(login_url='/login/')
def chatbot_view(request):
    """Render the chatbot page - requires login"""
    return render(request, 'chatbot.html')


@login_required(login_url='/login/')
def translate(request):
    """Handle translation requests - supports both text and audio"""
    if request.method == 'POST':
        # Check for text input
        text = request.POST.get('text', '')
        source_lang = request.POST.get('source_lang', 'auto')
        target_lang = request.POST.get('target_lang', 'en')
        
        # File input/output handling removed
        
        # Check for audio input
        audio_base64 = request.POST.get('audio', '')
        
        # If audio is provided, convert to text
        if audio_base64 and not text:
            if not recognizer:
                return JsonResponse({
                    'success': False,
                    'error': 'Speech recognition is not available.'
                })
            temp_audio_path = 'temp_audio.wav'
            try:
                # Decode base64 audio
                audio_bytes = base64.b64decode(audio_base64)
                # Save to a temporary file
                with open(temp_audio_path, 'wb') as f:
                    f.write(audio_bytes)
                
                # Recognize speech
                with sr.AudioFile(temp_audio_path) as source:
                    audio_data = recognizer.record(source)
                    text = recognizer.recognize_google(audio_data)
                
            except sr.UnknownValueError:
                return JsonResponse({
                    'success': False,
                    'error': 'Could not understand audio'
                })
            except sr.RequestError as e:
                return JsonResponse({
                    'success': False,
                    'error': f'Speech recognition service error: {str(e)}'
                })
            except Exception as e:
                return JsonResponse({
                    'success': False,
                    'error': f'Audio processing error: {str(e)}'
                })
            finally:
                # Clean up temp file
                if os.path.exists(temp_audio_path):
                    os.remove(temp_audio_path)
        
        if text:

            # Check if translator is available
            if not TRANSLATOR_AVAILABLE:
                return JsonResponse({
                    'success': False,
                    'error': 'Translation service is not available. Please install deep-translator.'
                })
            
            try:
                # Use deep-translator
                # Handle 'auto' detection - deep-translator doesn't support auto detection directly
                source = source_lang if source_lang != 'auto' else 'auto'
                target = target_lang
                
                translator = GoogleTranslator(source=source, target=target)
                result_text = translator.translate(text)
                
                # Get detected language if auto was used
                detected_lang = source_lang if source_lang != 'auto' else 'en'
                
                # Save translation to database
                try:
                    from .models import Translation
                    Translation.objects.create(
                        user=request.user,
                        original_text=text,
                        translated_text=result_text,
                        source_language=source_lang,
                        target_language=target_lang,
                        detected_language=detected_lang
                    )
                except Exception as db_error:
                    # Log error but don't fail the translation
                    print(f"Database error: {db_error}")
                
                response_data = {
                    'success': True,
                    'original_text': text,
                    'translated_text': result_text,
                    'detected_language': detected_lang
                }
                
                # If client wants audio output, generate TTS
                if request.POST.get('generate_audio', 'false') == 'true':
                    if not TTS_TYPE:
                        response_data['audio_error'] = 'Text-to-speech is not available on the server. Please ask the administrator to install gTTS or pyttsx3.'
                    else:
                        temp_file = None
                        try:
                            # Map language codes for gTTS compatibility
                            lang_map = {
                                'zh-CN': 'zh-CN',
                                'zh-TW': 'zh-TW',
                                'iw': 'he',  # gTTS uses 'he' for Hebrew
                            }
                            gTTS_lang = lang_map.get(target_lang, target_lang)
                            
                            temp_file = 'temp_translation'
                            audio_format = 'mp3'  # Default for gTTS
                            
                            if TTS_TYPE == 'gtts':
                                # Use gTTS - produces MP3
                                from gtts import gTTS
                                tts = gTTS(text=result_text, lang=gTTS_lang)
                                temp_file = 'temp_translation.mp3'
                                audio_format = 'mp3'
                                tts.save(temp_file)
                            else:
                                # Use pyttsx3 - produces WAV but save with .wav extension
                                import pyttsx3
                                tts_engine = pyttsx3.init()
                                temp_file = 'temp_translation.wav'
                                audio_format = 'wav'
                                tts_engine.save_to_file(result_text, temp_file)
                                tts_engine.runAndWait()
                            
                            # Read and encode to base64
                            with open(temp_file, 'rb') as f:
                                audio_base64 = base64.b64encode(f.read()).decode('utf-8')
                            
                            response_data['audio_output'] = audio_base64
                            response_data['audio_format'] = audio_format
                        except Exception as e:
                            print(f"TTS Error: {str(e)}")
                            response_data['audio_error'] = str(e)
                        finally:
                            # Clean up temp file
                            if temp_file and os.path.exists(temp_file):
                                os.remove(temp_file)
                
                return JsonResponse(response_data)
                
            except Exception as e:
                return JsonResponse({
                    'success': False,
                    'error': str(e)
                })
        
        return JsonResponse({
            'success': False,
            'error': 'No text provided'
        })
    
    return JsonResponse({
        'success': False,
        'error': 'Invalid request method'
    })


@login_required(login_url='/login/')
def speak(request):
    """
    On-demand text-to-speech endpoint.
    POST params: text (required), lang (optional, defaults to 'en')
    Returns audio_output (base64) and audio_format.
    """
    if request.method == 'POST':
        text = request.POST.get('text', '').strip()
        lang = request.POST.get('lang', 'en')

        if not text:
            return JsonResponse({'success': False, 'error': 'No text provided.'})

        if not TTS_TYPE:
            return JsonResponse({
                'success': False,
                'error': 'Text-to-speech is not available on the server. Please ask the administrator to install gTTS or pyttsx3.'
            })

        temp_file = None
        try:
            lang_map = {
                'zh-CN': 'zh-CN',
                'zh-TW': 'zh-TW',
                'iw': 'he',
            }
            gTTS_lang = lang_map.get(lang, lang)

            temp_file = 'temp_speak'
            audio_format = 'mp3'

            if TTS_TYPE == 'gtts':
                from gtts import gTTS
                tts = gTTS(text=text, lang=gTTS_lang)
                temp_file = 'temp_speak.mp3'
                audio_format = 'mp3'
                tts.save(temp_file)
            else:
                import pyttsx3
                tts_engine = pyttsx3.init()
                temp_file = 'temp_speak.wav'
                audio_format = 'wav'
                tts_engine.save_to_file(text, temp_file)
                tts_engine.runAndWait()

            with open(temp_file, 'rb') as f:
                audio_base64 = base64.b64encode(f.read()).decode('utf-8')

            return JsonResponse({
                'success': True,
                'audio_output': audio_base64,
                'audio_format': audio_format
            })
        except Exception as e:
            print(f"Speak TTS Error: {str(e)}")
            return JsonResponse({'success': False, 'error': str(e)})
        finally:
            if temp_file and os.path.exists(temp_file):
                os.remove(temp_file)

    return JsonResponse({'success': False, 'error': 'Invalid request method'})


# Authentication Views

def login_view(request):
    """Handle user login"""
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        # Try to authenticate user
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        try:
            user = User.objects.get(email=email)
            user = authenticate(request, username=email, password=password)
            
            if user is not None:
                login(request, user)
                # Redirect staff users to admin dashboard
                if user.is_staff:
                    return JsonResponse({
                        'success': True,
                        'message': 'Login successful',
                        'redirect': '/admin-dashboard/'
                    })
                return JsonResponse({
                    'success': True,
                    'message': 'Login successful',
                    'redirect': '/chatbot/'
                })
            else:
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid password'
                })
        except User.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Email not found. Please register first.',
                'redirect': '/register/'
            })
    
    return render(request, 'login.html')


def register_view(request):
    """Handle user registration"""
    if request.method == 'POST':
        email = request.POST.get('email')
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        # Check if email already exists
        if User.objects.filter(email=email).exists():
            return JsonResponse({
                'success': False,
                'error': 'Email already registered'
            })
        
        # Check if username already exists
        if User.objects.filter(username=username).exists():
            return JsonResponse({
                'success': False,
                'error': 'Username already taken'
            })
        
        # Create new user
        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )
            login(request, user)
            return JsonResponse({
                'success': True,
                'message': 'Registration successful',
                'redirect': '/chatbot/'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return render(request, 'register.html')


def logout_view(request):
    """Handle user logout"""
    logout(request)
    return redirect('/')


def contact_view(request):
    """Handle contact form submission"""
    import logging
    logger = logging.getLogger(__name__)
    
    if request.method == 'POST':
        from .forms import ContactForm
        form = ContactForm(request.POST)
        
        # Log form errors for debugging
        if not form.is_valid():
            logger.error(f"Contact form validation errors: {form.errors}")
            return JsonResponse({
                'success': False,
                'error': f'Please fill in all fields correctly. Errors: {form.errors}'
            })
        
        try:
            contact = form.save()
            logger.info(f"Contact form saved successfully: {contact.name} - {contact.email}")
            return JsonResponse({
                'success': True,
                'message': 'Thank you for your message! We will get back to you soon.'
            })
        except Exception as e:
            logger.error(f"Error saving contact form: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'An error occurred while saving your message: {str(e)}'
            })
    
    return JsonResponse({
        'success': False,
        'error': 'Invalid request method'
    })


# Admin Dashboard Views

@login_required(login_url='/login/')
def admin_dashboard(request):
    """Admin dashboard - only accessible by staff users"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to access the admin dashboard.')
        return redirect('/')
    
    # Get database statistics
    User = get_user_model()
    total_users = User.objects.count()
    
    # Get all models in the app
    all_models = []
    for model in apps.get_models():
        if hasattr(model, '_meta') and model._meta.app_label == 'chatbot':
            try:
                count = model.objects.count()
                all_models.append({
                    'name': model._meta.model_name,
                    'verbose_name': model._meta.verbose_name,
                    'count': count
                })
            except:
                pass
    
    context = {
        'total_users': total_users,
        'models': all_models,
    }
    return render(request, 'admin_dashboard.html', context)


@login_required(login_url='/login/')
def manage_users(request):
    """Manage users - only accessible by staff users"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('/')
    
    User = get_user_model()
    users = User.objects.all().order_by('-date_joined')
    
    context = {
        'users': users,
    }
    return render(request, 'manage_users.html', context)


@login_required(login_url='/login/')
def add_user(request):
    """Add new user - only accessible by staff users"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to perform this action.')
        return redirect('/')
    
    if request.method == 'POST':
        email = request.POST.get('email')
        username = request.POST.get('username')
        password = request.POST.get('password')
        is_staff = request.POST.get('is_staff', False) == 'on'
        
        User = get_user_model()
        
        # Check if email already exists
        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')
            return redirect('/manage-users/')
        
        # Check if username already exists
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return redirect('/manage-users/')
        
        # Create new user
        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )
            user.is_staff = is_staff
            user.save()
            messages.success(request, f'User {username} created successfully!')
        except Exception as e:
            messages.error(request, f'Error creating user: {str(e)}')
    
    return redirect('/manage-users/')


@login_required(login_url='/login/')
def delete_user(request, user_id):
    """Delete user - only accessible by staff users"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to perform this action.')
        return redirect('/')
    
    User = get_user_model()
    
    try:
        user = User.objects.get(id=user_id)
        # Prevent deleting yourself
        if user == request.user:
            messages.error(request, 'You cannot delete your own account.')
        else:
            username = user.username
            user.delete()
            messages.success(request, f'User {username} deleted successfully!')
    except User.DoesNotExist:
        messages.error(request, 'User not found.')
    except Exception as e:
        messages.error(request, f'Error deleting user: {str(e)}')
    
    return redirect('/manage-users/')


@login_required(login_url='/login/')
def view_database(request):
    """View database tables and schema - only accessible by staff users"""
    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('/')
    
    tables = []
    
    # Get all tables from the database
    with connection.cursor() as cursor:
        # For SQLite
        if connection.vendor == 'sqlite':
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            table_names = cursor.fetchall()
            
            for table_name in table_names:
                table_name = table_name[0]
                # Get table schema
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                
                # Get row count
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                row_count = cursor.fetchone()[0]
                
                # Get sample data
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 5")
                headers = [description[0] for description in cursor.description]
                sample_rows = cursor.fetchall()
                
                tables.append({
                    'name': table_name,
                    'columns': columns,
                    'row_count': row_count,
                    'headers': headers,
                    'sample_rows': sample_rows
                })
    
    context = {
        'tables': tables,
    }
    return render(request, 'view_database.html', context)


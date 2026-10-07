"""Bounded private WAV storage. Native devices cache immutable audio variants."""
import base64
import io
import json
import uuid
import wave
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods, require_GET
from dashboard.models import CustomSound, UserPreference, Meeting
from dashboard.alarm_options import SOUNDS

MAX_BYTES=320044  # Ten seconds of mono PCM16 at 16 kHz.

@login_required
@require_http_methods(['GET','POST'])
def sounds(request):
    if request.method=='GET':
        return JsonResponse({'sounds':[{'id':'custom_'+str(s.pk),'label':s.name,'duration':s.duration_seconds} for s in CustomSound.objects.filter(user=request.user).defer('audio').order_by('created_at')]})
    try:
        data=json.loads(request.body)
        if not isinstance(data,dict): raise ValueError('Invalid audio upload.')
        encoded=data.get('audio','')
        if not isinstance(encoded,str) or len(encoded)>430000: raise ValueError('Audio is too large; use a clip up to 10 seconds.')
        audio=base64.b64decode(encoded,validate=True)
        if not 44 < len(audio) <= MAX_BYTES: raise ValueError('Choose a clip up to 10 seconds.')
        with wave.open(io.BytesIO(audio),'rb') as wav:
            if wav.getnchannels()!=1 or wav.getsampwidth()!=2 or wav.getframerate()!=16000 or wav.getcomptype()!='NONE': raise ValueError('Upload a normalized PCM WAV clip.')
            duration=wav.getnframes()/wav.getframerate()
            if not .1 <= duration <= 10 or len(wav.readframes(wav.getnframes()))!=wav.getnframes()*2: raise ValueError('Invalid or incomplete audio.')
        name=str(data.get('name','Custom sound')).strip()[:64] or 'Custom sound'
        with transaction.atomic():
            # Serialize quota checks for this account.
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            if CustomSound.objects.filter(user=request.user).count()>=5: raise ValueError('You can keep five uploaded sounds. Remove an unused sound first.')
            sound=CustomSound.objects.create(user=request.user,name=name,audio=audio,duration_seconds=duration)
        return JsonResponse({'id':'custom_'+str(sound.pk),'label':sound.name,'duration':duration},status=201)
    except (ValueError,TypeError,wave.Error,EOFError) as error:
        return JsonResponse({'error':str(error) or 'Invalid audio upload.'},status=400)

@login_required
@require_http_methods(['DELETE'])
def delete_sound(request, sound_id):
    sound=get_object_or_404(CustomSound,pk=sound_id,user=request.user)
    key='custom_'+str(sound.pk)
    pref=UserPreference.objects.filter(user=request.user).first()
    if pref and key in (pref.alarm_sound,pref.notification_sound) or any(key in (m.alarm_options or {}).values() for m in Meeting.objects.filter(user=request.user).only('alarm_options')):
        return JsonResponse({'error':'This sound is selected in Settings or an event. Choose another sound there before removing it.'},status=409)
    sound.delete();return JsonResponse({'success':True})

@login_required
@require_GET
def audio(request, sound, seconds):
    if not 1 <= seconds <= 120: return JsonResponse({'error':'Invalid clip length.'},status=400)
    if sound in SOUNDS:
        data=(Path(settings.BASE_DIR)/'frontend/public/sounds'/f'cue_{sound}.wav').read_bytes()
    elif sound.startswith('custom_'):
        try: identity=uuid.UUID(sound[7:])
        except ValueError: return JsonResponse({'error':'Sound not found.'},status=404)
        data=bytes(get_object_or_404(CustomSound,pk=identity,user=request.user).audio)
    else: return JsonResponse({'error':'Sound not found.'},status=404)
    with wave.open(io.BytesIO(data),'rb') as source:
        target=io.BytesIO()
        with wave.open(target,'wb') as out:
            out.setparams(source.getparams());out.writeframes(source.readframes(min(source.getnframes(),seconds*source.getframerate())))
    response=HttpResponse(target.getvalue(),content_type='audio/wav')
    response['Cache-Control']='private, max-age=31536000, immutable'
    response['X-Content-Type-Options']='nosniff'
    return response

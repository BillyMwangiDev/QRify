from django.shortcuts import render
from django.views import View
from django.http import JsonResponse
import csv
from pyzbar.pyzbar import decode
from PIL import Image
import io

class QRDecoderView(View):
    def get(self, request):
        return render(request, 'tools/decoder.html')
        
    def post(self, request):
        # Handle simple form post for MVP, or HTMX
        image_file = request.FILES.get('qr_image')
        if not image_file:
            return render(request, 'tools/decoder.html', {'error': 'No image uploaded'})
            
        try:
            # Open image
            img = Image.open(image_file)
            # Decode
            decoded = decode(img)
            results = []
            for d in decoded:
                results.append({
                    'data': d.data.decode('utf-8'),
                    'type': d.type
                })
                
            return render(request, 'tools/decoder.html', {'results': results})
        except Exception as e:
            return render(request, 'tools/decoder.html', {'error': f"Error decoding: {str(e)}"})

